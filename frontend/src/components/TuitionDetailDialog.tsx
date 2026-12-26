"use client";

import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import { formatMoney } from "@/lib/format";
import { useTuitionInvoice } from "@/lib/tuition-invoices-api";
import type { TuitionInvoiceItem } from "@/types/tuition-invoice";
import { Button } from "./Button";
import { Modal } from "./Modal";
import { EmptyState, ErrorAlert, LoadingSpinner } from "./StateFeedback";

// periodMonth "2026-11-01" → "11/2026"
export function invoiceMonth(periodMonth: string) {
  const [year, month] = periodMonth.split("-");
  return `${month}/${year}`;
}

export function InvoiceAmount({ invoice }: { invoice: TuitionInvoiceItem }) {
  return (
    <>
      {invoice.sessionCount} buổi × {formatMoney(invoice.feePerSession)} ={" "}
      <strong>{formatMoney(invoice.amount)}</strong>
    </>
  );
}

// Hộp thoại chỉ xem các buổi tính tiền của một kỳ (SCR-TUT-09 [5], SCR-PAR-08).
// counterpartLabel: "Gia sư" khi phụ huynh xem, "Phụ huynh" khi gia sư xem.
export function TuitionDetailDialog({
  invoice,
  counterpartLabel,
  showStudentLabel = false,
  onClose,
}: {
  invoice: TuitionInvoiceItem;
  counterpartLabel: string;
  showStudentLabel?: boolean;
  onClose: () => void;
}) {
  const query = useTuitionInvoice(invoice.id);
  const data = query.data;

  return (
    <Modal
      isOpen
      title={`Học phí tháng ${invoiceMonth(invoice.periodMonth)}`}
      size="lg"
      onClose={onClose}
      className="max-h-[calc(100dvh-2rem)] overflow-y-auto"
    >
      <div className="space-y-4">
        <p>
          {invoice.subjectName} · Lớp {invoice.studentGradeLevel}
          {showStudentLabel && invoice.studentName && <> · Học sinh {invoice.studentName}</>}
          {" · "}{counterpartLabel} {invoice.counterpart.fullName}
        </p>
        <p><InvoiceAmount invoice={data ?? invoice} /></p>
        {query.isPending && <LoadingSpinner label="Đang tải các buổi học…" />}
        {query.isError && (
          <ErrorAlert message={toApiError(query.error).message} onRetry={() => void query.refetch()} />
        )}
        {data?.completedSessions.length === 0 && <EmptyState title="Kỳ này không có buổi học." />}
        {data && (
          <ul className="divide-y divide-slate-200">
            {data.completedSessions.map((session) => (
              <li key={session.id} className="space-y-1 py-3">
                <p className="font-semibold">
                  {formatVietnamDateTime(session.scheduledStartAtUtc)} –{" "}
                  {formatVietnamDateTime(session.scheduledEndAtUtc)}
                </p>
                {session.taughtContent && (
                  <details>
                    <summary className="min-h-11 cursor-pointer py-2 marker:text-primary">
                      <span className="inline-block max-w-[90%] truncate align-bottom">{session.taughtContent}</span>
                    </summary>
                    <p className="whitespace-pre-wrap break-words">{session.taughtContent}</p>
                  </details>
                )}
                {session.confirmedAtUtc && <p>Xác nhận {formatVietnamDateTime(session.confirmedAtUtc)}</p>}
              </li>
            ))}
          </ul>
        )}
        <div className="flex justify-end">
          <Button className="min-h-11" variant="outline" onClick={onClose}>Đóng</Button>
        </div>
      </div>
    </Modal>
  );
}
