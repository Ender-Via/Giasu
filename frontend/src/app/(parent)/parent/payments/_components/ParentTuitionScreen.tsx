"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import {
  Badge, Button, EmptyState, ErrorAlert, InvoiceAmount, invoiceMonth, LoadingSpinner, NoticeBanner, Pagination, Select,
  TuitionDetailDialog,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { addDaysToDateString, formatVietnamDateTime, formatVietnamShortDate, VIETNAM_TIME_ZONE } from "@/lib/datetime";
import { formatMoney } from "@/lib/format";
import { useNotice } from "@/lib/use-notice";
import {
  INVOICE_STATUS_LABELS, INVOICE_STATUS_TONES, PAYMENT_METHOD_LABELS,
  type InvoiceStatus, type TuitionInvoiceItem,
} from "@/types/tuition-invoice";
import { isRoadmapId } from "../../roadmaps/_lib/roadmaps";
import {
  INVOICE_PAGE_SIZE, useOutstandingTuition, useTuitionInvoices, useTuitionRoadmaps,
} from "../_lib/tuition-api";
import { RecordPaymentDialog } from "./TuitionDialogs";

const statuses = Object.keys(INVOICE_STATUS_LABELS) as InvoiceStatus[];
type Dialog = { kind: "detail" | "payment"; invoice: TuitionInvoiceItem };

const vietnamDate = new Intl.DateTimeFormat("vi-VN", {
  timeZone: VIETNAM_TIME_ZONE, day: "2-digit", month: "2-digit", year: "numeric",
});

