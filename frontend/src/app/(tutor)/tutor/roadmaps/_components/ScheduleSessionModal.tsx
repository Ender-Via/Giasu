"use client";

import { useEffect } from "react";
import { useForm } from "react-hook-form";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import {
  EMPTY_TIME_RANGE,
  START_TIME_VALIDATE,
  defaultSessionDate,
  endTimeValidate,
  sessionDateValidate,
  toTimeRangeRequest,
  type TimeRangeFields,
} from "../_lib/class-session-rules";
import { useScheduleSession } from "../_lib/class-sessions-api";
import { SessionFormModal, TimeRangeInputs } from "./SessionFormModal";

interface ScheduleSessionModalProps {
  isOpen: boolean;
  roadmap: RoadmapDetail;
  onClose: () => void;
  onScheduled: () => void;
}

// SCR-TUT-08 hành vi 4 — Lên lịch một buổi sắp tới: buổi bù, lịch bổ sung (FR-18)
export function ScheduleSessionModal({ isOpen, roadmap, onClose, onScheduled }: ScheduleSessionModalProps) {
  const scheduleMutation = useScheduleSession(roadmap.id);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isDirty },
  } = useForm<TimeRangeFields>({ mode: "onTouched", defaultValues: EMPTY_TIME_RANGE });
  const { reset: resetMutation } = scheduleMutation;
  const isPending = scheduleMutation.isPending;

  useEffect(() => {
    if (!isOpen) return;
    reset({ ...EMPTY_TIME_RANGE, date: defaultSessionDate(roadmap) });
    resetMutation();
  }, [isOpen, roadmap, reset, resetMutation]);

  function onSubmit(values: TimeRangeFields) {
    scheduleMutation.mutate(toTimeRangeRequest(values), {
      onSuccess: () => {
        reset(values);
        onScheduled();
      },
    });
  }

  return (
    <SessionFormModal
      isOpen={isOpen}
      title="Lên lịch buổi học"
      submitText="Lên lịch"
      isDirty={isDirty}
      isPending={isPending}
      error={scheduleMutation.isError ? scheduleMutation.error : null}
      onSubmit={handleSubmit(onSubmit)}
      onClose={onClose}
    >
      <TimeRangeInputs
        dateLabel="Ngày học"
        minDate={roadmap.startDate}
        maxDate={roadmap.endDate ?? undefined}
        disabled={isPending}
        errors={{
          date: errors.date?.message,
          startTime: errors.startTime?.message,
          endTime: errors.endTime?.message,
        }}
        date={register("date", { validate: sessionDateValidate(roadmap), deps: ["endTime"] })}
        startTime={register("startTime", { validate: START_TIME_VALIDATE, deps: ["endTime"] })}
        endTime={register("endTime", { validate: endTimeValidate<TimeRangeFields>("future") })}
      />
    </SessionFormModal>
  );
}
