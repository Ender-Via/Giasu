"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";

import {
  ApiErrorAlert, Avatar, Button, ConfirmDialog, EmptyState, ErrorAlert, Input,
  LoadingSpinner, Modal, NoticeBanner, OverflowMenu, ReputationLine, Stars, Textarea,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { getMessageButtonLabel, useStartConversation } from "@/lib/conversations-api";
import {
  formatVietnamDateFromUtc, formatVietnamDateTime, getNowVietnamDateTimeLocal, toVietnamIsoString,
} from "@/lib/datetime";
import { useNotice } from "@/lib/use-notice";
import { formatMoney } from "@/lib/format";
import { EDUCATION_LEVEL_LABELS, TEACHING_MODE_LABELS } from "@/types/catalog";

import {
  UUID_PATTERN, useCandidateDecision, useParentCandidate,
  type CandidateDecision, type CandidateDetail, type CandidateReview,
} from "../../_lib/parent-candidates-api";
import { ACTION_LINK } from "../../_lib/parent-request-display";
import { CandidateStatus, CandidateVerification } from "./CandidateBadges";

const BACK_LINK = "inline-flex min-h-11 items-center text-sm font-semibold text-primary hover:underline";
const PANEL = "space-y-3 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4 shadow-sm sm:p-5";
const MAX_NOTE_LENGTH = 500;
const TRIAL_WINDOW_MINUTES = 30 * 24 * 60;

const SUCCESS_MESSAGES: Record<CandidateDecision["action"], string> = {
  reject: "Đã từ chối ứng viên.",
  "invite-trial": "Đã mời gia sư dạy thử.",
  hire: "Đã nhận gia sư chính thức. Tin đã chuyển sang Đã tuyển.",
  "not-hire": "Đã ghi nhận không nhận ứng viên sau buổi dạy thử.",
};

type FormAction = Exclude<CandidateDecision["action"], "hire">;

function validateTrialTime(value: string) {
  if (!value) return "Vui lòng chọn thời gian dạy thử";
  const scheduled = Date.parse(toVietnamIsoString(value));
  const now = Date.now();
  return (
    (Number.isFinite(scheduled) && scheduled > now && scheduled <= now + TRIAL_WINDOW_MINUTES * 60_000)
    || "Thời gian dạy thử phải trong 30 ngày tới"
  );
}

function DecisionForm({
  action, tutorName, onClose, onSubmit,
}: {
  action: FormAction;
  tutorName: string;
  onClose: () => void;
  onSubmit: (decision: CandidateDecision) => Promise<void>;
}) {
  const isTrial = action === "invite-trial";
  const title = isTrial
    ? "Mời " + tutorName + " dạy thử?"
    : action === "reject"
      ? "Từ chối ứng viên " + tutorName + "?"
      : "Không nhận " + tutorName + " sau buổi dạy thử?";
  const button = isTrial ? "Mời dạy thử" : action === "reject" ? "Từ chối" : "Không nhận";
  const { register, handleSubmit, control, formState: { errors, isSubmitting } } = useForm({
    defaultValues: { scheduled: "", note: "" },
  });
  const note = useWatch({ control, name: "note" });
  const [submitError, setSubmitError] = useState<unknown>(null);

  const submit = handleSubmit(async ({ scheduled, note }) => {
    setSubmitError(null);
    try {
      const trimmed = note.trim() || undefined;
      if (isTrial) {
        await onSubmit({
          action: "invite-trial",
          trialScheduledAtUtc: new Date(toVietnamIsoString(scheduled)).toISOString(),
          trialNote: trimmed,
        });
      } else {
        await onSubmit({ action, reason: trimmed });
      }
    } catch (error) {
      setSubmitError(error);
    }
  });

  return (
    <Modal
      isOpen
      title={title}
      description={isTrial
        ? "Gia sư sẽ nhận thông báo và không rút được phiếu sau khi được mời."
        : "Gia sư sẽ nhận thông báo."}
      onClose={onClose}
      closeOnEscape={!isSubmitting}
      closeOnBackdropClick={!isSubmitting}
      showCloseButton={!isSubmitting}
    >
      <form noValidate onSubmit={submit} className="space-y-4">
        <ApiErrorAlert error={submitError} />
        <fieldset disabled={isSubmitting} className="min-w-0 space-y-4">
          {isTrial && (
            <Input
              type="datetime-local"
              autoFocus
              label="Thời gian dạy thử"
              helperText="Giờ Việt Nam (UTC+7)"
              min={getNowVietnamDateTimeLocal(1)}
              max={getNowVietnamDateTimeLocal(TRIAL_WINDOW_MINUTES)}
              required
              error={errors.scheduled?.message}
              {...register("scheduled", { validate: validateTrialTime })}
            />
          )}
          <Textarea
            autoFocus={!isTrial}
            label={isTrial ? "Ghi chú (không bắt buộc)" : "Lý do (không bắt buộc)"}
            helperText={isTrial ? "Địa điểm, nội dung buổi thử." : "Lý do được gửi cho gia sư."}
            rows={4}
            maxLength={MAX_NOTE_LENGTH}
            showCount
            currentValue={note}
            error={errors.note?.message}
            {...register("note", {
              validate: (value) => value.trim().length <= MAX_NOTE_LENGTH
                || (isTrial ? "Ghi chú không quá 500 ký tự" : "Lý do không quá 500 ký tự"),
            })}
          />
        </fieldset>
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" className="min-h-11" onClick={onClose} disabled={isSubmitting}>Hủy</Button>
          <Button type="submit" className="min-h-11" variant={isTrial ? "primary" : "danger"} isLoading={isSubmitting}>
            {button}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

function CandidateProfile({ candidate }: { candidate: CandidateDetail }) {
  const { profile } = candidate;
  const area = profile.teachingMode === "Online" ? null : [profile.province, ...profile.teachingWards].filter(Boolean).join(" — ");
  return (
    <section className={PANEL}>
      <div className="space-y-1">
        <h2 className="break-words font-semibold text-on-surface">Hồ sơ: {profile.title}</h2>
        <p className="break-words text-sm text-on-surface-variant">
          {profile.subjectNames.join(", ")} · {EDUCATION_LEVEL_LABELS[profile.educationLevel]}
          {" · "}{TEACHING_MODE_LABELS[profile.teachingMode]}{area && " · " + area}
        </p>
        <p className="text-sm text-on-surface-variant">
          {formatMoney(profile.expectedFeePerSession)}/buổi · {profile.evidenceCount} minh chứng đã được duyệt
        </p>
      </div>
      {profile.description && (
        <div>
          <h3 className="text-sm font-semibold text-on-surface">Giới thiệu và kinh nghiệm</h3>
          <p className="whitespace-pre-wrap break-words text-sm text-on-surface-variant">{profile.description}</p>
        </div>
      )}
    </section>
  );
}

function RecentReviews({ reviews }: { reviews: CandidateReview[] }) {
  return (
    <section className={PANEL}>
      <h2 className="font-semibold text-on-surface">Đánh giá gần đây</h2>
      {reviews.length === 0 ? (
        <p className="text-sm text-on-surface-variant">Gia sư chưa có đánh giá nào.</p>
      ) : (
        <ul className="divide-y divide-slate-200">
          {reviews.map((review) => (
            <li key={review.id} className="space-y-1 py-3 text-sm first:pt-0 last:pb-0">
              <p className="flex flex-wrap items-center gap-x-2 text-on-surface-variant">
                <Stars value={review.stars} />
                <span>{formatVietnamDateFromUtc(review.createdAtUtc)}</span>
              </p>
              <p className="whitespace-pre-wrap break-words text-on-surface">
                {review.comment ?? <span className="text-on-surface-variant">Không có nhận xét.</span>}
              </p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function ParentCandidateScreen({ applicationId }: { applicationId: string }) {
  const router = useRouter();
  const query = useParentCandidate(applicationId);
  const startConversation = useStartConversation();
  const decision = useCandidateDecision(applicationId);
  const [action, setAction] = useState<CandidateDecision["action"] | null>(null);
  const { notice, setNotice } = useNotice();
  const candidate = query.data;
  const missing = !UUID_PATTERN.test(applicationId) || (query.isError && toApiError(query.error).status === 404);

  if (missing) {
    return (
      <div className="space-y-4 py-8">
        <h1 className="text-2xl font-bold text-on-surface">Hồ sơ ứng viên</h1>
        <div className="space-y-3 text-center">
          <EmptyState title="Không tìm thấy phiếu ứng tuyển." message="Phiếu không còn tồn tại hoặc không thuộc tin của bạn." />
          <Link href="/parent/jobs" className={ACTION_LINK}>Về danh sách tin</Link>
        </div>
      </div>
    );
  }

  if (!candidate) {
    return (
      <div className="space-y-4 py-8">
        <Link href="/parent/jobs" className={BACK_LINK}>← Tin tìm gia sư</Link>
        {query.isError
          ? <ErrorAlert message={toApiError(query.error).message} onRetry={() => void query.refetch()} />
          : <LoadingSpinner label="Đang tải hồ sơ ứng viên..." />}
      </div>
    );
  }

  const canDecide = candidate.requestAvailable && !query.isError;
  const messageLabel = getMessageButtonLabel(candidate.status, candidate.conversationId);
  const phone = candidate.status === "Hired" ? candidate.tutor.phone : undefined;
  const requestTitle = candidate.request.subjectName + " · " + EDUCATION_LEVEL_LABELS[candidate.request.educationLevel];

  function openConversation() {
    setNotice(null);
    startConversation.mutate(applicationId, {
      onSuccess: (conversation) => {
        if (conversation) {
          router.push(`/parent/chat?c=${conversation.id}`);
        } else {
          setNotice({ message: "Không thể mở hội thoại. Vui lòng thử lại.", role: "alert" });
        }
      },
      onError: (error) => setNotice({ message: toApiError(error).message, role: "alert" }),
    });
  }

  function openAction(nextAction: CandidateDecision["action"]) {
    setNotice(null);
    setAction(nextAction);
  }

  async function submit(nextDecision: CandidateDecision) {
    try {
      await decision.mutateAsync(nextDecision);
      setAction(null);
      setNotice({ message: SUCCESS_MESSAGES[nextDecision.action], role: "status" });
    } catch (error) {
      const apiError = toApiError(error);
      if (nextDecision.action === "hire" || apiError.status === 409 || apiError.status === 404) {
        setAction(null);
        setNotice({ message: apiError.message, role: "alert" });
      } else {
        throw error;
      }
    }
  }

  return (
    <div className="space-y-5 py-8">
      <Link href={"/parent/jobs/" + candidate.requestId} className={BACK_LINK}>← Ứng viên của tin {requestTitle}</Link>
      <h1 className="text-2xl font-bold text-on-surface">Hồ sơ ứng viên</h1>

      {notice && <NoticeBanner {...notice} onClose={() => setNotice(null)} />}
      {query.isError && (
        <ErrorAlert title="Không thể làm mới hồ sơ" message={toApiError(query.error).message} onRetry={() => void query.refetch()} />
      )}
      <section className={PANEL}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <Avatar name={candidate.tutor.fullName} url={candidate.tutor.avatarUrl} size="md" />
            <h2 className="break-words text-lg font-bold text-on-surface">{candidate.tutor.fullName}</h2>
            <CandidateVerification verified={candidate.tutor.verificationStatus === "Verified"} />
          </div>
          <CandidateStatus status={candidate.status} />
        </div>
        <p className="text-sm text-on-surface-variant">Ứng tuyển {formatVietnamDateTime(candidate.createdAtUtc)}</p>
        {/* Điểm uy tín gia sư (FR-28, S10-06), mọi trạng thái phiếu */}
        <ReputationLine label="Uy tín" reputation={candidate.reputation} />
        <dl className="space-y-1 text-sm">
          {candidate.university && (
            <div className="flex flex-wrap gap-x-1">
              <dt className="text-on-surface-variant">Trường:</dt>
              <dd className="font-semibold text-on-surface">{candidate.university}</dd>
            </div>
          )}
          <div className="flex flex-wrap gap-x-1">
            <dt className="text-on-surface-variant">Buổi dạy đã hoàn thành:</dt>
            <dd className="font-semibold text-on-surface">{candidate.completedSessions}</dd>
          </div>
        </dl>
        {phone && (
          <p className="text-sm text-on-surface">
            Điện thoại: <a href={"tel:" + phone} className="inline-flex min-h-11 items-center font-semibold text-primary hover:underline">{phone}</a>
          </p>
        )}
      </section>

      <section className={PANEL}>
        <h2 className="font-semibold text-on-surface">Lời giới thiệu cho tin này</h2>
        <p className="whitespace-pre-wrap break-words text-sm text-on-surface-variant">{candidate.introduction}</p>
      </section>

      <CandidateProfile candidate={candidate} />
      <RecentReviews reviews={candidate.recentReviews} />

      {candidate.status === "TrialInvited" && candidate.trialScheduledAtUtc && (
        <section className="space-y-2 rounded-2xl border border-amber-200 bg-amber-100 p-4 text-sm text-amber-800">
          <h2 className="font-semibold">Dạy thử lúc {formatVietnamDateTime(candidate.trialScheduledAtUtc)}</h2>
          {candidate.trialNote && <p className="whitespace-pre-wrap break-words">{candidate.trialNote}</p>}
        </section>
      )}
      {(candidate.status === "Rejected" || candidate.status === "NotHired") && candidate.decisionReason && (
        <p className="whitespace-pre-wrap break-words rounded-2xl bg-surface-container-low p-4 text-sm text-on-surface-variant">
          Bạn đã ghi: {candidate.decisionReason}
        </p>
      )}

      <div
        className="flex flex-wrap items-center justify-end gap-2"
        role="group"
        aria-label="Thao tác ứng viên"
      >
        {canDecide && candidate.status === "Viewed" && (
          <>
            <Button variant="danger" className="min-h-11" onClick={() => openAction("reject")}>Từ chối</Button>
            <Button className="min-h-11" onClick={() => openAction("invite-trial")}>Mời dạy thử</Button>
          </>
        )}
        {canDecide && candidate.status === "TrialInvited" && (
          <>
            <Button variant="danger" className="min-h-11" onClick={() => openAction("not-hire")}>Không nhận</Button>
            <Button className="min-h-11" onClick={() => openAction("hire")}>Nhận chính thức</Button>
          </>
        )}
        {messageLabel && (candidate.conversationId ? (
          <Link href={`/parent/chat?c=${candidate.conversationId}`} className={ACTION_LINK}>
            {messageLabel}
          </Link>
        ) : (
          <Button
            variant="outline"
            className="min-h-11"
            onClick={openConversation}
            isLoading={startConversation.isPending}
          >
            {messageLabel}
          </Button>
        ))}
        <OverflowMenu>
          <Link
            href={`/parent/reports/new?applicationId=${applicationId}`}
            className="flex min-h-11 items-center rounded-xl px-3 text-sm font-medium text-error hover:bg-surface-container-low"
          >
            Báo cáo vi phạm
          </Link>
        </OverflowMenu>
      </div>

      {action === "hire" ? (
        <ConfirmDialog
          isOpen
          title={"Nhận " + candidate.tutor.fullName + " dạy chính thức?"}
          message="Tin sẽ chuyển Đã tuyển và các ứng viên còn lại được báo không được nhận. Không hoàn tác được."
          confirmText="Nhận chính thức"
          onClose={() => setAction(null)}
          onConfirm={() => submit({ action: "hire" })}
          isLoading={decision.isPending}
        />
      ) : action ? (
        <DecisionForm
          key={action}
          action={action}
          tutorName={candidate.tutor.fullName}
          onClose={() => setAction(null)}
          onSubmit={submit}
        />
      ) : null}
    </div>
  );
}
