"use client";

import { useEffect } from "react";
import { useForm, useWatch } from "react-hook-form";
import { Input, Textarea } from "@/components";
import { getTodayVietnamDateString } from "@/lib/datetime";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import { useCreateProgressReport } from "../_lib/progress-api";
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
  const {
    register,
    handleSubmit,
    reset,
    control,
    formState: { errors, isDirty },
  } = useForm<ReportFormValues>({ mode: "onTouched", defaultValues: emptyReportForm(roadmap) });
  const tutorComment = useWatch({ control, name: "tutorComment" });
  const { reset: resetMutation } = createMutation;
  const isPending = createMutation.isPending;
  const today = getTodayVietnamDateString();

  useEffect(() => {
    if (!isOpen) return;
    reset(emptyReportForm(roadmap));
    resetMutation();
  }, [isOpen, roadmap, reset, resetMutation]);

  function onSubmit(values: ReportFormValues) {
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
    </SessionFormModal>
  );
}
