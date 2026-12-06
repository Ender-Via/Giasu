"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm, useWatch } from "react-hook-form";
import { useAuth } from "@/context/AuthContext";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import { isPdfFileName } from "@/lib/files";
import {
  MAX_VIOLATION_EVIDENCES,
  SUPPLEMENT_NOTE_MAX_LENGTH,
  VIOLATION_REPORTS_PAGE_SIZE,
  useMyViolationReports,
  useSupplementViolationReport,
  useViolationReportDetail,
} from "@/lib/violation-reports-api";
import {
  VIOLATION_CATEGORY_LABELS,
  VIOLATION_REPORT_STATUS_LABELS,
  VIOLATION_REPORT_STATUS_TONES,
  type SupplementViolationReportRequest,
  type ViolationReportDetail,
  type ViolationReportListItem,
} from "@/types/violation-report";
import { ApiErrorAlert } from "../ApiErrorAlert";
import { Badge } from "../Badge";
import { Button } from "../Button";
import { Textarea } from "../Form";
import { Icons } from "../Icons";
import { Modal } from "../Modal";
import { NoticeBanner } from "../NoticeBanner";
import { Pagination } from "../Pagination";
import { EmptyState, ErrorAlert, LoadingSpinner } from "../StateFeedback";
import { EvidenceFilePicker } from "./EvidenceFilePicker";

const NOTICE_HIDE_MS = 6_000;
const SENT_NOTICE = "Đã gửi báo cáo. Quản trị viên sẽ xem xét và thông báo kết quả.";

// SCR-COM-04 — Báo cáo đã gửi (FR-30). page.tsx của Gia sư và Phụ huynh chỉ render component này.
export default function ViolationReportsScreen() {
  return (
    <Suspense fallback={<LoadingSpinner />}>
      <ViolationReportsContent />
    </Suspense>
  );
}

interface DialogState {
  id: string;
  supplement: boolean;
}

function ViolationReportsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user } = useAuth();
  const reportsPath = user ? `/${user.role.toLowerCase()}/reports` : "";
  const [page, setPage] = useState(1);
  const [dialog, setDialog] = useState<DialogState | null>(null);

  // Dải thành công: sau khi gửi báo cáo (?sent=1) hoặc gửi bổ sung; tự ẩn sau 6 giây
  const [notice, setNotice] = useState<string | null>(null);
  const sentFromForm = searchParams.get("sent") === "1";
  const [handledSent, setHandledSent] = useState(false);
  if (sentFromForm && !handledSent) {
    setHandledSent(true);
    setNotice(SENT_NOTICE);
  }
  useEffect(() => {
    if (sentFromForm) router.replace(reportsPath, { scroll: false });
  }, [sentFromForm, router, reportsPath]);
  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(null), NOTICE_HIDE_MS);
    return () => window.clearTimeout(timer);
  }, [notice]);

  const { data, isPending, isError, isFetching, error, refetch } = useMyViolationReports(page);
  const totalPages = data
    ? Math.max(1, Math.ceil(data.totalCount / VIOLATION_REPORTS_PAGE_SIZE))
    : 1;
  const displayPage = Math.min(page, totalPages);

  return (
    <div className="py-8 space-y-4 sm:space-y-6">
      <h1 className="text-2xl font-bold text-on-surface">Báo cáo đã gửi</h1>

      {notice ? <NoticeBanner message={notice} onClose={() => setNotice(null)} /> : null}

      {isPending ? (
        <LoadingSpinner label="Đang tải báo cáo..." />
      ) : data === undefined ? (
        <ErrorAlert
          title="Không tải được báo cáo"
          message={toApiError(error).message}
          onRetry={() => void refetch()}
        />
      ) : (
        <>
          {isError && !isFetching ? (
            <ErrorAlert
              title="Không làm mới được báo cáo"
              message={toApiError(error).message}
              onRetry={() => void refetch()}
            />
          ) : null}

          {data.items.length === 0 ? (
            <EmptyState title="Chưa có báo cáo" message="Bạn chưa gửi báo cáo nào." />
          ) : (
            <ul className="space-y-3">
              {data.items.map((item) => (
                <li key={item.id}>
                  <ReportCard
                    item={item}
                    onView={() => setDialog({ id: item.id, supplement: false })}
                    onSupplement={() => setDialog({ id: item.id, supplement: true })}
                  />
                </li>
              ))}
            </ul>
          )}

          {data.totalCount > VIOLATION_REPORTS_PAGE_SIZE ? (
            <Pagination
              currentPage={displayPage}
              totalPages={totalPages}
              onPageChange={setPage}
              totalItems={data.totalCount}
              pageSize={VIOLATION_REPORTS_PAGE_SIZE}
            />
          ) : null}
        </>
      )}

      {dialog ? (
        <ReportDetailModal
          key={dialog.id}
          reportId={dialog.id}
          showSupplement={dialog.supplement}
          onClose={() => setDialog(null)}
          onSupplemented={() => {
            setDialog(null);
            setNotice("Đã gửi bổ sung.");
          }}
        />
      ) : null}
    </div>
  );
}

