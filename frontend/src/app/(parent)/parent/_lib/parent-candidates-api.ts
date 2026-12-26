import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient, toApiError } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import type { ApiResponse } from "@/types/auth";
import type { ReputationSummary, ReviewResponse } from "@/types/review";
import type { EducationLevel, TeachingMode } from "@/types/catalog";
import type { TutorVerificationStatus } from "@/types/student-verification";
import type { ApplicationDetail, ApplicationResult, TutorApplicationStatus } from "@/types/tutor-application";

import { unwrap } from "./parent-requests-api";

import { UUID_PATTERN } from "./parent-request-rules";
export { UUID_PATTERN } from "./parent-request-rules";
export const CANDIDATE_PAGE_SIZE = 20;

interface CandidateTutor {
  fullName: string;
  verificationStatus: TutorVerificationStatus;
  avatarUrl: string | null;
}

export interface CandidateProfile {
  id: string;
  title: string;
  subjectNames: string[];
  educationLevel: EducationLevel;
  teachingMode: TeachingMode;
  province: string | null;
  teachingWards: string[];
  expectedFeePerSession: number;
  evidenceCount: number;
}

export interface CandidateItem extends ApplicationResult {
  tutor: CandidateTutor;
  profile: CandidateProfile;
  createdAtUtc: string;
  trialScheduledAtUtc: string | null;
}

export type CandidateReview = Pick<ReviewResponse, "id" | "stars" | "comment" | "createdAtUtc">;

export interface CandidateDetail extends ApplicationDetail {
  tutor: CandidateTutor & { phone?: string };
  profile: CandidateProfile & { description: string | null };
  reputation: ReputationSummary;
  university: string | null;
  completedSessions: number;
  recentReviews: CandidateReview[];
}

interface CandidatePage {
  items: CandidateItem[];
  page: number;
  pageSize: number;
  totalCount: number;
}

export type CandidateDecision =
  | { action: "reject" | "not-hire"; reason?: string }
  | { action: "invite-trial"; trialScheduledAtUtc: string; trialNote?: string }
  | { action: "hire" };

const detailKey = (id: string) => ["tutor-applications", id] as const;
const listKey = (requestId: string) => ["tutor-requests", requestId, "applications"] as const;

export type CandidateGroup = "all" | "waiting" | "trial" | "closed";

export function useParentCandidates(
  requestId: string, page: number, enabled: boolean, group: CandidateGroup = "all",
) {
  const params = { page, pageSize: CANDIDATE_PAGE_SIZE, group: group === "all" ? undefined : group };
  return useQuery({
    queryKey: [...listKey(requestId), params],
    queryFn: () => unwrap(apiClient.get<ApiResponse<CandidatePage>>(
      "/api/tutor-requests/" + requestId + "/applications", { params },
    )),
    enabled,
    retry: false,
    placeholderData: (previous, query) => {
      const previousParams = query?.queryKey[3] as typeof params | undefined;
      return previousParams?.group === params.group ? previous : undefined;
    },
  });
}

export function useHiredCandidate(requestId: string, enabled: boolean) {
  const params = { status: "Hired" satisfies TutorApplicationStatus, page: 1, pageSize: 1 };
  return useQuery({
    queryKey: [...listKey(requestId), params],
    queryFn: () => unwrap(apiClient.get<ApiResponse<CandidatePage>>(
      "/api/tutor-requests/" + requestId + "/applications", { params },
    )),
    enabled,
    retry: false,
    select: (data) => data.items[0] ?? null,
  });
}

export function useParentCandidate(applicationId: string) {
  const queryClient = useQueryClient();
  return useQuery({
    queryKey: detailKey(applicationId),
    queryFn: async () => {
      // Mở chi tiết có thể chuyển Pending sang Viewed trên server.
      const candidate = await unwrap(apiClient.get<ApiResponse<CandidateDetail>>(
        "/api/tutor-applications/" + applicationId,
      ));
      void queryClient.invalidateQueries({ queryKey: listKey(candidate.requestId) });
      return candidate;
    },
    enabled: UUID_PATTERN.test(applicationId),
    retry: false,
  });
}

export function useCandidateDecision(applicationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ action, ...body }: CandidateDecision) =>
      unwrap(apiClient.post<ApiResponse<ApplicationResult>>(
        "/api/tutor-applications/" + applicationId + "/" + action,
        action === "hire" ? undefined : body,
      )),
    onSettled: async (result, error) => {
      const status = error ? toApiError(error).status : null;
      if (result || status === 409 || status === 404) {
        await Promise.all([
          queryClient.invalidateQueries({ queryKey: ["tutor-applications"] }),
          queryClient.invalidateQueries({ queryKey: ["tutor-requests"] }),
          queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY }),
        ]);
      }
    },
  });
}
