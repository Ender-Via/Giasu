"use client";

/* eslint-disable @next/next/no-img-element -- URLs are signed dynamically by the private evidence storage. */

import { useState } from "react";
import { useForm } from "react-hook-form";

import {
  ApiErrorAlert,
  Avatar,
  Badge,
  Button,
  ConfirmDialog,
  LoadingSpinner,
  Modal,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import { formatMoney } from "@/lib/format";
import {
  EDUCATION_LEVEL_LABELS,
  TEACHING_MODE_LABELS,
} from "@/types/catalog";
import {
  VERIFICATION_STATUS_LABELS,
  VERIFICATION_STATUS_TONES,
} from "@/types/student-verification";
import {
  TUTOR_PROFILE_STATUS_LABELS,
  TUTOR_PROFILE_STATUS_TONES,
} from "@/types/tutor-profile";

import {
  useAdminTutorProfileDetail,
  useApproveTutorProfile,
  useRejectTutorProfile,
} from "../_lib/admin-tutor-profiles-api";

interface Props {
  profileId: string | null;
  onClose: () => void;
  onResult: (message: string, role: "status" | "alert") => void;
}

interface RejectFormValues {
  reason: string;
}

function evidenceIsPdf(fileName: string, contentType: string, url: string) {
  if (
    contentType === "application/pdf" ||
    fileName.toLowerCase().endsWith(".pdf")
  ) {
    return true;
  }

  try {
    return new URL(url).pathname.toLowerCase().endsWith(".pdf");
  } catch {
    return false;
  }
}

export default function TutorProfileReviewModal({
  profileId,
  onClose,
  onResult,
}: Props) {
  const [approveConfirm, setApproveConfirm] = useState(false);
  const [rejecting, setRejecting] = useState(false);
  const [actionError, setActionError] = useState<unknown>(null);
  const [failedEvidenceIds, setFailedEvidenceIds] = useState<string[]>([]);

  const {
    register,
    handleSubmit,
    reset: resetReasonForm,
    setError,
    formState: { errors },
  } = useForm<RejectFormValues>({
    defaultValues: { reason: "" },
  });

  const query = useAdminTutorProfileDetail(profileId);
  const approve = useApproveTutorProfile();
  const reject = useRejectTutorProfile();

  const item = query.data;
  const submitting = approve.isPending || reject.isPending;

  function reset() {
    setApproveConfirm(false);
    setRejecting(false);
    resetReasonForm({ reason: "" });
    setActionError(null);
    setFailedEvidenceIds([]);
  }

  function close() {
    if (!submitting) {
      reset();
      onClose();
    }
  }

  async function handleApprove() {
    if (!profileId) {
      return;
    }

    try {
      await approve.mutateAsync({ id: profileId });
      onResult(
        `Đã duyệt hồ sơ “${item?.title ?? "gia sư"}”.`,
        "status"
      );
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
    if (!profileId) {
      return;
    }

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
        message: "Lý do không quá 500 ký tự.",
      });
      return;
    }

    setActionError(null);

    try {
      await reject.mutateAsync({
        id: profileId,
        body: { reason },
      });
      onResult(
        `Đã từ chối hồ sơ của ${item?.tutor.fullName ?? "gia sư"}.`,
        "status"
      );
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

  return (
    <>
      <Modal
        isOpen={Boolean(profileId)}
        onClose={close}
        title="Hồ sơ gia sư"
        description="Đối chiếu thông tin hồ sơ và minh chứng."
        size="xl"
        closeOnBackdropClick={!submitting}
        closeOnEscape={!submitting}
        showCloseButton={!submitting}
      >
        {query.isLoading && (
          <LoadingSpinner label="Đang tải hồ sơ gia sư..." />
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

            <section className="grid gap-4 rounded-2xl bg-surface-container-low p-4 sm:grid-cols-2">
              <div>
                <p className="text-xs font-semibold text-on-surface-variant">
                  Gia sư
                </p>
                <div className="mt-1 flex items-center gap-3">
                  <Avatar name={item.tutor.fullName} url={item.tutor.avatarUrl} size="md" />
                  <p className="min-w-0 break-words font-semibold">{item.tutor.fullName}</p>
                </div>
                <p className="mt-1 break-words text-sm">
                  {item.tutor.email}
                </p>
                <p className="mt-1 text-sm">{item.tutor.phone}</p>
              </div>

              <div>
                <p className="text-xs font-semibold text-on-surface-variant">
                  Xác thực sinh viên
                </p>
                <div className="mt-1">
                  <Badge
                    tone={
                      VERIFICATION_STATUS_TONES[
                        item.tutor
                          .verificationStatus as keyof typeof VERIFICATION_STATUS_TONES
                      ]
                    }
                  >
                    {
                      VERIFICATION_STATUS_LABELS[
                        item.tutor
                          .verificationStatus as keyof typeof VERIFICATION_STATUS_LABELS
                      ]
                    }
                  </Badge>
                </div>

                <p className="mt-3 text-xs font-semibold text-on-surface-variant">
                  Trạng thái hồ sơ
                </p>
                <div className="mt-1">
                  <Badge tone={TUTOR_PROFILE_STATUS_TONES[item.status]}>
                    {TUTOR_PROFILE_STATUS_LABELS[item.status]}
                  </Badge>
                </div>

                <p className="mt-2 text-sm">
                  Gửi lúc{" "}
{item.submittedAtUtc
  ? formatVietnamDateTime(item.submittedAtUtc)
  : "—"}
                </p>
              </div>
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

            <section className="space-y-3">
              <div>
                <h3 className="text-lg font-bold">{item.title}</h3>
                <p className="mt-1 text-sm text-on-surface-variant">
                  {item.subjects.map((subject) => subject.name).join(", ")} ·{" "}
                  {EDUCATION_LEVEL_LABELS[item.educationLevel] ??
                    item.educationLevel}{" "}
                  ·{" "}
                  {TEACHING_MODE_LABELS[item.teachingMode] ??
                    item.teachingMode}
                </p>
                <p className="mt-1 text-sm">
                  {item.teachingMode === "Online"
                    ? "Trực tuyến"
                    : [item.province, ...item.teachingWards]
                        .filter(Boolean)
                        .join(" — ")}
                </p>
                <p className="mt-2 font-semibold">
                  {formatMoney(item.expectedFeePerSession)}/buổi
                </p>
              </div>

              <p className="whitespace-pre-wrap break-words text-sm">
                {item.description || "Chưa có phần giới thiệu."}
              </p>
            </section>

            <section className="space-y-3">
              <h3 className="font-semibold">
                Minh chứng ({item.evidences.length})
              </h3>

              {item.evidences.map((evidence) => (
                <div
                  key={evidence.id}
                  className="rounded-2xl border border-slate-200 p-3"
                >
                  <p className="mb-2 text-sm font-medium">
                    {evidence.fileName}
                  </p>

                  {failedEvidenceIds.includes(evidence.id) ||
                  !evidence.url ? (
                    <div className="flex flex-wrap items-center gap-3">
                      <span role="alert" className="text-sm text-error">
                        Không tải được tệp minh chứng.
                      </span>
                      <Button
                        className="min-h-11 sm:min-h-0"
                        size="sm"
                        variant="outline"
                        isLoading={query.isFetching}
                        onClick={() => {
                          setFailedEvidenceIds((ids) =>
                            ids.filter((id) => id !== evidence.id)
                          );
                          void query.refetch();
                        }}
                      >
                        Tải lại
                      </Button>
                    </div>
                  ) : evidenceIsPdf(
                      evidence.fileName,
                      evidence.contentType,
                      evidence.url
                    ) ? (
                    <a
                      className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 py-2 text-sm font-semibold text-on-primary"
                      href={evidence.url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Mở tệp PDF
                    </a>
                  ) : (
                    <>
                      <span className="sr-only">
                        URL minh chứng có thời hạn, tải ảnh trực tiếp từ kho
                        riêng.
                      </span>
                      <img
                        src={evidence.url}
                        alt={`Minh chứng ${evidence.fileName} của ${item.tutor.fullName}`}
                        onError={() =>
                          setFailedEvidenceIds((ids) => [
                            ...ids,
                            evidence.id,
                          ])
                        }
                        className="max-h-[420px] w-full rounded-xl border border-slate-200 bg-white object-contain"
                      />
                    </>
                  )}
                </div>
              ))}
            </section>

            {item.status === "PendingReview" && rejecting && (
              <form
                onSubmit={handleSubmit(handleReject)}
                className="space-y-3 rounded-2xl border border-slate-200 p-4"
              >
                <label
                  htmlFor="profile-reject-reason"
                  className="block text-sm font-semibold"
                >
                  Lý do<span className="ml-1 text-error">*</span>
                </label>

                <textarea
                  id="profile-reject-reason"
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
                      "Lý do sẽ gửi cho gia sư, nêu rõ cần sửa hoặc bổ sung gì."}
                  </p>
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
                    Duyệt hồ sơ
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
        title="Duyệt hồ sơ gia sư?"
        message={`Duyệt hồ sơ “${item?.title ?? ""}” của ${
          item?.tutor.fullName ?? "gia sư"
        }? Gia sư dùng được hồ sơ này để ứng tuyển.`}
        confirmText="Duyệt hồ sơ"
        variant="primary"
        isLoading={approve.isPending}
      />
    </>
  );
}