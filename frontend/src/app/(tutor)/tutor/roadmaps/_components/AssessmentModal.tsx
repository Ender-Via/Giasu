"use client";

import { useEffect } from "react";
import { useForm, useWatch } from "react-hook-form";
import { Input, Textarea } from "@/components";
import { getTodayVietnamDateString } from "@/lib/datetime";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import type { AssessmentItem } from "@/types/progress";
import { useSaveAssessment } from "../_lib/progress-api";
import {
  MAX_NOTE_LENGTH,
  MAX_TITLE_LENGTH,
  NOTE_VALIDATE,
  SCORE_VALIDATE,
  TARGET_SCORE_VALIDATE,
  TITLE_VALIDATE,
  testDateValidate,
  toAssessmentForm,
  toAssessmentRequest,
  type AssessmentFormValues,
} from "../_lib/progress-rules";
import { SessionFormModal } from "./SessionFormModal";

interface AssessmentModalProps {
  isOpen: boolean;
  roadmap: RoadmapDetail;
  // null: nhập bài kiểm tra mới
  assessment: AssessmentItem | null;
  onClose: () => void;
  onSaved: (created: boolean) => void;
}

// SCR-TUT-08 hành vi 5 — Hộp thoại nhập / sửa điểm kiểm tra (FR-21; BR-16)
export function AssessmentModal({ isOpen, roadmap, assessment, onClose, onSaved }: AssessmentModalProps) {
  const saveMutation = useSaveAssessment(roadmap.id);
  const {
    register,
    handleSubmit,
    reset,
    control,
    formState: { errors, isDirty },
  } = useForm<AssessmentFormValues>({ mode: "onTouched", defaultValues: toAssessmentForm(null) });
  const [title, note] = useWatch({ control, name: ["title", "note"] });
  const { reset: resetMutation } = saveMutation;
  const isPending = saveMutation.isPending;

  useEffect(() => {
    if (!isOpen) return;
    reset(toAssessmentForm(assessment));
    resetMutation();
  }, [isOpen, assessment, reset, resetMutation]);

  function onSubmit(values: AssessmentFormValues) {
    saveMutation.mutate(
      { assessmentId: assessment?.id ?? null, body: toAssessmentRequest(values) },
      {
        onSuccess: () => {
          reset(values);
          onSaved(assessment === null);
        },
      }
    );
  }

  return (
    <SessionFormModal
      isOpen={isOpen}
      title={assessment ? "Sửa điểm kiểm tra" : "Nhập điểm kiểm tra"}
      submitText={assessment ? "Lưu thay đổi" : "Lưu điểm"}
      isDirty={isDirty}
      isPending={isPending}
      error={saveMutation.isError ? saveMutation.error : null}
      onSubmit={handleSubmit(onSubmit)}
      onClose={onClose}
    >
      <Input
        label="Tên bài kiểm tra"
        required
        maxLength={MAX_TITLE_LENGTH}
        placeholder="Ví dụ: Kiểm tra 45 phút Đại số"
        disabled={isPending}
        error={errors.title?.message}
        helperText={`${title?.trim().length ?? 0}/${MAX_TITLE_LENGTH}`}
        {...register("title", { validate: TITLE_VALIDATE })}
      />
      <Input
        type="date"
        label="Ngày kiểm tra"
        required
        min={roadmap.startDate}
        max={getTodayVietnamDateString()}
        disabled={isPending}
        error={errors.testDate?.message}
        {...register("testDate", { validate: testDateValidate(roadmap) })}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          label="Điểm"
          required
          inputMode="decimal"
          placeholder="0 – 10"
          disabled={isPending}
          error={errors.score?.message}
          {...register("score", { validate: SCORE_VALIDATE })}
        />
        <Input
          label="Điểm mục tiêu"
          inputMode="decimal"
          placeholder="Không bắt buộc"
          disabled={isPending}
          error={errors.targetScore?.message}
          {...register("targetScore", { validate: TARGET_SCORE_VALIDATE })}
        />
      </div>
      <Textarea
        label="Nhận xét"
        rows={3}
        maxLength={MAX_NOTE_LENGTH}
        showCount
        currentValue={note}
        disabled={isPending}
        error={errors.note?.message}
        {...register("note", { validate: NOTE_VALIDATE })}
      />
    </SessionFormModal>
  );
}
