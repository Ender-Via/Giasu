"use client";

import { useEffect } from "react";
import { useForm, useWatch } from "react-hook-form";
import { Select, Textarea } from "@/components";
import { formatVietnamDateTime, formatVietnamTime } from "@/lib/datetime";
import { UNDERSTANDING_LEVEL_LABELS, type ClassSessionItem } from "@/types/class-session";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import {
  EMPTY_TIME_RANGE,
  HOMEWORK_VALIDATE,
  MAX_HOMEWORK_LENGTH,
  MAX_TAUGHT_CONTENT_LENGTH,
  MAX_TUTOR_NOTE_LENGTH,
  START_TIME_VALIDATE,
  TAUGHT_CONTENT_VALIDATE,
  TUTOR_NOTE_VALIDATE,
  UNDERSTANDING_LEVEL_VALIDATE,
  defaultSessionDate,
  endTimeValidate,
  sessionDateValidate,
  toRecordRequest,
  toTimeRangeRequest,
  type RecordFormValues,
} from "../_lib/class-session-rules";
import { useRecordSession } from "../_lib/class-sessions-api";
import { SessionFormModal, TimeRangeInputs } from "./SessionFormModal";

const UNDERSTANDING_OPTIONS = Object.entries(UNDERSTANDING_LEVEL_LABELS).map(([value, label]) => ({
  value,
  label: `${value} — ${label}`,
}));

function emptyRecordForm(date: string): RecordFormValues {
  return { ...EMPTY_TIME_RANGE, date, taughtContent: "", homework: "", understandingLevel: "", tutorNote: "" };
}

interface RecordSessionModalProps {
  isOpen: boolean;
  roadmap: RoadmapDetail;
  // null: ghi nhận trực tiếp buổi đã dạy mà chưa lên lịch, cần nhập thêm ngày giờ
  session: ClassSessionItem | null;
  onClose: () => void;
  onRecorded: () => void;
}

// SCR-TUT-08 hành vi 4 — Hộp thoại ghi nhận buổi học (FR-18; BR-14)
export function RecordSessionModal({ isOpen, roadmap, session, onClose, onRecorded }: RecordSessionModalProps) {
  const recordMutation = useRecordSession(roadmap.id);
  const {
    register,
    handleSubmit,
    reset,
    control,
    formState: { errors, isDirty },
  } = useForm<RecordFormValues>({ mode: "onTouched", defaultValues: emptyRecordForm("") });
  const [taughtContent, homework, tutorNote] = useWatch({
    control,
    name: ["taughtContent", "homework", "tutorNote"],
  });
  const { reset: resetMutation } = recordMutation;
  const isDirect = session === null;
  const isPending = recordMutation.isPending;

  useEffect(() => {
    if (!isOpen) return;
    reset(emptyRecordForm(isDirect ? defaultSessionDate(roadmap, false) : ""));
    resetMutation();
  }, [isOpen, isDirect, roadmap, reset, resetMutation]);

  function onSubmit(values: RecordFormValues) {
    const body = toRecordRequest(values);
    const input =
      session === null
        ? { sessionId: null, body: { ...toTimeRangeRequest(values), ...body } }
        : { sessionId: session.id, body };
    recordMutation.mutate(input, {
      onSuccess: () => {
        reset(values);
        onRecorded();
      },
    });
  }

  return (
    <SessionFormModal
      isOpen={isOpen}
      title={isDirect ? "Ghi nhận buổi học chưa lên lịch" : "Ghi nhận buổi học"}
      submitText="Ghi nhận"
      isDirty={isDirty}
      isPending={isPending}
      error={recordMutation.isError ? recordMutation.error : null}
      onSubmit={handleSubmit(onSubmit)}
      onClose={onClose}
    >
      {session ? (
        <p className="rounded-2xl bg-surface-container-low px-4 py-3 text-sm text-on-surface">
          Buổi học {formatVietnamDateTime(session.scheduledStartAtUtc)} –{" "}
          {formatVietnamTime(session.scheduledEndAtUtc)}
        </p>
      ) : (
        <TimeRangeInputs
          dateLabel="Ngày đã dạy"
          minDate={roadmap.startDate}
          disabled={isPending}
          errors={{
            date: errors.date?.message,
            startTime: errors.startTime?.message,
            endTime: errors.endTime?.message,
          }}
          date={register("date", { validate: sessionDateValidate(roadmap, false), deps: ["endTime"] })}
          startTime={register("startTime", { validate: START_TIME_VALIDATE, deps: ["endTime"] })}
          endTime={register("endTime", { validate: endTimeValidate<RecordFormValues>("past") })}
        />
      )}

      <Textarea
        label="Nội dung đã dạy"
        required
        rows={4}
        maxLength={MAX_TAUGHT_CONTENT_LENGTH}
        showCount
        currentValue={taughtContent}
        disabled={isPending}
        error={errors.taughtContent?.message}
        {...register("taughtContent", { validate: TAUGHT_CONTENT_VALIDATE })}
      />
      <Textarea
        label="Bài tập về nhà"
        rows={2}
        maxLength={MAX_HOMEWORK_LENGTH}
        showCount
        currentValue={homework}
        disabled={isPending}
        error={errors.homework?.message}
        {...register("homework", { validate: HOMEWORK_VALIDATE })}
      />
      <Select
        label="Mức tiếp thu"
        required
        placeholder="Chọn mức tiếp thu"
        options={UNDERSTANDING_OPTIONS}
        disabled={isPending}
        error={errors.understandingLevel?.message}
        {...register("understandingLevel", { validate: UNDERSTANDING_LEVEL_VALIDATE })}
      />
      <Textarea
        label="Nhận xét"
        rows={3}
        maxLength={MAX_TUTOR_NOTE_LENGTH}
        showCount
        currentValue={tutorNote}
        disabled={isPending}
        error={errors.tutorNote?.message}
        {...register("tutorNote", { validate: TUTOR_NOTE_VALIDATE })}
      />
    </SessionFormModal>
  );
}
