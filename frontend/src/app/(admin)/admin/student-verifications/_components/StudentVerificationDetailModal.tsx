"use client";

import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";

import {
  ApiErrorAlert,
  Badge,
  Button,
  ConfirmDialog,
  LoadingSpinner,
  Modal,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import {
  VERIFICATION_STATUS_LABELS,
  VERIFICATION_STATUS_TONES,
} from "@/types/student-verification";

import {
  useAdminStudentVerificationDetail,
  useApproveStudentVerification,
  useRejectStudentVerification,
} from "../_lib/admin-student-verifications-api";

interface StudentVerificationDetailModalProps {
  verificationId: string | null;
  onClose: () => void;
  onResult: (message: string, role: "status" | "alert") => void;
}

interface RejectFormValues {
  reason: string;
}

function isPdfUrl(url: string) {
  try {
    return new URL(url).pathname.toLowerCase().endsWith(".pdf");
  } catch {
    return url.toLowerCase().split("?")[0].endsWith(".pdf");
  }
}

export default function StudentVerificationDetailModal({
  verificationId,
  onClose,
  onResult,
}: StudentVerificationDetailModalProps) {
  const [isApproveConfirmOpen, setIsApproveConfirmOpen] = useState(false);
  const [isRejecting, setIsRejecting] = useState(false);
  const [actionError, setActionError] = useState<unknown>(null);
  const [evidenceLoadError, setEvidenceLoadError] = useState(false);

  const {
    control,
    register,
    handleSubmit,
    reset: resetRejectForm,
    setError,
    formState: { errors },
  } = useForm<RejectFormValues>({
    defaultValues: { reason: "" },
  });

  const rejectReason = useWatch({
    control,
    name: "reason",
    defaultValue: "",
  });

  const detailQuery = useAdminStudentVerificationDetail(verificationId);
  const approveMutation = useApproveStudentVerification();
  const rejectMutation = useRejectStudentVerification();

  const detail = detailQuery.data;
  const isSubmitting =
    approveMutation.isPending || rejectMutation.isPending;

  function resetActionState() {
    setIsApproveConfirmOpen(false);
    setIsRejecting(false);
    resetRejectForm({ reason: "" });
    setActionError(null);
    setEvidenceLoadError(false);
  }

  function handleClose() {
    if (isSubmitting) return;

    resetActionState();
    onClose();
  }

  async function reloadEvidence() {
    setEvidenceLoadError(false);
    const result = await detailQuery.refetch();

    if (!result.data?.evidenceUrl) {
      setEvidenceLoadError(true);
    }
  }

  async function handleApprove() {
    if (!verificationId) return;

    setActionError(null);

    try {
      await approveMutation.mutateAsync(verificationId);
      onResult(
        `Đã xác thực sinh viên cho ${detail?.tutorName ?? "gia sư"}.`,
        "status"
      );
      resetActionState();
      onClose();
    } catch (error) {
      const apiError = toApiError(error);

      if (apiError.status === 409) {
        onResult(apiError.message, "alert");
        resetActionState();
        onClose();
        return;
      }

      setActionError(error);
      setIsApproveConfirmOpen(false);
    }
  }

  async function handleReject(values: RejectFormValues) {
    if (!verificationId) return;

    const reason = values.reason.trim();

    if (!reason) {
      setError("reason", {
        type: "manual",
        message: "Vui lòng nhập lý do từ chối.",
      });
      return;
    }

    if (reason.length > 500) {
      setError("reason", {
        type: "manual",
        message: "Lý do từ chối không được vượt quá 500 ký tự.",
      });
      return;
    }

    setActionError(null);

    try {
      await rejectMutation.mutateAsync({
        verificationId,
        body: { reason },
      });
      onResult(
        `Đã từ chối yêu cầu của ${detail?.tutorName ?? "gia sư"}.`,
        "status"
      );
      resetActionState();
      onClose();
    } catch (error) {
      const apiError = toApiError(error);

      if (apiError.status === 409) {
        onResult(apiError.message, "alert");
        resetActionState();
        onClose();
        return;
      }

      setActionError(error);
    }
  }

  return (
    <>
      <Modal
        isOpen={verificationId !== null}
        onClose={handleClose}
        title="Chi tiết xác thực sinh viên"
        description="Kiểm tra thông tin và minh chứng do gia sư cung cấp."
        size="xl"
        closeOnBackdropClick={!isSubmitting}
        closeOnEscape={!isSubmitting}
        showCloseButton={!isSubmitting}
      >
        {detailQuery.isLoading && (
          <LoadingSpinner label="Đang tải chi tiết xác thực..." />
        )}

        {detailQuery.isError && (
          <div className="space-y-4">
            <ApiErrorAlert error={detailQuery.error} />
            <div className="flex justify-end">
              <Button
                className="min-h-11 sm:min-h-0"
                variant="outline"
                onClick={() => void detailQuery.refetch()}
              >
                Thử lại
              </Button>
            </div>
          </div>
        )}

        {detail && (
          <div className="space-y-6">
            {actionError !== null && (
              <ApiErrorAlert error={actionError} />
            )}

            <section className="grid gap-4 rounded-2xl bg-surface-container-low p-4 sm:grid-cols-2">
              <div>
                <p className="text-xs font-semibold text-on-surface-variant">
                  Họ tên gia sư
                </p>
                <p className="mt-1 font-semibold">{detail.tutorName}</p>
              </div>

              <div>
                <p className="text-xs font-semibold text-on-surface-variant">
                  Trạng thái
                </p>
                <div className="mt-1">
                  <Badge tone={VERIFICATION_STATUS_TONES[detail.status]}>
                    {VERIFICATION_STATUS_LABELS[detail.status]}
                  </Badge>
                </div>
              </div>

              <div>
                <p className="text-xs font-semibold text-on-surface-variant">
                  Email
                </p>
                <p className="mt-1 break-words">{detail.tutorEmail}</p>
              </div>

              <div>
                <p className="text-xs font-semibold text-on-surface-variant">
                  Số điện thoại
                </p>
                <p className="mt-1">{detail.tutorPhone}</p>
              </div>

              <div>
                <p className="text-xs font-semibold text-on-surface-variant">
                  Trường đại học
                </p>
                <p className="mt-1">{detail.university}</p>
              </div>

              <div>
                <p className="text-xs font-semibold text-on-surface-variant">
                  Mã sinh viên
                </p>
                <p className="mt-1">{detail.studentCode}</p>
              </div>

              <div>
                <p className="text-xs font-semibold text-on-surface-variant">
                  Ngày gửi
                </p>
                <p className="mt-1">
                  {detail.createdAtUtc
                    ? formatVietnamDateTime(detail.createdAtUtc)
                    : "—"}
                </p>
              </div>

              {detail.reviewedAtUtc && (
                <div>
                  <p className="text-xs font-semibold text-on-surface-variant">
                    Người xử lý
                  </p>
                  <p className="mt-1">
                    {detail.reviewedByName || "—"} ·{" "}
                    {formatVietnamDateTime(detail.reviewedAtUtc)}
                  </p>
                </div>
              )}
            </section>

            {detail.status === "Rejected" && detail.rejectReason && (
              <section className="rounded-2xl border border-error/30 bg-error-container/40 p-4">
                <h4 className="font-semibold text-on-error-container">
                  Lý do từ chối
                </h4>
                <p className="mt-1 whitespace-pre-wrap break-words text-sm text-on-error-container">
                  {detail.rejectReason}
                </p>
              </section>
            )}

            <section className="space-y-3">
              <h4 className="font-semibold">Minh chứng sinh viên</h4>

              {!detail.evidenceUrl || evidenceLoadError ? (
                <div className="space-y-3">
                  <p role="alert" className="text-sm text-error">
                    Chưa tải được minh chứng. Hãy thử tải lại.
                  </p>
                  <Button
                    className="min-h-11 sm:min-h-0"
                    variant="outline"
                    isLoading={detailQuery.isFetching}
                    onClick={() => void reloadEvidence()}
                  >
                    Tải lại minh chứng
                  </Button>
                </div>
              ) : isPdfUrl(detail.evidenceUrl) ? (
                <a
                  href={detail.evidenceUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 py-2 text-sm font-semibold text-on-primary"
                >
                  Mở minh chứng PDF
                </a>
              ) : (
                // Signed URL động nên không sử dụng next/image.
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={detail.evidenceUrl}
                  alt={`Minh chứng sinh viên của ${detail.tutorName}`}
                  onError={() => setEvidenceLoadError(true)}
                  className="max-h-[480px] w-full rounded-2xl border border-slate-200 bg-white object-contain"
                />
              )}
            </section>

            {detail.status === "Pending" && isRejecting && (
              <form
                onSubmit={handleSubmit(handleReject)}
                className="space-y-3 rounded-2xl border border-slate-200 p-4"
              >
                <label
                  htmlFor="rejectReason"
                  className="block text-sm font-semibold"
                >
                  Lý do<span className="ml-1 text-error">*</span>
                </label>

                <textarea
                  id="rejectReason"
                  autoFocus
                  maxLength={500}
                  rows={4}
                  disabled={isSubmitting}
                  aria-invalid={Boolean(errors.reason)}
                  aria-describedby="rejectReason-help"
                  {...register("reason")}
                  className="w-full resize-y rounded-2xl border border-slate-300 bg-surface-container-lowest px-4 py-3 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
                />

                <div className="flex justify-between gap-4 text-xs">
                  <p
                    id="rejectReason-help"
                    role={errors.reason ? "alert" : undefined}
                    className={
                      errors.reason
                        ? "text-error"
                        : "text-on-surface-variant"
                    }
                  >
                    {errors.reason?.message ??
                      "Lý do sẽ gửi cho gia sư, nêu rõ cần bổ sung gì."}
                  </p>
                  <span className="shrink-0 text-on-surface-variant">
                    {rejectReason.length}/500
                  </span>
                </div>

                <div className="flex justify-end gap-3">
                  <Button
                    className="min-h-11 sm:min-h-0"
                    variant="outline"
                    disabled={isSubmitting}
                    onClick={() => {
                      setIsRejecting(false);
                      resetRejectForm({ reason: "" });
                    }}
                  >
                    Hủy
                  </Button>
                  <Button
                    className="min-h-11 sm:min-h-0"
                    type="submit"
                    variant="danger"
                    isLoading={rejectMutation.isPending}
                  >
                    Xác nhận từ chối
                  </Button>
                </div>
              </form>
            )}

            <div className="flex flex-wrap justify-end gap-3">
              <Button
                className="min-h-11 sm:min-h-0"
                variant="outline"
                disabled={isSubmitting}
                onClick={handleClose}
              >
                Đóng
              </Button>

              {detail.status === "Pending" && !isRejecting && (
                <>
                  <Button
                    className="min-h-11 sm:min-h-0"
                    variant="danger"
                    disabled={isSubmitting}
                    onClick={() => {
                      setActionError(null);
                      setIsRejecting(true);
                    }}
                  >
                    Từ chối
                  </Button>
                  <Button
                    className="min-h-11 sm:min-h-0"
                    variant="primary"
                    disabled={isSubmitting}
                    onClick={() => {
                      setActionError(null);
                      setIsApproveConfirmOpen(true);
                    }}
                  >
                    Duyệt xác thực
                  </Button>
                </>
              )}
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        isOpen={isApproveConfirmOpen}
        onClose={() => setIsApproveConfirmOpen(false)}
        onConfirm={handleApprove}
        title="Duyệt xác thực sinh viên?"
        message={`Xác thực sinh viên ${
          detail?.tutorName ?? "này"
        }? Gia sư sẽ có huy hiệu Đã xác thực.`}
        confirmText="Duyệt xác thực"
        variant="primary"
        isLoading={approveMutation.isPending}
      />
    </>
  );
}