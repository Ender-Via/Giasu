"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import {
  ApiErrorAlert,
  Badge,
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorAlert,
  Icons,
  InvoiceAmount,
  invoiceMonth,
  LoadingSpinner,
  NoticeBanner,
  Pagination,
  Select,
  TuitionDetailDialog,
} from "@/components";
import { toApiError } from "@/lib/axios";
import {
  addDaysToDateString,
  formatVietnamDateFromUtc,
  formatVietnamDateTime,
  formatVietnamShortDate,
} from "@/lib/datetime";
import { formatMoney } from "@/lib/format";
import { INVOICE_PAGE_SIZE, useTuitionInvoices, useTuitionRoadmaps } from "@/lib/tuition-invoices-api";
import { useNotice } from "@/lib/use-notice";
import {
  INVOICE_STATUS_LABELS,
  INVOICE_STATUS_TONES,
  PAYMENT_METHOD_LABELS,
  type InvoiceStatus,
  type TuitionInvoiceItem,
} from "@/types/tuition-invoice";
import {
  isUuid,
  useConfirmTuitionPayment,
  useFetchRoadmapApplicationId,
  usePendingConfirmations,
} from "../_lib/tutor-tuition-api";

const STATUSES = Object.keys(INVOICE_STATUS_LABELS) as InvoiceStatus[];

function InvoiceCard({
  invoice,
  disabled,
  onDetail,
  onConfirm,
  onReport,
}: {
  invoice: TuitionInvoiceItem;
  disabled: boolean;
  onDetail: () => void;
  onConfirm: () => void;
  onReport: () => void;
}) {
  const { payment } = invoice;
  const awaitingConfirm = payment !== null && !payment.confirmedByTutorAtUtc;

  return (
    <article className="space-y-3 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-bold text-on-surface">Tháng {invoiceMonth(invoice.periodMonth)}</h2>
        <Badge tone={INVOICE_STATUS_TONES[invoice.status]}>{INVOICE_STATUS_LABELS[invoice.status]}</Badge>
      </div>
      <p>
        {invoice.subjectName} · Lớp {invoice.studentGradeLevel} · Phụ huynh {invoice.counterpart.fullName}
      </p>
      <p>
        <InvoiceAmount invoice={invoice} /> · Hạn {formatVietnamShortDate(invoice.dueDate)}
      </p>
      {invoice.status === "Overdue" ? (
        <p className="text-error">
          Quá hạn từ {formatVietnamShortDate(addDaysToDateString(invoice.dueDate, 1))}
        </p>
      ) : null}
      {payment ? (
        <div className="space-y-2 border-t border-slate-200 pt-3 text-sm">
          <p className="break-words">
            {PAYMENT_METHOD_LABELS[payment.method]}
            {payment.transactionCode ? ` · Mã GD ${payment.transactionCode}` : ""} ·{" "}
            {formatVietnamDateTime(payment.paidAtUtc)}
          </p>
          <Badge tone={awaitingConfirm ? "warning" : "positive"}>
            {awaitingConfirm
              ? "Chờ bạn xác nhận đã nhận tiền"
              : `Bạn đã xác nhận ngày ${formatVietnamDateFromUtc(payment.confirmedByTutorAtUtc!)}`}
          </Badge>
        </div>
      ) : null}
      <div className="flex flex-wrap justify-end gap-2">
        <Button className="min-h-11 sm:min-h-0" variant="outline" onClick={onDetail}>
          Xem các buổi
        </Button>
        {awaitingConfirm ? (
          <Button className="min-h-11 sm:min-h-0" disabled={disabled} onClick={onConfirm}>
            Xác nhận đã nhận tiền
          </Button>
        ) : null}
      </div>
      {awaitingConfirm ? (
        <p className="text-right text-xs text-on-surface-variant">
          Chưa nhận được tiền?{" "}
          <Link href="/tutor/chat" className="font-semibold text-primary hover:underline">
            Nhắn tin cho phụ huynh
          </Link>{" "}
          hoặc{" "}
          <button type="button" onClick={onReport} className="font-semibold text-primary hover:underline">
            báo cáo vi phạm
          </button>
          .
        </p>
      ) : null}
    </article>
  );
}

