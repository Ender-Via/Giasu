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
import type { BadgeTone } from "@/components/Badge";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import { formatMoney } from "@/lib/format";
import {
  EDUCATION_LEVEL_LABELS,
  TEACHING_MODE_LABELS,
} from "@/types/catalog";
import type { AdminJobReviewStatus } from "@/types/admin-review";

import {
  useAdminJobDetail,
  useApproveJob,
  useRejectJob,
} from "../_lib/admin-jobs-api";

interface Props {
  requestId: string | null;
  onClose: () => void;
  onResult: (message: string, role: "status" | "alert") => void;
}

interface RejectFormValues {
  reason: string;
}

const LABELS: Record<AdminJobReviewStatus, string> = {
  PendingReview: "Chờ duyệt",
  Recruiting: "Đang tuyển",
  Rejected: "Bị từ chối",
  Hired: "Đã tuyển",
  Closed: "Đã đóng",
};

const TONES: Record<
  AdminJobReviewStatus,
  BadgeTone
> = {
  PendingReview: "warning",
  Recruiting: "positive",
  Rejected: "danger",
  Hired: "info",
  Closed: "neutral",
};

export default function JobReviewModal({
  requestId,
  onClose,
  onResult,
}: Props) {
  const [approveConfirm, setApproveConfirm] = useState(false);
  const [rejecting, setRejecting] = useState(false);
  const [actionError, setActionError] = useState<unknown>(null);

    const {
    control,
    register,
    handleSubmit,
    reset: resetReasonForm,
    setError,
    formState: { errors },
  } = useForm<RejectFormValues>({
    defaultValues: { reason: "" },
  });

  const reason = useWatch({
    control,
    name: "reason",
    defaultValue: "",
  });
  
  const query = useAdminJobDetail(requestId);
  const approve = useApproveJob();
  const reject = useRejectJob();

  const item = query.data;
  const submitting = approve.isPending || reject.isPending;

  function reset() {
    setApproveConfirm(false);
    setRejecting(false);
    resetReasonForm({ reason: "" });
    setActionError(null);
  }

  function close() {
    if (!submitting) {
      reset();
      onClose();
    }
  }

  async function handleApprove() {
    if (!requestId || !item) return;

    try {
      await approve.mutateAsync({ id: requestId, body: { expectedUpdatedAtUtc: item.updatedAtUtc } });
      onResult("Đã duyệt tin tìm gia sư.", "status");
      reset();
      onClose();
    } catch (error) {
      if (toApiError(error).status === 409) {
        onResult(toApiError(error).message, "alert");
        reset();
        onClose();
      } else {
        setActionError(error);
        setApproveConfirm(false);
      }
    }
  }

  async function handleReject(values: RejectFormValues) {
    if (!requestId || !item) return;

    const clean = values.reason.trim();

    if (!clean) {
      setError("reason", {
        type: "manual",
        message: "Vui lòng nhập lý do từ chối.",
      });
      return;
    }

    if (clean.length > 500) {
      setError("reason", {
        type: "manual",
        message: "Lý do không quá 500 ký tự.",
      });
      return;
    }

    setActionError(null);

    try {
      await reject.mutateAsync({
        id: requestId,
        body: { reason: clean, expectedUpdatedAtUtc: item.updatedAtUtc },
      });
      onResult("Đã từ chối tin và gửi lý do cho phụ huynh.", "status");
      reset();
      onClose();
    } catch (error) {
      if (toApiError(error).status === 409) {
        onResult(toApiError(error).message, "alert");
        reset();
        onClose();
      } else {
        setActionError(error);
      }
    }
  }

  const title =
    item?.title ||
    (item
      ? `${item.subjectName} · ${
          EDUCATION_LEVEL_LABELS[
            item.educationLevel as keyof typeof EDUCATION_LEVEL_LABELS
          ] ?? item.educationLevel
        }`
      : "tin tìm gia sư");

  return (
    <>
      <Modal
        isOpen={Boolean(requestId)}
        onClose={close}
        title="Tin tìm gia sư"
        description="Kiểm tra nội dung và thông tin phụ huynh trước khi xử lý."
        size="xl"
        closeOnBackdropClick={!submitting}
        closeOnEscape={!submitting}
        showCloseButton={!submitting}
      >
        {query.isLoading && (
          <LoadingSpinner label="Đang tải chi tiết tin..." />
        )}

        {query.isError && (
          <div className="space-y-4">
            <ApiErrorAlert error={query.error} />
            <div className="flex justify-end">
              <Button
                className="min-h-11 sm:min-h-0"
                variant="outline"
                onClick={() => void query.refetch()}
              >
                Thử lại
              </Button>
            </div>
          </div>
        )}

        {item && (
          <div className="space-y-5">
            {actionError !== null && (
              <ApiErrorAlert error={actionError} />
            )}

            <section className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-surface-container-low p-4">
              <Badge tone={TONES[item.status]}>
                {LABELS[item.status]}
              </Badge>
              <span className="text-sm">
                Gửi lúc{" "}
{item.submittedAtUtc
  ? formatVietnamDateTime(item.submittedAtUtc)
  : "—"}
              </span>
            </section>

            {item.rejectReason && (
              <section className="rounded-2xl border border-error/30 bg-error-container/40 p-4">
                <h3 className="font-semibold text-on-error-container">
                  {item.status === "PendingReview"
                    ? "Lần trước bị từ chối"
                    : "Lý do từ chối"}
                </h3>
                <p className="mt-1 whitespace-pre-wrap text-sm text-on-error-container">
                  {item.rejectReason}
                </p>
              </section>
            )}

            <section className="grid gap-4 rounded-2xl border border-slate-200 p-4 sm:grid-cols-2">
              <div>
                <p className="text-xs font-semibold text-on-surface-variant">
                  Phụ huynh
                </p>
                <p className="mt-1 font-semibold">
                  {item.parent.fullName}
                </p>
                <p className="mt-1 break-words text-sm">
                  {item.parent.email}
                </p>
                <p className="mt-1 text-sm">{item.parent.phone}</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-on-surface-variant">
                  Học sinh
                </p>
                <p className="mt-1 font-semibold">
                  {EDUCATION_LEVEL_LABELS[item.educationLevel as keyof typeof EDUCATION_LEVEL_LABELS] ?? item.educationLevel}
                </p>
                <p className="mt-1 text-sm">
                  Lớp {item.studentGradeLevel}
                </p>
              </div>
            </section>

            <section className="space-y-3 rounded-2xl bg-surface-container-low p-4">
              <h3 className="text-lg font-bold">{title}</h3>
              <p className="text-sm">
                {EDUCATION_LEVEL_LABELS[
                  item.educationLevel as keyof typeof EDUCATION_LEVEL_LABELS
                ] ?? item.educationLevel}{" "}
                ·{" "}
                {TEACHING_MODE_LABELS[
                  item.teachingMode as keyof typeof TEACHING_MODE_LABELS
                ] ?? item.teachingMode}{" "}
                ·{" "}
                {item.teachingMode === "Online"
                  ? "Trực tuyến"
                  : [item.province, item.ward]
                      .filter(Boolean)
                      .join(" — ")}
              </p>
              {item.teachingMode !== "Online" && item.address && (
                <p className="text-sm">
                  <span className="font-semibold">Địa chỉ:</span>{" "}
                  {item.address}
                </p>
              )}
              <p className="text-sm font-semibold">
                {item.sessionsPerWeek} buổi/tuần ·{" "}
                {formatMoney(item.minFee)} – {formatMoney(item.maxFee)}/buổi
              </p>
              <div>
                <h4 className="text-sm font-semibold">
                  Yêu cầu với gia sư
                </h4>
                <p className="mt-1 whitespace-pre-wrap break-words text-sm">
                  {item.requirements}
                </p>
              </div>
            </section>

            {item.status === "PendingReview" && rejecting && (
              <form
                onSubmit={handleSubmit(handleReject)}
                className="space-y-3 rounded-2xl border border-slate-200 p-4"
              >
                <label
                  htmlFor="job-reject-reason"
                  className="block text-sm font-semibold"
                >
                  Lý do<span className="ml-1 text-error">*</span>
                </label>
                <textarea
                  id="job-reject-reason"
                  autoFocus
                  maxLength={500}
                  rows={4}
                  disabled={submitting}
                  aria-invalid={Boolean(errors.reason)}
                  {...register("reason")}
                  className="w-full resize-y rounded-2xl border border-slate-300 bg-white px-4 py-3 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
                />
                <div className="flex justify-between gap-3 text-xs">
                  <p
                    role={errors.reason ? "alert" : undefined}
                    className={
                      errors.reason
                        ? "text-error"
                        : "text-on-surface-variant"
                    }
                  >
                    {errors.reason?.message ||
                      "Lý do sẽ gửi cho phụ huynh, nêu rõ cần sửa gì để tin được duyệt."}
                  </p>
                  <span className="shrink-0">{reason.length}/500</span>
                </div>
                <div className="flex justify-end gap-3">
                  <Button
                    className="min-h-11 sm:min-h-0"
                    variant="outline"
                    onClick={() => {
                      setRejecting(false);
                      resetReasonForm({ reason: "" });
                    }}
                  >
                    Hủy
                  </Button>
                  <Button
                    className="min-h-11 sm:min-h-0"
                    type="submit"
                    variant="danger"
                    isLoading={reject.isPending}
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
                disabled={submitting}
                onClick={close}
              >
                Đóng
              </Button>
              {item.status === "PendingReview" && !rejecting && (
                <>
                  <Button
                    className="min-h-11 sm:min-h-0"
                    variant="danger"
                    disabled={submitting}
                    onClick={() => {
                      setActionError(null);
                      setRejecting(true);
                    }}
                  >
                    Từ chối
                  </Button>
                  <Button
                    className="min-h-11 sm:min-h-0"
                    variant="primary"
                    disabled={submitting}
                    onClick={() => {
                      setActionError(null);
                      setApproveConfirm(true);
                    }}
                  >
                    Duyệt tin
                  </Button>
                </>
              )}
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        isOpen={approveConfirm}
        onClose={() => setApproveConfirm(false)}
        onConfirm={handleApprove}
        title="Duyệt tin tìm gia sư?"
        message={`Duyệt tin ${title} của ${
          item?.parent.fullName ?? "phụ huynh"
        }? Tin sẽ hiển thị với gia sư trong 30 ngày.`}
        confirmText="Duyệt tin"
        variant="primary"
        isLoading={approve.isPending}
      />
    </>
  );
}