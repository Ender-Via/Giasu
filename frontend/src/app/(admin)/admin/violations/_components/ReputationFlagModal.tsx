"use client";

import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import {
  ApiErrorAlert, Button, ConfirmDialog, EmptyState, ErrorAlert, LoadingSpinner, Modal, Pagination, Textarea,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateFromUtc, formatVietnamDateTime } from "@/lib/datetime";
import { formatScore } from "@/lib/format";
import { REPUTATION_FLAG_KIND_LABELS, type FlagReview, type ReputationFlagItem } from "@/types/reputation-flag";
import { FLAG_REVIEW_PAGE_SIZE, useFlagReviews, useHandleReputationFlag } from "../_lib/reputation-flags-api";

const NOTE_LIMIT = 500;

interface ReputationFlagModalProps {
  item: ReputationFlagItem;
  onClose: () => void;
  onResult: (message: string, role: "status" | "alert") => void;
  onOpenReport: (id: string) => void;
}

export function ReputationFlagModal({ item, onClose, onResult, onOpenReport }: ReputationFlagModalProps) {
  const [reviewPage, setReviewPage] = useState(1);
  const [confirmationNote, setConfirmationNote] = useState<string | null>(null);
  const [apiError, setApiError] = useState<unknown>(null);
  const action = useHandleReputationFlag(item.id);
  const { register, handleSubmit, control, formState: { errors } } =
    useForm<{ note: string }>({ defaultValues: { note: "" } });
  const note = useWatch({ control, name: "note" });
  const blocked = confirmationNote !== null || action.isPending;
  const reportId = item.kind === "FraudReport" ? item.reportId : null;

  async function handleFlag() {
    if (confirmationNote === null) return;
    try {
      await action.mutateAsync(confirmationNote);
      onResult("Đã đánh dấu xử lý cờ cảnh báo.", "status");
    } catch (error) {
      setConfirmationNote(null);
      const api = toApiError(error);
      if (api.status === 409) {
        onResult(api.message, "alert");
      } else {
        setApiError(error);
      }
    }
  }

  return (
    <>
      <Modal
        isOpen={!blocked}
        onClose={onClose}
        title="Cờ cảnh báo uy tín"
        size="lg"
        className="max-h-[calc(100dvh-2rem)] overflow-y-auto"
      >
        <div className="space-y-5">
          <div className="space-y-2 text-sm">
            <p>
              <strong>{REPUTATION_FLAG_KIND_LABELS[item.kind]}</strong>
              {" · Tạo lúc "}{formatVietnamDateTime(item.createdAtUtc)}
            </p>
            <p>
              Gia sư: <strong>{item.tutor.fullName}</strong>
              {" · Uy tín "}{item.tutor.reputationScore === null
                ? "Chưa có"
                : formatScore(item.tutor.reputationScore) + "/100"}
              {" · "}{item.tutor.reviewCount} đánh giá, {item.tutor.oneStarCount} đánh giá 1 sao
            </p>
            <p className="whitespace-pre-wrap break-words">Lý do: {item.reason}</p>
            {reportId && (
              <Button
                type="button"
                variant="outline"
                className="min-h-11"
                disabled={blocked}
                onClick={() => onOpenReport(reportId)}
              >
                Xem báo cáo vi phạm
              </Button>
            )}
          </div>
          <FlagReviews id={item.id} page={reviewPage} onPageChange={setReviewPage} />
          {item.handledAtUtc ? (
            <section aria-label="Ghi chú xử lý" className="space-y-2 border-t border-slate-200 pt-4 text-sm">
              <p>Đã xử lý bởi <strong>{item.handledByName ?? "—"}</strong> lúc {formatVietnamDateTime(item.handledAtUtc)}</p>
              <p className="whitespace-pre-wrap break-words">{item.handlingNote ?? "—"}</p>
            </section>
          ) : (
            <form
              className="space-y-3 border-t border-slate-200 pt-4"
              onSubmit={handleSubmit(({ note: value }) => {
                setApiError(null);
                setConfirmationNote(value.trim().normalize("NFC"));
              })}
            >
              {apiError ? <ApiErrorAlert error={apiError} /> : null}
              <fieldset className="space-y-3" disabled={blocked}>
                <Textarea
                  label="Ghi chú xử lý"
                  rows={4}
                  error={errors.note?.message}
                  helperText="Ghi lại đã xem xét gì và kết luận. Cờ không khóa tài khoản."
                  {...register("note", {
                    validate: (value) => {
                      const size = Array.from(value.trim().normalize("NFC")).length;
                      return (size > 0 && size <= NOTE_LIMIT) || "Ghi chú xử lý từ 1 đến 500 ký tự";
                    },
                  })}
                />
                <p className="text-right text-xs text-on-surface-variant">
                  {Array.from(note.trim().normalize("NFC")).length}/{NOTE_LIMIT}
                </p>
                <Button type="submit" className="min-h-11">Đánh dấu đã xử lý</Button>
              </fieldset>
            </form>
          )}
        </div>
      </Modal>
      {confirmationNote !== null && (
        <ConfirmDialog
          isOpen
          title="Đánh dấu đã xử lý"
          message={"Đánh dấu đã xử lý cờ cảnh báo của " + item.tutor.fullName + "? Không hoàn tác được."}
          confirmText="Xác nhận"
          variant="primary"
          isLoading={action.isPending}
          onClose={() => setConfirmationNote(null)}
          onConfirm={handleFlag}
        />
      )}
    </>
  );
}

