"use client";

import Link from "next/link";
import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { ApiErrorAlert } from "./ApiErrorAlert";
import { Button } from "./Button";
import { Textarea } from "./Form";
import { Modal } from "./Modal";
import { ErrorAlert, LoadingSpinner } from "./StateFeedback";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateFromUtc } from "@/lib/datetime";
import {
  commentRules,
  replyRules,
  REVIEW_COMMENT_MAX_LENGTH,
  REVIEW_REPLY_MAX_LENGTH,
  starsRules,
} from "@/lib/review-rules";
import { useCreateReview, useReplyReview, useRoadmapReviews } from "@/lib/reviews-api";
import type { RoadmapStatus } from "@/types/learning-roadmap";
import { MAX_STARS, STAR_LABELS, type ReviewResponse } from "@/types/review";

const STAR_VALUES = Array.from({ length: MAX_STARS }, (_, index) => index + 1);

// "★★★★☆" kèm câu đọc cho trình đọc màn hình
export function Stars({ value }: { value: number }) {
  return (
    <span role="img" aria-label={`${value} trên ${MAX_STARS} sao`} className="text-amber-600 tracking-wider">
      {"★".repeat(value)}
      {"☆".repeat(MAX_STARS - value)}
    </span>
  );
}

function ReviewContent({
  review,
  showReviewer,
  replierLabel,
}: {
  review: ReviewResponse;
  showReviewer: boolean;
  replierLabel: string;
}) {
  return (
    <div className="space-y-2 text-sm">
      <p className="flex flex-wrap items-center gap-x-2 text-on-surface-variant">
        <Stars value={review.stars} />
        {showReviewer ? <span className="font-medium text-on-surface">{review.reviewerName}</span> : null}
        <span>{formatVietnamDateFromUtc(review.createdAtUtc)}</span>
      </p>
      <p className="whitespace-pre-wrap break-words text-on-surface">
        {review.comment ?? <span className="text-on-surface-variant">Không có nhận xét.</span>}
      </p>
      {review.reply !== null ? (
        <div className="border-l-2 border-slate-200 pl-3">
          <p className="text-xs text-on-surface-variant">
            Phản hồi của {replierLabel}
            {review.repliedAtUtc ? ` · ${formatVietnamDateFromUtc(review.repliedAtUtc)}` : ""}
          </p>
          <p className="whitespace-pre-wrap break-words text-on-surface">{review.reply}</p>
        </div>
      ) : null}
    </div>
  );
}

function ReviewBox({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="min-w-0 space-y-3 rounded-xl border border-slate-200 p-4">
      <h3 className="text-sm font-bold text-on-surface">{title}</h3>
      {children}
    </div>
  );
}

// Nhóm 5 nút sao dạng radio: phím mũi tên đổi lựa chọn, chỉ nút đang chọn nhận Tab
function StarPicker({
  value,
  onChange,
  disabled,
  error,
}: {
  value: number | null;
  onChange: (value: number) => void;
  disabled: boolean;
  error?: string;
}) {
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const focusable = value ?? 1;

  function select(next: number) {
    onChange(next);
    buttons.current[next - 1]?.focus();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>, current: number) {
    if (event.key === "ArrowRight" || event.key === "ArrowUp") {
      event.preventDefault();
      select(current === MAX_STARS ? 1 : current + 1);
    } else if (event.key === "ArrowLeft" || event.key === "ArrowDown") {
      event.preventDefault();
      select(current === 1 ? MAX_STARS : current - 1);
    }
  }

  return (
    <div className="space-y-1">
      <p id="review-stars-label" className="text-sm font-semibold text-on-surface">
        Số sao <span className="text-error">*</span>
      </p>
      <div
        role="radiogroup"
        aria-labelledby="review-stars-label"
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? "review-stars-error" : undefined}
        className="flex gap-1"
      >
        {STAR_VALUES.map((star) => {
          const filled = value !== null && star <= value;
          return (
            <button
              key={star}
              ref={(node) => {
                buttons.current[star - 1] = node;
              }}
              type="button"
              role="radio"
              aria-checked={value === star}
              aria-label={`${star} sao — ${STAR_LABELS[star]}`}
              tabIndex={star === focusable ? 0 : -1}
              disabled={disabled}
              onClick={() => onChange(star)}
              onKeyDown={(event) => handleKeyDown(event, star)}
              className={`inline-flex min-h-11 min-w-11 items-center justify-center rounded-full text-3xl leading-none transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-60 ${
                filled ? "text-amber-600" : "text-slate-300 hover:text-amber-400"
              }`}
            >
              <span aria-hidden="true">★</span>
            </button>
          );
        })}
      </div>
      <p className="min-h-5 text-sm text-on-surface-variant" aria-live="polite">
        {value !== null ? STAR_LABELS[value] : ""}
      </p>
      {error ? (
        <p id="review-stars-error" role="alert" className="text-xs font-medium text-error">
          {error}
        </p>
      ) : null}
    </div>
  );
}