// [6] Một báo cáo: trạng thái, loại, thời điểm gửi, người bị báo cáo, lời yêu cầu bổ sung
function ReportCard({
  item,
  onView,
  onSupplement,
}: {
  item: ViolationReportListItem;
  onView: () => void;
  onSupplement: () => void;
}) {
  const needMore = item.status === "NeedMoreEvidence";
  return (
    <article className="rounded-3xl border border-slate-200/90 bg-surface-container-lowest p-4 sm:p-5 shadow-sm space-y-2">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <Badge tone={VIOLATION_REPORT_STATUS_TONES[item.status]} size="sm">
          {VIOLATION_REPORT_STATUS_LABELS[item.status]}
        </Badge>
        <span className="text-sm text-on-surface-variant">
          {VIOLATION_CATEGORY_LABELS[item.category]} · Gửi {formatVietnamDateTime(item.createdAtUtc)}
        </span>
      </div>
      <p className="text-sm text-on-surface">
        <span className="font-semibold">Báo cáo về: </span>
        {item.reportedUserName}
      </p>
      {needMore && item.evidenceRequest ? (
        <p className="flex items-start gap-2 rounded-2xl bg-amber-50 px-3 py-2 text-sm text-amber-900">
          <span className="shrink-0 mt-0.5" aria-hidden="true">
            <Icons.Alert />
          </span>
          <span className="whitespace-pre-wrap break-words">
            <span className="font-semibold">Quản trị viên: </span>
            {item.evidenceRequest}
          </span>
        </p>
      ) : null}
      <div className="flex flex-wrap gap-2 pt-1">
        <Button variant="outline" size="sm" className="min-h-11 sm:min-h-0" onClick={onView}>
          Xem chi tiết
        </Button>
        {needMore ? (
          <Button size="sm" className="min-h-11 sm:min-h-0" onClick={onSupplement}>
            Bổ sung minh chứng
          </Button>
        ) : null}
      </div>
    </article>
  );
}

function DetailField({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="space-y-0.5">
      <p className="text-xs font-semibold text-on-surface-variant">{label}</p>
      <div className="text-sm text-on-surface whitespace-pre-wrap break-words">{children}</div>
    </div>
  );
}

