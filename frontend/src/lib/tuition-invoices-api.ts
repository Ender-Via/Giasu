import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { unwrap } from "@/lib/api-response";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";
import type { RoadmapPage } from "@/types/learning-roadmap";
import type { InvoiceStatus, TuitionInvoiceDetail, TuitionInvoicePage } from "@/types/tuition-invoice";

// Đọc kỳ học phí, dùng chung cho Gia sư (SCR-TUT-09) và Phụ huynh (SCR-PAR-08): backend tự giới
// hạn theo người gọi (FR-24, FR-26)
const endpoint = "/api/tuition-invoices";
export const TUITION_INVOICES_QUERY_KEY = ["tuition-invoices"] as const;
export const INVOICE_PAGE_SIZE = 20;

export async function fetchTuitionInvoices(
  status: InvoiceStatus | "",
  roadmapId: string,
  page: number,
  pageSize: number,
  signal?: AbortSignal
) {
  return unwrap(apiClient.get<ApiResponse<TuitionInvoicePage>>(`${endpoint}/mine`, {
    params: { status: status || undefined, roadmapId: roadmapId || undefined, page, pageSize },
    signal,
  }));
}

export function useTuitionInvoices(status: InvoiceStatus | "", roadmapId: string, page: number) {
  return useQuery({
    queryKey: [...TUITION_INVOICES_QUERY_KEY, "mine", status, roadmapId, page],
    queryFn: ({ signal }) => fetchTuitionInvoices(status, roadmapId, page, INVOICE_PAGE_SIZE, signal),
    placeholderData: (previous, query) =>
      query?.queryKey[2] === status && query.queryKey[3] === roadmapId
        ? keepPreviousData(previous)
        : undefined,
  });
}

export function useTuitionInvoice(id: string) {
  return useQuery({
    queryKey: [...TUITION_INVOICES_QUERY_KEY, "detail", id],
    queryFn: ({ signal }) =>
      unwrap(apiClient.get<ApiResponse<TuitionInvoiceDetail>>(`${endpoint}/${id}`, { signal })),
    retry: false,
  });
}

// Mọi lộ trình của người gọi cho ô lọc "Lộ trình" (SCR-TUT-09 [2], SCR-PAR-08)
export function useTuitionRoadmaps() {
  return useQuery({
    queryKey: ["learning-roadmaps", "tuition-options"],
    queryFn: async ({ signal }) => {
      const items: RoadmapPage["items"] = [];
      for (let page = 1; ; page++) {
        const data = await unwrap(apiClient.get<ApiResponse<RoadmapPage>>("/api/learning-roadmaps/mine", {
          params: { page, pageSize: 100 },
          signal,
        }));
        items.push(...data.items);
        if (!data.items.length || page * data.pageSize >= data.totalCount) return items;
      }
    },
  });
}
