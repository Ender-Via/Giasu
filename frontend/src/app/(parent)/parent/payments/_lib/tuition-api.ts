import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import type { ApiResponse } from "@/types/auth";
import type { RoadmapPage } from "@/types/learning-roadmap";
import type {
  CreatePaymentRequest,
  InvoiceStatus,
  PaymentSummary,
  TuitionInvoiceDetail,
  TuitionInvoicePage,
} from "@/types/tuition-invoice";
import { unwrap } from "../../_lib/api-response";

const endpoint = "/api/tuition-invoices";
const queryKey = ["tuition-invoices"] as const;
export const INVOICE_PAGE_SIZE = 20;

function listInvoices(status: InvoiceStatus | "", roadmapId: string, page: number, pageSize: number, signal: AbortSignal) {
  return unwrap(apiClient.get<ApiResponse<TuitionInvoicePage>>(`${endpoint}/mine`, {
    params: { status: status || undefined, roadmapId: roadmapId || undefined, page, pageSize },
    signal,
  }));
}

export function useTuitionInvoices(status: InvoiceStatus | "", roadmapId: string, page: number) {
  return useQuery({
    queryKey: [...queryKey, "mine", status, roadmapId, page],
    queryFn: ({ signal }) => listInvoices(status, roadmapId, page, INVOICE_PAGE_SIZE, signal),
    placeholderData: (previous, query) =>
      query?.queryKey[2] === status && query.queryKey[3] === roadmapId
        ? keepPreviousData(previous)
        : undefined,
  });
}

async function totalOutstanding(status: "Unpaid" | "Overdue", signal: AbortSignal) {
  let count = 0;
  let amount = 0;
  for (let page = 1; ; page++) {
    const result = await listInvoices(status, "", page, 100, signal);
    count += result.items.length;
    amount += result.items.reduce((total, item) => total + item.amount, 0);
    if (!result.items.length || page * result.pageSize >= result.totalCount) {
      return { count, amount };
    }
  }
}

export function useOutstandingTuition() {
  return useQuery({
    queryKey: [...queryKey, "outstanding"],
    queryFn: async ({ signal }) => {
      const [overdue, unpaid] = await Promise.all([
        totalOutstanding("Overdue", signal),
        totalOutstanding("Unpaid", signal),
      ]);
      return { overdue, unpaid };
    },
  });
}

export function useTuitionRoadmaps() {
  return useQuery({
    queryKey: ["learning-roadmaps", "tuition-options"],
    queryFn: async ({ signal }) => {
      const items: RoadmapPage["items"] = [];
      for (let page = 1; ; page++) {
        const data = await unwrap(apiClient.get<ApiResponse<RoadmapPage>>(
          "/api/learning-roadmaps/mine", { params: { page, pageSize: 100 }, signal },
        ));
        items.push(...data.items);
        if (!data.items.length || page * data.pageSize >= data.totalCount) return items;
      }
    },
  });
}

export function useTuitionInvoice(id: string) {
  return useQuery({
    queryKey: [...queryKey, "detail", id],
    queryFn: ({ signal }) => unwrap(apiClient.get<ApiResponse<TuitionInvoiceDetail>>(
      `${endpoint}/${id}`, { signal },
    )),
    retry: false,
  });
}

export function useRecordTuitionPayment(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (request: CreatePaymentRequest) => unwrap(
      apiClient.post<ApiResponse<PaymentSummary & { invoiceId: string }>>(
        `${endpoint}/${id}/payments`, request,
      ),
    ),
    onSettled: async () => {
      await Promise.all([
        client.invalidateQueries({ queryKey }),
        client.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY }),
      ]);
    },
  });
}