function FlagReviews({
  id,
  page,
  onPageChange,
}: {
  id: string;
  page: number;
  onPageChange: (page: number) => void;
}) {
  const query = useFlagReviews(id, page);
  const data = query.data;
  const totalPages = Math.max(1, Math.ceil((data?.totalCount ?? 0) / FLAG_REVIEW_PAGE_SIZE));

  return (
    <section aria-labelledby="flag-reviews" className="space-y-3">
      <h3 id="flag-reviews" className="font-bold">Đánh giá gia sư đã nhận</h3>
      {query.isError && (
        <ErrorAlert
          title="Không tải được đánh giá"
          message={toApiError(query.error).message}
          onRetry={() => void query.refetch()}
        />
      )}
      {query.isPending && <LoadingSpinner label="Đang tải đánh giá..." />}
      {data && data.items.length === 0 && <EmptyState title="Gia sư chưa nhận đánh giá nào." />}
      {data && data.items.length > 0 && (
        <ul aria-busy={query.isFetching} className="space-y-3">
          {data.items.map((review) => <ReviewItem key={review.id} review={review} />)}
        </ul>
      )}
      {data && totalPages > 1 && (
        <Pagination
          currentPage={data.page}
          totalPages={totalPages}
          totalItems={data.totalCount}
          pageSize={FLAG_REVIEW_PAGE_SIZE}
          onPageChange={onPageChange}
        />
      )}
    </section>
  );
}

function ReviewItem({ review }: { review: FlagReview }) {
  return (
    <li className="space-y-1 rounded-xl border border-slate-200 p-3 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-amber-800" role="img" aria-label={review.stars + " trên 5 sao"}>
          {"★".repeat(review.stars)}{"☆".repeat(5 - review.stars)}
        </span>
        <strong className="break-words">{review.reviewerName}</strong>
        <time dateTime={review.createdAtUtc}>{formatVietnamDateFromUtc(review.createdAtUtc)}</time>
      </div>
      <p className="whitespace-pre-wrap break-words">{review.comment ?? "Không có nhận xét."}</p>
      {review.reply && (
        <p className="whitespace-pre-wrap break-words border-l-2 border-slate-200 pl-3">
          <strong>Phản hồi của gia sư:</strong> {review.reply}
          {review.repliedAtUtc && " · " + formatVietnamDateFromUtc(review.repliedAtUtc)}
        </p>
      )}
    </li>
  );
}