function InvoiceCard({
  invoice, disabled, onOpen,
}: { invoice: TuitionInvoiceItem; disabled: boolean; onOpen: (dialog: Dialog) => void }) {
  const { payment } = invoice;
  const confirmed = payment?.confirmedByTutorAtUtc;

  return (
    <article className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-bold">Tháng {invoiceMonth(invoice.periodMonth)}</h2>
        <Badge tone={INVOICE_STATUS_TONES[invoice.status]}>{INVOICE_STATUS_LABELS[invoice.status]}</Badge>
      </div>
      <p>{invoice.subjectName} · Học sinh {invoice.studentName} · Gia sư {invoice.counterpart.fullName}</p>
      <p><InvoiceAmount invoice={invoice} /> · Hạn {formatVietnamShortDate(invoice.dueDate)}</p>
      {invoice.status === "Overdue" && (
        <p className="text-error">Quá hạn từ {formatVietnamShortDate(addDaysToDateString(invoice.dueDate, 1))}</p>
      )}
      {payment && (
        <div className="space-y-2 border-t border-slate-200 pt-3 text-sm">
          <p>
            {PAYMENT_METHOD_LABELS[payment.method]} · Ghi nhận {formatVietnamDateTime(payment.paidAtUtc)}
          </p>
          {payment.transactionCode && <p className="break-all">Mã giao dịch: {payment.transactionCode}</p>}
          <Badge tone={confirmed ? "positive" : "warning"}>
            {confirmed
              ? `Gia sư đã xác nhận ngày ${vietnamDate.format(new Date(confirmed))}`
              : "Chờ gia sư xác nhận đã nhận tiền"}
          </Badge>
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        <Button className="min-h-11" variant="outline" onClick={() => onOpen({ kind: "detail", invoice })}>
          Xem các buổi
        </Button>
        {invoice.status !== "Paid" && !payment && (
          <Button className="min-h-11" disabled={disabled} onClick={() => onOpen({ kind: "payment", invoice })}>
            Ghi nhận đã thanh toán
          </Button>
        )}
      </div>
    </article>
  );
}

export function ParentTuitionScreen() {
  const router = useRouter();
  const search = useSearchParams();
  const rawStatus = search.get("status");
  const status = statuses.find((item) => item === rawStatus) ?? "";
  const rawRoadmapId = search.get("roadmapId") ?? "";
  const roadmapId = isRoadmapId(rawRoadmapId) ? rawRoadmapId : "";
  const rawPage = Number(search.get("page"));
  const page = Number.isSafeInteger(rawPage) && rawPage > 0 ? rawPage : 1;

  const query = useTuitionInvoices(status, roadmapId, page);
  const roadmaps = useTuitionRoadmaps();
  const outstanding = useOutstandingTuition();
  const { notice, setNotice, clear } = useNotice();
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const data = query.data;
  const totals = outstanding.data;

  function navigate(nextStatus: InvoiceStatus | "", nextRoadmapId: string, nextPage = 1) {
    const params = new URLSearchParams(search.toString());
    for (const [key, value] of [
      ["status", nextStatus],
      ["roadmapId", nextRoadmapId],
      ["page", nextPage > 1 ? String(nextPage) : ""],
    ]) {
      if (value) params.set(key, value);
      else params.delete(key);
    }
    const encoded = params.toString();
    router.replace(`/parent/payments${encoded ? `?${encoded}` : ""}`, { scroll: false });
  }

  return (
    <div className="space-y-5 py-8">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Học phí</h1>
        <Button variant="outline" disabled={query.isFetching || outstanding.isFetching}
          onClick={() => { void query.refetch(); void outstanding.refetch(); }}>
          Làm mới
        </Button>
      </div>
      <p>Hạn trả học phí là ngày 7 tháng sau. Bạn trả trực tiếp cho gia sư rồi ghi nhận tại đây.</p>
      {notice && <NoticeBanner {...notice} onClose={clear} />}
      {totals && (totals.overdue.count > 0 || totals.unpaid.count > 0) && (
        <p className={`rounded-xl p-4 ${totals.overdue.count ? "bg-error-container text-on-error-container" : "bg-amber-100 text-amber-800"}`}>
          Bạn có {totals.overdue.count} kỳ học phí quá hạn và {totals.unpaid.count} kỳ chưa thanh toán,
          tổng <strong>{formatMoney(totals.overdue.amount + totals.unpaid.amount)}</strong>.
        </p>
      )}
      {outstanding.isError && (
        <ErrorAlert message="Không thể tải tổng học phí cần thanh toán." onRetry={() => void outstanding.refetch()} />
      )}
      <div className="flex flex-wrap items-end gap-2">
        <div role="group" aria-label="Trạng thái học phí" className="flex flex-wrap gap-2">
          {(["", ...statuses] as const).map((value) => (
            <Button
              key={value}
              className="min-h-11"
              aria-pressed={status === value}
              variant={status === value ? "primary" : "outline"}
              onClick={() => navigate(value, roadmapId)}
            >
              {value ? INVOICE_STATUS_LABELS[value] : "Tất cả"}
            </Button>
          ))}
        </div>
        <div className="w-full sm:w-72">
          <Select
            label="Lộ trình"
            value={roadmapId}
            onChange={(event) => navigate(status, event.target.value)}
            options={[
              { value: "", label: "Tất cả" },
              ...(roadmapId && !roadmaps.data?.some(({ id }) => id === roadmapId)
                ? [{ value: roadmapId, label: "Lộ trình đã chọn" }]
                : []),
              ...(roadmaps.data ?? []).map((item) => ({
                value: item.id, label: `${item.subjectName} · ${item.studentName}`,
              })),
            ]}
          />
        </div>
      </div>
      {roadmaps.isError && (
        <ErrorAlert message="Không thể tải bộ lọc lộ trình." onRetry={() => void roadmaps.refetch()} />
      )}
      {query.isError && (
        <ErrorAlert message={toApiError(query.error).message} onRetry={() => void query.refetch()} />
      )}
      {query.isPending && <LoadingSpinner label="Đang tải kỳ học phí…" />}
      {data?.items.length === 0 && (
        <div className="space-y-2 text-center">
          <EmptyState title={page > 1
            ? "Không có kỳ học phí trên trang này."
            : status || roadmapId
              ? "Không có kỳ học phí nào phù hợp bộ lọc."
              : "Chưa có kỳ học phí nào. Kỳ học phí được tạo vào ngày 1 hằng tháng từ các buổi học đã hoàn thành của tháng trước."}
          />
          {page > 1 ? (
            <Button className="min-h-11" variant="outline" onClick={() => navigate(status, roadmapId, page - 1)}>
              Về trang trước
            </Button>
          ) : status || roadmapId ? (
            <Button className="min-h-11" variant="outline" onClick={() => navigate("", "")}>Xóa bộ lọc</Button>
          ) : (
            <Link className="inline-flex min-h-11 items-center text-primary underline" href="/parent/roadmaps">
              Xem lộ trình và buổi học
            </Link>
          )}
        </div>
      )}
      <div aria-busy={query.isFetching} className="space-y-3">
        {data?.items.map((invoice) => (
          <InvoiceCard key={invoice.id} invoice={invoice} disabled={query.isPlaceholderData} onOpen={setDialog} />
        ))}
      </div>
      {data && data.totalCount > INVOICE_PAGE_SIZE && (
        <Pagination
          currentPage={page}
          totalPages={Math.ceil(data.totalCount / INVOICE_PAGE_SIZE)}
          totalItems={data.totalCount}
          pageSize={INVOICE_PAGE_SIZE}
          onPageChange={(nextPage) => navigate(status, roadmapId, nextPage)}
        />
      )}
      {dialog?.kind === "detail" && (
        <TuitionDetailDialog
          key={dialog.invoice.id}
          invoice={dialog.invoice}
          counterpartLabel="Gia sư"
          showStudentLabel
          onClose={() => setDialog(null)}
        />
      )}
      {dialog?.kind === "payment" && (
        <RecordPaymentDialog
          key={dialog.invoice.id}
          invoice={dialog.invoice}
          onClose={() => setDialog(null)}
          onResult={(message, role) => {
            setDialog(null);
            setNotice({ message, role });
          }}
        />
      )}
    </div>
  );
}