// SCR-TUT-09 — Học phí (FR-24, FR-25 phần gia sư, FR-26)
export function TutorTuitionScreen() {
  const router = useRouter();
  const search = useSearchParams();
  const rawStatus = search.get("status");
  const status = STATUSES.find((item) => item === rawStatus) ?? "";
  const rawRoadmapId = search.get("roadmapId") ?? "";
  const roadmapId = isUuid(rawRoadmapId) ? rawRoadmapId : "";
  const rawPage = Number(search.get("page"));
  const page = Number.isSafeInteger(rawPage) && rawPage > 0 ? rawPage : 1;

  const query = useTuitionInvoices(status, roadmapId, page);
  const roadmaps = useTuitionRoadmaps();
  const pending = usePendingConfirmations();
  const confirmMutation = useConfirmTuitionPayment();
  const fetchApplicationId = useFetchRoadmapApplicationId();
  const { notice, showSuccess, showError, clear } = useNotice();
  const [detail, setDetail] = useState<TuitionInvoiceItem | null>(null);
  const [confirmTarget, setConfirmTarget] = useState<TuitionInvoiceItem | null>(null);
  const data = query.data;

  function navigate(nextStatus: InvoiceStatus | "", nextRoadmapId: string, nextPage = 1) {
    const params = new URLSearchParams();
    if (nextStatus) params.set("status", nextStatus);
    if (nextRoadmapId) params.set("roadmapId", nextRoadmapId);
    if (nextPage > 1) params.set("page", String(nextPage));
    const encoded = params.toString();
    router.replace(`/tutor/tuition${encoded ? `?${encoded}` : ""}`, { scroll: false });
  }

  function openConfirm(invoice: TuitionInvoiceItem) {
    confirmMutation.reset();
    setConfirmTarget(invoice);
  }

  function confirmPayment() {
    if (!confirmTarget) return;
    confirmMutation.mutate(confirmTarget.id, {
      onSuccess: () => {
        setConfirmTarget(null);
        showSuccess("Đã xác nhận nhận tiền.");
      },
    });
  }

  async function openReport(invoice: TuitionInvoiceItem) {
    try {
      const applicationId = await fetchApplicationId(invoice.roadmapId);
      router.push(`/tutor/reports/new?applicationId=${applicationId}`);
    } catch (error) {
      showError(toApiError(error).message);
    }
  }

  const pendingCount = pending.data ?? 0;

  return (
    <div className="space-y-5 py-8">
      <div className="space-y-1">
        <div className="flex items-center justify-between gap-3">
          <h1 className="text-2xl font-bold text-on-surface">Học phí</h1>
          <Button variant="outline" disabled={query.isFetching || pending.isFetching}
            onClick={() => { void query.refetch(); void pending.refetch(); }}>
            Làm mới
          </Button>
        </div>
        <p className="text-on-surface-variant">
          Kỳ học phí tổng hợp các buổi đã hoàn thành của tháng trước. Hạn thanh toán là ngày 7 tháng này.
        </p>
      </div>

      {notice ? <NoticeBanner message={notice.message} role={notice.role} onClose={clear} /> : null}

      {/* [1] Dải nhắc xác nhận */}
      {pendingCount > 0 ? (
        <div
          role="note"
          className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200 bg-surface-container-low p-4 text-sm text-secondary"
        >
          <span className="shrink-0" aria-hidden="true">
            <Icons.Info />
          </span>
          <p className="min-w-0 flex-1 font-semibold">
            Có {pendingCount} thanh toán chờ bạn xác nhận đã nhận tiền.
          </p>
          {/* Số chờ xác nhận đếm trên mọi lộ trình nên Xem ngay bỏ bộ lọc lộ trình và về trang 1 */}
          {status !== "Paid" || roadmapId || page > 1 ? (
            <Button
              variant="outline"
              size="sm"
              className="min-h-11 sm:min-h-0"
              onClick={() => navigate("Paid", "")}
            >
              Xem ngay
            </Button>
          ) : null}
        </div>
      ) : null}

      {/* [2] Tab trạng thái và ô lọc lộ trình */}
      <div className="flex flex-wrap items-end gap-3">
        <div role="group" aria-label="Trạng thái học phí" className="flex flex-wrap gap-2">
          {(["", ...STATUSES] as const).map((value) => (
            <Button
              key={value || "all"}
              className="min-h-11 sm:min-h-0"
              aria-pressed={status === value}
              variant={status === value ? "primary" : "outline"}
              onClick={() => navigate(value, roadmapId)}
            >
              {value ? INVOICE_STATUS_LABELS[value] : "Tất cả"}
            </Button>
          ))}
        </div>
        <div className="w-full sm:ml-auto sm:w-72">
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
                value: item.id,
                label: `${item.subjectName} · Lớp ${item.studentGradeLevel} · ${item.counterpart.fullName}`,
              })),
            ]}
          />
        </div>
      </div>
      {roadmaps.isError && !roadmaps.isFetching ? (
        <ErrorAlert
          title="Không thể tải bộ lọc lộ trình"
          message={toApiError(roadmaps.error).message}
          onRetry={() => void roadmaps.refetch()}
        />
      ) : null}

      {/* [3] Danh sách kỳ */}
      {/* Lần tải lại lỗi khi đã có dữ liệu: giữ danh sách cũ, cảnh báo phía trên (§4.2) */}
      {query.isError && !query.isFetching ? (
        <ErrorAlert
          title={data ? "Không làm mới được danh sách học phí" : "Không tải được học phí"}
          message={toApiError(query.error).message}
          onRetry={() => void query.refetch()}
        />
      ) : null}
      {query.isPending ? <LoadingSpinner label="Đang tải kỳ học phí…" /> : null}
      {data?.items.length === 0 ? (
        page > 1 ? (
          <EmptyState
            title="Không có kỳ học phí trên trang này."
            actionText="Về trang trước"
            onAction={() => navigate(status, roadmapId, page - 1)}
          />
        ) : status || roadmapId ? (
          <EmptyState
            title="Không có kỳ học phí nào phù hợp bộ lọc."
            actionText="Xóa bộ lọc"
            onAction={() => navigate("", "")}
          />
        ) : (
          <EmptyState
            title="Chưa có kỳ học phí nào."
            message="Kỳ học phí được tạo vào ngày 1 hằng tháng từ các buổi học đã hoàn thành của tháng trước."
            actionText="Xem lộ trình và buổi học"
            onAction={() => router.push("/tutor/roadmaps")}
          />
        )
      ) : null}
      <div aria-busy={query.isFetching} className="space-y-3">
        {data?.items.map((invoice) => (
          <InvoiceCard
            key={invoice.id}
            invoice={invoice}
            disabled={query.isPlaceholderData}
            onDetail={() => setDetail(invoice)}
            onConfirm={() => openConfirm(invoice)}
            onReport={() => void openReport(invoice)}
          />
        ))}
      </div>

      {/* [4] Phân trang */}
      {data && data.totalCount > INVOICE_PAGE_SIZE ? (
        <Pagination
          currentPage={page}
          totalPages={Math.ceil(data.totalCount / INVOICE_PAGE_SIZE)}
          totalItems={data.totalCount}
          pageSize={INVOICE_PAGE_SIZE}
          onPageChange={(nextPage) => navigate(status, roadmapId, nextPage)}
        />
      ) : null}

      {/* [5] Các buổi tính tiền */}
      {detail ? (
        <TuitionDetailDialog
          key={detail.id}
          invoice={detail}
          counterpartLabel="Phụ huynh"
          onClose={() => setDetail(null)}
        />
      ) : null}

      <ConfirmDialog
        isOpen={confirmTarget !== null}
        onClose={() => setConfirmTarget(null)}
        onConfirm={confirmPayment}
        isLoading={confirmMutation.isPending}
        title="Xác nhận đã nhận tiền?"
        confirmText="Đã nhận tiền"
        message={
          confirmTarget ? (
            <div className="space-y-3 text-left">
              <p>
                Xác nhận bạn đã nhận {formatMoney(confirmTarget.payment?.amount ?? confirmTarget.amount)} học phí
                tháng {invoiceMonth(confirmTarget.periodMonth)} môn {confirmTarget.subjectName}, lớp {confirmTarget.studentGradeLevel},
                của phụ huynh {confirmTarget.counterpart.fullName}? Chỉ xác nhận khi đã nhận đủ tiền.
                Không thể hủy sau khi xác nhận.
              </p>
              {confirmMutation.isError ? <ApiErrorAlert error={confirmMutation.error} /> : null}
            </div>
          ) : null
        }
      />
    </div>
  );
}
