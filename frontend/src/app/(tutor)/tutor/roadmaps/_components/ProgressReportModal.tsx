"use client";

import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { ApiErrorAlert, Button, ConfirmDialog, Input, Textarea } from "@/components";
import { getTodayVietnamDateString } from "@/lib/datetime";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import { useCreateProgressReport } from "../_lib/progress-api";
import { useSuggestComment } from "../_lib/learning-ai-api";
import {
  MAX_TUTOR_COMMENT_LENGTH,
  PERIOD_END_VALIDATE,
  TUTOR_COMMENT_VALIDATE,
  emptyReportForm,
  periodStartValidate,
  toReportRequest,
  type ReportFormValues,
} from "../_lib/progress-rules";
import { SessionFormModal } from "./SessionFormModal";

interface ProgressReportModalProps {
  isOpen: boolean;
  roadmap: RoadmapDetail;
  onClose: () => void;
  onCreated: () => void;
}

// SCR-TUT-08 hành vi 5 — Hộp thoại tạo báo cáo tiến độ theo khoảng ngày (FR-22). Số buổi, % kế
// hoạch và điểm trung bình do server tự tính; không có nút xuất PDF (D17).
export function ProgressReportModal({ isOpen, roadmap, onClose, onCreated }: ProgressReportModalProps) {
  const createMutation = useCreateProgressReport(roadmap.id);
  const ai = useSuggestComment(roadmap.id);
  const [replacement, setReplacement] = useState<string | null>(null);
  const [generated, setGenerated] = useState<ReportFormValues | null>(null);
  const {
    register,
    handleSubmit,
    getValues,
    setValue,
    trigger,
    reset,
    control,
    formState: { errors, isDirty },
  } = useForm<ReportFormValues>({ mode: "onTouched", defaultValues: emptyReportForm(roadmap) });
  const tutorComment = useWatch({ control, name: "tutorComment" });
  const [periodStart, periodEnd] = useWatch({ control, name: ["periodStart", "periodEnd"] });
  const outdated = generated && tutorComment.trim() === generated.tutorComment &&
    (periodStart !== generated.periodStart || periodEnd !== generated.periodEnd);
  const isPending = createMutation.isPending || ai.isPending;
  const today = getTodayVietnamDateString();

  function fillComment(text: string) {
    setGenerated({ periodStart, periodEnd, tutorComment: text });
    setValue("tutorComment", text, { shouldDirty: true, shouldValidate: true });
    setReplacement(null);
  }

  async function suggestComment() {
    ai.reset();
    if (!(await trigger(["periodStart", "periodEnd"]))) return;
    const { periodStart, periodEnd } = getValues();
    ai.mutate({ periodStart, periodEnd }, {
      onSuccess: (text) => {
        const current = getValues();
        if (!text || current.periodStart !== periodStart || current.periodEnd !== periodEnd) return;
        if (current.tutorComment.trim()) setReplacement(text);
        else fillComment(text);
      },
    });
  }

  function onSubmit(values: ReportFormValues) {
    if (isPending || replacement || outdated) return;
    createMutation.mutate(toReportRequest(values), {
      onSuccess: () => {
        reset(values);
        onCreated();
      },
    });
  }

  return (
    <SessionFormModal
      isOpen={isOpen}
      title="Tạo báo cáo tiến độ"
      submitText="Tạo báo cáo"
      isDirty={isDirty}
      isPending={isPending}
      submitDisabled={!!outdated || !!replacement}
      error={createMutation.isError ? createMutation.error : null}
      onSubmit={handleSubmit(onSubmit)}
      onClose={onClose}
    >
      <p className="rounded-2xl bg-surface-container-low px-4 py-3 text-sm text-on-surface">
        Hệ thống tự tính số buổi đã hoàn thành, tỷ lệ kế hoạch và điểm trung bình trong khoảng ngày bạn
        chọn. Báo cáo sẽ được gửi cho phụ huynh.
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          type="date"
          label="Từ ngày"
          required
          min={roadmap.startDate}
          max={today}
          disabled={isPending}
          error={errors.periodStart?.message}
          {...register("periodStart", { validate: periodStartValidate(roadmap), deps: ["periodEnd"] })}
        />
        <Input
          type="date"
          label="Đến ngày"
          required
          min={roadmap.startDate}
          max={today}
          disabled={isPending}
          error={errors.periodEnd?.message}
          {...register("periodEnd", { validate: PERIOD_END_VALIDATE })}
        />
      </div>
      <div className="space-y-2">
        <Button variant="outline" isLoading={ai.isPending} disabled={isPending}
          onClick={() => void suggestComment()}>
          AI viết nhận xét
        </Button>
        <p className="text-xs text-on-surface-variant">
          AI dùng các buổi đã hoàn thành và bài kiểm tra trong kỳ. Hãy duyệt lại nhận xét trước khi tạo báo cáo.
        </p>
        {ai.isError && <ApiErrorAlert error={ai.error} />}
        {outdated && (
          <p role="alert" className="text-sm text-error">
            Bạn vừa đổi kỳ báo cáo. Hãy chỉnh lại nhận xét hoặc dùng AI viết lại theo kỳ mới.
          </p>
        )}
      </div>
      <Textarea
        label="Nhận xét của gia sư"
        rows={4}
        maxLength={MAX_TUTOR_COMMENT_LENGTH}
        showCount
        currentValue={tutorComment}
        disabled={isPending}
        error={errors.tutorComment?.message}
        {...register("tutorComment", { validate: TUTOR_COMMENT_VALIDATE })}
      />
      <ConfirmDialog
        title="Thay nhận xét đang soạn?"
        isOpen={!!replacement}
        message={<p className="max-h-60 overflow-y-auto whitespace-pre-wrap break-words">{replacement}</p>}
        confirmText="Dùng nhận xét AI"
        cancelText="Giữ bản cũ"
        onClose={() => setReplacement(null)}
        onConfirm={() => { if (replacement) fillComment(replacement); }}
      />
    </SessionFormModal>
  );
}
