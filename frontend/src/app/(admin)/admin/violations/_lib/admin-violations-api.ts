import {
  keepPreviousData,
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
  AdminReportDetail, AdminReportPage, MessagePage, SanctionType,
  ViolationReportStatus,
} from "@/types/violation-report";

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
    placeholderData: (previous, query) =>
      query?.queryKey[2] === status && query.queryKey[3] === category
        ? keepPreviousData(previous)
        : undefined,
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
      sanctionType: SanctionType;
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