// [7] Hộp thoại chi tiết; khi NeedMoreEvidence có form bổ sung (ghi chú + tệp thêm)
function ReportDetailModal({
  reportId,
  showSupplement,
  onClose,
  onSupplemented,
}: {
  reportId: string;
  showSupplement: boolean;
  onClose: () => void;
  onSupplemented: () => void;
}) {
  const { data, isPending, error, refetch } = useViolationReportDetail(reportId);
  const supplement = useSupplementViolationReport(reportId);
  const isSubmitting = supplement.isPending;

  function handleClose() {
    if (!isSubmitting) onClose();
  }

  return (
    <Modal
      isOpen
      onClose={handleClose}
      closeOnBackdropClick={!isSubmitting}
      closeOnEscape={!isSubmitting}
      showCloseButton={!isSubmitting}
      size="xl"
      title={showSupplement ? "Bổ sung minh chứng" : "Chi tiết báo cáo"}
    >
      {isPending ? (
        <LoadingSpinner label="Đang tải báo cáo..." />
      ) : data == null ? (
        <ErrorAlert
          title="Không tải được báo cáo"
          message={toApiError(error).message}
          onRetry={() => void refetch()}
        />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={VIOLATION_REPORT_STATUS_TONES[data.status]} size="sm">
              {VIOLATION_REPORT_STATUS_LABELS[data.status]}
            </Badge>
            <span className="text-sm text-on-surface-variant">
              Gửi {formatVietnamDateTime(data.createdAtUtc)}
            </span>
          </div>
          <DetailField label="Báo cáo về">{data.reportedUserName}</DetailField>
          <DetailField label="Loại vi phạm">{VIOLATION_CATEGORY_LABELS[data.category]}</DetailField>
          <DetailField label="Mô tả">{data.description}</DetailField>
          <EvidenceList report={data} onExpired={() => void refetch()} />
          {data.evidenceRequest ? (
            <DetailField label="Quản trị viên yêu cầu bổ sung">{data.evidenceRequest}</DetailField>
          ) : null}
          {data.supplementNote ? (
            <DetailField label="Ghi chú bổ sung">{data.supplementNote}</DetailField>
          ) : null}
          {(data.status === "Resolved" || data.status === "Dismissed") && data.resolution ? (
            <DetailField
              label={`Kết luận${data.resolvedAtUtc ? ` · ${formatVietnamDateTime(data.resolvedAtUtc)}` : ""}`}
            >
              {data.resolution}
            </DetailField>
          ) : null}

          {data.status === "NeedMoreEvidence" ? (
            <SupplementForm
              report={data}
              isSubmitting={isSubmitting}
              onSubmitSupplement={async (body) => {
                await supplement.mutateAsync(body);
                onSupplemented();
              }}
            />
          ) : (
            <div className="flex justify-end">
              <Button variant="outline" className="min-h-11 sm:min-h-0" onClick={handleClose}>
                Đóng
              </Button>
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}

// Minh chứng: ảnh hiện thẳng, PDF mở tab mới. Ảnh lỗi (thường do URL ký hết hạn) thì thử làm
// mới URL tối đa 1 lần cho mỗi minh chứng; nếu vẫn lỗi thì hiện thông báo thay thế
function EvidenceList({
  report,
  onExpired,
}: {
  report: ViolationReportDetail;
  onExpired: () => void;
}) {
  const [imageStates, setImageStates] = useState<
    Record<string, { retriedUrl: string; failed: boolean }>
  >({});

  function handleImageError(evidenceId: string, url: string) {
    const existing = imageStates[evidenceId];
    if (!existing) {
      setImageStates((prev) => ({ ...prev, [evidenceId]: { retriedUrl: url, failed: false } }));
      onExpired();
      return;
    }
    setImageStates((prev) => ({ ...prev, [evidenceId]: { retriedUrl: url, failed: true } }));
  }

  if (report.evidences.length === 0) {
    return <DetailField label="Minh chứng">Không có minh chứng.</DetailField>;
  }
  return (
    <div className="space-y-1.5">
      <p className="text-xs font-semibold text-on-surface-variant">Minh chứng</p>
      <ul className="grid gap-3 sm:grid-cols-2">
        {report.evidences.map((evidence) => {
          const imageFailed = imageStates[evidence.id]?.failed ?? false;
          const evidenceUrl = evidence.url;
          return (
            <li key={evidence.id} className="rounded-2xl border border-slate-200/90 p-2 space-y-1">
              {evidenceUrl === null ? (
                <p className="text-sm text-on-surface-variant">{evidence.fileName} (không xem được)</p>
              ) : isPdfFileName(evidence.fileName) ? (
                <a
                  href={evidenceUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex min-h-11 sm:min-h-0 items-center gap-2 text-sm font-semibold text-primary hover:underline break-all"
                >
                  <Icons.FileText />
                  {evidence.fileName}
                </a>
              ) : imageFailed ? (
                <p className="text-sm text-on-surface-variant">
                  {evidence.fileName} (không tải được ảnh)
                </p>
              ) : (
                <>
                  {/* eslint-disable-next-line @next/next/no-img-element -- URL ký động của kho minh chứng riêng */}
                  <img
                    src={evidenceUrl}
                    alt={evidence.fileName}
                    className="max-h-64 w-full rounded-xl object-contain bg-surface-container-low"
                    onError={() => handleImageError(evidence.id, evidenceUrl)}
                  />
                  <p className="truncate text-xs text-on-surface-variant">{evidence.fileName}</p>
                </>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

interface SupplementValues {
  note: string;
}

const NOTE_VALIDATE = {
  length: (value: string) => {
    const length = value.trim().length;
    return (length >= 1 && length <= SUPPLEMENT_NOTE_MAX_LENGTH) || "Ghi chú bổ sung từ 1 đến 1000 ký tự";
  },
};

function SupplementForm({
  report,
  isSubmitting,
  onSubmitSupplement,
}: {
  report: ViolationReportDetail;
  isSubmitting: boolean;
  onSubmitSupplement: (body: SupplementViolationReportRequest) => Promise<void>;
}) {
  const {
    register,
    handleSubmit,
    control,
    formState: { errors },
  } = useForm<SupplementValues>({ defaultValues: { note: "" } });
  const note = useWatch({ control, name: "note" }) ?? "";
  const [files, setFiles] = useState<File[]>([]);
  const [fileError, setFileError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<unknown>(null);
  // Tổng minh chứng của báo cáo không quá 5
  const remaining = Math.max(0, MAX_VIOLATION_EVIDENCES - report.evidences.length);

  async function onSubmit(values: SupplementValues) {
    if (isSubmitting) return;
    setSubmitError(null);
    try {
      await onSubmitSupplement({ note: values.note.trim(), files });
    } catch (err) {
      setSubmitError(err);
    }
  }

  return (
    <form
      noValidate
      onSubmit={handleSubmit(onSubmit)}
      className="space-y-4 border-t border-slate-200/80 pt-4"
    >
      {submitError ? <ApiErrorAlert error={submitError} /> : null}
      <Textarea
        label="Ghi chú bổ sung"
        required
        rows={4}
        maxLength={SUPPLEMENT_NOTE_MAX_LENGTH}
        showCount
        currentValue={note}
        disabled={isSubmitting}
        error={errors.note?.message}
        {...register("note", { validate: NOTE_VALIDATE })}
      />
      <EvidenceFilePicker
        label="Tệp thêm"
        files={files}
        maxFiles={remaining}
        error={fileError}
        disabled={isSubmitting}
        onChange={setFiles}
        onError={setFileError}
      />
      <div className="flex justify-end">
        <Button
          type="submit"
          className="min-h-11 sm:min-h-0"
          isLoading={isSubmitting}
          disabled={isSubmitting}
        >
          {isSubmitting ? "Đang gửi..." : "Gửi bổ sung"}
        </Button>
      </div>
    </form>
  );
}
