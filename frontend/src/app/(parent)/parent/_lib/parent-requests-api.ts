import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, apiClient, toApiError } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import type { ApiResponse } from "@/types/auth";
import type { EducationLevel, TeachingMode } from "@/types/catalog";

export type RequestStatus = "PendingReview" | "Recruiting" | "Rejected" | "Hired" | "Closed";

export interface StudentInput {
  fullName: string;
  gradeLevel: number;
}

export interface Student extends StudentInput {
  id: string;
}

export interface RequestInput {
  studentId: string;
  subjectId: number;
  title?: string | null;
  educationLevel: EducationLevel;
  teachingMode: TeachingMode;
  province?: string;
  ward?: string;
  address?: string;
  sessionsPerWeek: number;
  minFee: number;
  maxFee: number;
  requirements: string;
}

export interface ParentRequest extends Omit<RequestInput, "title" | "province" | "ward" | "address"> {
  id: string;
  title: string | null;
  studentName: string;
  studentGradeLevel: number;
  subjectName: string;
  province: string | null;
  ward: string | null;
  address: string | null;
  status: RequestStatus;
  openApplicationCount: number;
  rejectReason: string | null;
  expiresAtUtc: string | null;
  canExtend: boolean;
  submittedAtUtc: string;
  reviewedAtUtc: string | null;
}

type RequestExtension = Pick<ParentRequest, "id" | "status" | "canExtend"> & {
  expiresAtUtc: string;
};

interface RequestPage {
  items: ParentRequest[];
  page: number;
  pageSize: number;
  totalCount: number;
}

interface RequestFilters {
  status?: RequestStatus;
  studentId?: string;
  page: number;
  pageSize: number;
}

const STUDENTS_KEY = ["students", "mine"] as const;
const REQUESTS_KEY = ["tutor-requests", "mine"] as const;
const requestKey = (id: string) => ["tutor-requests", "detail", id] as const;

export async function unwrap<T>(response: Promise<{ data: ApiResponse<T> }>): Promise<T> {
  const { data } = await response;
  if (!data.success || data.data == null) {
    throw new ApiError(data.message ?? "Không thể thực hiện yêu cầu.", data.errors, null);
  }
  return data.data;
}

export function useParentStudents() {
  return useQuery({
    queryKey: STUDENTS_KEY,
    queryFn: () => unwrap(apiClient.get<ApiResponse<Student[]>>("/api/students/mine")),
  });
}

export function useSaveParentStudent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: StudentInput }) =>
      unwrap(id
        ? apiClient.put<ApiResponse<Student>>("/api/students/" + id, input)
        : apiClient.post<ApiResponse<Student>>("/api/students", input)),
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: STUDENTS_KEY });
      void queryClient.invalidateQueries({ queryKey: REQUESTS_KEY });
    },
  });
}

export function useParentRequests(params: RequestFilters, enabled: boolean) {
  return useQuery({
    queryKey: [...REQUESTS_KEY, params] as const,
    queryFn: () => unwrap(apiClient.get<ApiResponse<RequestPage>>("/api/tutor-requests/mine", { params })),
    enabled,
    placeholderData: (previousData, previousQuery) => {
      const previous = previousQuery?.queryKey[2];
      return previous && previous.status === params.status && previous.studentId === params.studentId
        ? previousData
        : undefined;
    },
  });
}

export function useParentRequest(id?: string) {
  return useQuery({
    queryKey: requestKey(id ?? ""),
    queryFn: () => unwrap(apiClient.get<ApiResponse<ParentRequest>>("/api/tutor-requests/" + id)),
    enabled: Boolean(id),
    retry: false,
  });
}

function useRefreshParentRequests() {
  const queryClient = useQueryClient();
  return (request: ParentRequest | undefined) => {
    if (request) queryClient.setQueryData(requestKey(request.id), request);
    void queryClient.invalidateQueries({ queryKey: ["tutor-requests", "detail"] });
    void queryClient.invalidateQueries({ queryKey: REQUESTS_KEY });
    void queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY });
  };
}

export function useSaveParentRequest() {
  const refresh = useRefreshParentRequests();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: RequestInput }) =>
      unwrap(id
        ? apiClient.put<ApiResponse<ParentRequest>>("/api/tutor-requests/" + id, input)
        : apiClient.post<ApiResponse<ParentRequest>>("/api/tutor-requests", input)),
    onSettled: refresh,
  });
}

export function useCloseParentRequest() {
  const refresh = useRefreshParentRequests();
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(apiClient.post<ApiResponse<ParentRequest>>("/api/tutor-requests/" + id + "/close")),
    onSettled: refresh,
  });
}

export function useExtendParentRequest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(apiClient.post<ApiResponse<RequestExtension>>("/api/tutor-requests/" + id + "/extend")),
    onSuccess: (extension) => {
      queryClient.setQueryData<ParentRequest>(requestKey(extension.id), (request) =>
        request ? { ...request, ...extension } : undefined,
      );
      queryClient.setQueriesData<RequestPage>({ queryKey: REQUESTS_KEY }, (page) =>
        page?.items.some((request) => request.id === extension.id)
          ? {
              ...page,
              items: page.items.map((request) =>
                request.id === extension.id ? { ...request, ...extension } : request,
              ),
            }
          : page,
      );
    },
    onSettled: (extension, error, id) => {
      void queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY });
      const status = error ? toApiError(error).status : null;
      if (extension || status === 409 || status === 404) {
        void queryClient.invalidateQueries({ queryKey: requestKey(id), exact: true });
        return queryClient.invalidateQueries({ queryKey: REQUESTS_KEY });
      }
    },
  });
}
