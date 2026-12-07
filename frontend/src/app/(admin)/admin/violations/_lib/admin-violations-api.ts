import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { apiClient, ApiError } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import type { ApiResponse } from "@/types/auth";
import type {
  ViolationCategory,
  ViolationEvidence,
  ViolationReportStatus,
} from "@/types/violation-report";

export type Sanction = "None" | "Warning" | "FeatureLock" | "PermanentBan";
export interface AdminReportItem {
  id: string;
  category: ViolationCategory;
  status: ViolationReportStatus;
  reporterName: string;
  reportedUserName: string;
  createdAtUtc: string;
  resolvedAtUtc: string | null;
}
export interface AdminReportPage {
  items: AdminReportItem[];
  page: number;
  pageSize: number;
  totalCount: number;
}
interface Party {
  id: string;
  fullName: string;
  role: string;
  email: string;
  phone: string | null;
}
export interface AdminReportDetail {
  id: string;
  category: ViolationCategory;
  status: ViolationReportStatus;
  description: string;
  reporter: Party;
  reportedUser: Party;
  application: {
    id: string;
    status: string;
    requestTitle: string | null;
    subjectName: string;
  };
  evidences: ViolationEvidence[];
  evidenceRequest: string | null;
  supplementNote: string | null;
  resolution: string | null;
  handledByName: string | null;
  createdAtUtc: string;
  resolvedAtUtc: string | null;
  suggestedSanction: Sanction;
  history: {
    resolvedCountLast6Months: number;
    otherReports: {
      id: string;
      category: ViolationCategory;
      status: ViolationReportStatus;
      resolution: string | null;
      createdAtUtc: string;
    }[];
    sanctions: {
      id: string;
      type: Sanction;
      reason: string;
      lockedUntilUtc: string | null;
      createdAtUtc: string;
      createdByName: string;
    }[];
  };
}
export interface ReportMessage {
  id: string;
  senderName: string;
  content: string;
  sentAtUtc: string;
}
export interface MessagePage {
  items: ReportMessage[];
  hasMore: boolean;
}
async function unwrap<T>(
  promise: Promise<{ data: ApiResponse<T> }>,
): Promise<T> {
  const { data } = await promise;
  if (!data.success || data.data == null)
    throw new ApiError(
      data.message ?? "Không thể tải dữ liệu.",
      data.errors,
      null,
    );
  return data.data;
}
export function useAdminReports(
  status: ViolationReportStatus,
  category: ViolationCategory | "",
  page: number,
) {
  return useQuery({
    queryKey: ["violation-reports", "admin", status, category, page],
    queryFn: () =>
      unwrap(
        apiClient.get<ApiResponse<AdminReportPage>>("/api/violation-reports", {
          params: {
            status,
            category: category || undefined,
            page,
            pageSize: 20,
          },
        }),
      ),
  });
}
export function useAdminReport(id: string | null) {
  return useQuery({
    queryKey: ["violation-reports", "admin-detail", id],
    queryFn: () =>
      unwrap(
        apiClient.get<ApiResponse<AdminReportDetail>>(
          `/api/violation-reports/${id}`,
        ),
      ),
    enabled: !!id,
    retry: false,
  });
}
export function useAdminReportMessages(id: string | null) {
  return useInfiniteQuery({
    queryKey: ["violation-reports", "messages", id],
    queryFn: ({ pageParam }) =>
      unwrap(
        apiClient.get<ApiResponse<MessagePage>>(
          `/api/violation-reports/${id}/messages`,
          { params: { limit: 50, ...pageParam } },
        ),
      ),
    initialPageParam: {} as { before?: string; beforeId?: string },
    getNextPageParam: (page) =>
      page.hasMore && page.items.length
        ? { before: page.items[0].sentAtUtc, beforeId: page.items[0].id }
        : undefined,
    enabled: !!id,
    retry: false,
  });
}
export type Action =
  | { kind: "request-evidence"; message: string }
  | { kind: "dismiss"; reason: string }
  | {
      kind: "resolve";
      resolution: string;
      sanctionType: Sanction;
      lockDays?: number;
    };
export function useAdminReportAction(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (action: Action) => {
      const { kind, ...body } = action;
      return unwrap(
        apiClient.post<
          ApiResponse<{ id: string; status: ViolationReportStatus }>
        >(`/api/violation-reports/${id}/${kind}`, body),
      );
    },
    onSettled: async () => {
      await Promise.all([
        client.invalidateQueries({ queryKey: ["violation-reports"] }),
        client.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY }),
      ]);
    },
  });
}