function CreateReviewDialog({
  roadmapId,
  counterpartLabel,
  onClose,
  onCreated,
}: {
  roadmapId: string;
  counterpartLabel: string;
  onClose: () => void;
  onCreated: () => void;
}) {
  const mutation = useCreateReview(roadmapId);
  const {
    control,
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<{ stars: number | null; comment: string }>({ defaultValues: { stars: null, comment: "" } });
  const comment = useWatch({ control, name: "comment" });
  const pending = mutation.isPending;

  function submit({ stars, comment }: { stars: number | null; comment: string }) {
    if (stars === null) return;
    const trimmed = comment.trim();
    mutation.mutate(
      { stars, comment: trimmed ? trimmed : null },
      { onSuccess: onCreated }
    );
  }

  return (
    <Modal
      isOpen
      title={`Đánh giá ${counterpartLabel}`}
      onClose={() => {
        if (!pending) onClose();
      }}
      closeOnEscape={!pending}
      closeOnBackdropClick={!pending}
      showCloseButton={!pending}
      className="max-h-[calc(100dvh-2rem)] overflow-y-auto"
    >
      <form noValidate className="space-y-4" onSubmit={handleSubmit(submit)}>
        <ApiErrorAlert error={mutation.error} />
        <Controller
          control={control}
          name="stars"
          rules={starsRules}
          render={({ field }) => (
            <StarPicker
              value={field.value}
              onChange={field.onChange}
              disabled={pending}
              error={errors.stars?.message}
            />
          )}
        />
        <Textarea
          label="Nhận xét (không bắt buộc)"
          maxLength={REVIEW_COMMENT_MAX_LENGTH}
          showCount
          currentValue={comment}
          disabled={pending}
          rows={4}
          {...register("comment", commentRules)}
          error={errors.comment?.message}
        />
        <p className="text-xs text-on-surface-variant">
          Đánh giá hiện ngay cho {counterpartLabel} và không sửa, xóa được sau khi gửi.
        </p>
        <div className="flex justify-end gap-2">
          <Button className="min-h-11 sm:min-h-0" variant="outline" disabled={pending} onClick={onClose}>
            Hủy
          </Button>
          <Button className="min-h-11 sm:min-h-0" type="submit" isLoading={pending}>
            Gửi đánh giá
          </Button>
        </div>
      </form>
    </Modal>
  );
}

function ReplyReviewDialog({
  review,
  onClose,
  onReplied,
}: {
  review: ReviewResponse;
  onClose: () => void;
  onReplied: () => void;
}) {
  const mutation = useReplyReview(review.id);
  const {
    control,
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<{ reply: string }>({ defaultValues: { reply: "" } });
  const reply = useWatch({ control, name: "reply" });
  const pending = mutation.isPending;

  return (
    <Modal
      isOpen
      title="Phản hồi đánh giá"
      onClose={() => {
        if (!pending) onClose();
      }}
      closeOnEscape={!pending}
      closeOnBackdropClick={!pending}
      showCloseButton={!pending}
      className="max-h-[calc(100dvh-2rem)] overflow-y-auto"
    >
      <form
        noValidate
        className="space-y-4"
        onSubmit={handleSubmit(({ reply }) => mutation.mutate({ reply: reply.trim() }, { onSuccess: onReplied }))}
      >
        <ApiErrorAlert error={mutation.error} />
        <div className="rounded-xl bg-surface-container-low p-3">
          <ReviewContent review={review} showReviewer replierLabel="bạn" />
        </div>
        <Textarea
          autoFocus
          label="Phản hồi"
          required
          maxLength={REVIEW_REPLY_MAX_LENGTH}
          showCount
          currentValue={reply}
          disabled={pending}
          rows={4}
          {...register("reply", replyRules)}
          error={errors.reply?.message}
        />
        <p className="text-xs text-on-surface-variant">
          Mỗi đánh giá chỉ phản hồi được một lần và không sửa được sau khi gửi.
        </p>
        <div className="flex justify-end gap-2">
          <Button className="min-h-11 sm:min-h-0" variant="outline" disabled={pending} onClick={onClose}>
            Hủy
          </Button>
          <Button className="min-h-11 sm:min-h-0" type="submit" isLoading={pending}>
            Gửi phản hồi
          </Button>
        </div>
      </form>
    </Modal>
  );
}

// SCR-TUT-08 [7], SCR-PAR-07 [7] — Khối Đánh giá hai chiều của một lộ trình (FR-27, D29).
// counterpartLabel là tên bên kia viết thường: "phụ huynh" hoặc "gia sư".
export function RoadmapReviews({
  roadmapId,
  applicationId,
  status,
  counterpartLabel,
  reportPath,
  onSuccess,
}: {
  roadmapId: string;
  applicationId: string;
  status: RoadmapStatus;
  counterpartLabel: string;
  reportPath: string;
  onSuccess: (message: string) => void;
}) {
  const visible = status === "Active" || status === "Ended";
  const query = useRoadmapReviews(roadmapId, visible);
  const [dialog, setDialog] = useState<"create" | "reply" | null>(null);

  if (!visible) return null;

  const data = query.data;
  const counterpartTitle = counterpartLabel.charAt(0).toUpperCase() + counterpartLabel.slice(1);

  return (
    <section
      aria-labelledby="roadmap-reviews-title"
      className="space-y-3 rounded-2xl border border-slate-200/90 bg-surface-container-lowest p-4 shadow-sm sm:p-5"
    >
      <h2 id="roadmap-reviews-title" className="text-lg font-bold text-on-surface">
        Đánh giá
      </h2>

      {query.isError ? (
        <ErrorAlert
          title="Không tải được đánh giá."
          message={toApiError(query.error).message}
          onRetry={() => void query.refetch()}
        />
      ) : null}

      {data === undefined ? (
        query.isPending && !query.isError ? <LoadingSpinner label="Đang tải đánh giá..." /> : null
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          <ReviewBox title={`Bạn đánh giá ${counterpartLabel}`}>
            {data.myReview ? (
              <ReviewContent review={data.myReview} showReviewer={false} replierLabel={counterpartLabel} />
            ) : data.canReview ? (
              <div className="space-y-3 text-sm">
                <p className="text-on-surface-variant">Bạn chưa đánh giá {counterpartLabel}.</p>
                <Button className="min-h-11 sm:min-h-0" size="sm" onClick={() => setDialog("create")}>
                  Viết đánh giá
                </Button>
              </div>
            ) : (
              <p className="text-sm text-on-surface-variant">
                Bạn có thể đánh giá sau khi lộ trình có ít nhất một buổi học hoàn thành.
              </p>
            )}
          </ReviewBox>

          <ReviewBox title={`${counterpartTitle} đánh giá bạn`}>
            {data.receivedReview ? (
              <div className="space-y-3">
                <ReviewContent review={data.receivedReview} showReviewer replierLabel="bạn" />
                {data.receivedReview.reply === null ? (
                  <Button
                    className="min-h-11 sm:min-h-0"
                    variant="outline"
                    size="sm"
                    onClick={() => setDialog("reply")}
                  >
                    Phản hồi
                  </Button>
                ) : null}
                {/* MVP không kiểm duyệt đánh giá; nội dung xúc phạm báo cáo qua FR-30 */}
                <p className="text-xs text-on-surface-variant">
                  Nội dung không phù hợp?{" "}
                  <Link
                    href={`${reportPath}?applicationId=${applicationId}`}
                    className="font-semibold text-primary hover:underline"
                  >
                    Báo cáo vi phạm
                  </Link>
                </p>
              </div>
            ) : (
              <p className="text-sm text-on-surface-variant">{counterpartTitle} chưa đánh giá bạn.</p>
            )}
          </ReviewBox>
        </div>
      )}

      {dialog === "create" ? (
        <CreateReviewDialog
          roadmapId={roadmapId}
          counterpartLabel={counterpartLabel}
          onClose={() => setDialog(null)}
          onCreated={() => {
            setDialog(null);
            onSuccess("Đã gửi đánh giá.");
          }}
        />
      ) : null}
      {dialog === "reply" && data?.receivedReview ? (
        <ReplyReviewDialog
          review={data.receivedReview}
          onClose={() => setDialog(null)}
          onReplied={() => {
            setDialog(null);
            onSuccess("Đã gửi phản hồi.");
          }}
        />
      ) : null}
    </section>
  );
}
