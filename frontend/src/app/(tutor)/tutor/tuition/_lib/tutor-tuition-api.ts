import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { unwrap } from "@/lib/api-response";
import { apiClient } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import { fetchTuitionInvoices, TUITION_INVOICES_QUERY_KEY } from "@/lib/tuition-invoices-api";
import type { ApiResponse } from "@/types/auth";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import type { TuitionInvoiceItem } from "@/types/tuition-invoice";
import { roadmapDetailQueryKey } from "../../roadmaps/_lib/learning-roadmaps-api";

export const isUuid = (id: string) => /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(id);

// Kỳ đã thanh toán mà gia sư chưa xác nhận nhận tiền (SCR-TUT-09 [1]): đọc riêng status=Paid,
// lọc ở client
export function usePendingConfirmations() {
  return useQuery({
    queryKey: [...TUITION_INVOICES_QUERY_KEY, "pending-confirmation"],
    queryFn: async ({ signal }) => {
      const pending: TuitionInvoiceItem[] = [];
      for (let page = 1; ; page++) {
        const data = await fetchTuitionInvoices("Paid", "", page, 100, signal);
        pending.push(...data.items.filter((item) => item.payment && !item.payment.confirmedByTutorAtUtc));
        if (!data.items.length || page * data.pageSize >= data.totalCount) return pending.length;
      }
    },
  });
}

// Gia sư xác nhận đã nhận tiền (FR-26). Không hủy được sau khi xác nhận.
export function useConfirmTuitionPayment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (invoiceId: string) => {
      const res = await apiClient.post<ApiResponse<{ id: string; invoiceId: string; confirmedByTutorAtUtc: string }>>(
        `/api/tuition-invoices/${invoiceId}/confirm-payment`
      );
      return res.data.data;
    },
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: TUITION_INVOICES_QUERY_KEY }),
        queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY }),
      ]),
  });
}

// Lấy applicationId của lộ trình khi bấm "báo cáo vi phạm" (SCR-TUT-09 hành vi 3)
export function useFetchRoadmapApplicationId() {
  const queryClient = useQueryClient();
  return async (roadmapId: string) => {
    const roadmap = await queryClient.fetchQuery({
      queryKey: roadmapDetailQueryKey(roadmapId),
      queryFn: () => unwrap(apiClient.get<ApiResponse<RoadmapDetail>>(`/api/learning-roadmaps/${roadmapId}`)),
      staleTime: 60_000,
    });
    return roadmap.applicationId;
  };
}
