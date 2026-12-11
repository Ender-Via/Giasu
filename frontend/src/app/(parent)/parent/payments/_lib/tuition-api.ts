import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import { fetchTuitionInvoices, TUITION_INVOICES_QUERY_KEY } from "@/lib/tuition-invoices-api";
import type { ApiResponse } from "@/types/auth";
import type { CreatePaymentRequest, PaymentSummary } from "@/types/tuition-invoice";
import { unwrap } from "../../_lib/api-response";

export {
  INVOICE_PAGE_SIZE,
  useTuitionInvoice,
  useTuitionInvoices,
  useTuitionRoadmaps,
} from "@/lib/tuition-invoices-api";

const endpoint = "/api/tuition-invoices";
const queryKey = TUITION_INVOICES_QUERY_KEY;

async function totalOutstanding(status: "Unpaid" | "Overdue", signal: AbortSignal) {
  let count = 0;
  let amount = 0;
  for (let page = 1; ; page++) {
    const result = await fetchTuitionInvoices(status, "", page, 100, signal);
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
