"use client";

import { useEffect, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { ApiErrorAlert, ConfirmDialog, Icons, Textarea } from "@/components";
import { formatVietnamDateTime, formatVietnamTime } from "@/lib/datetime";
import type { ClassSessionItem, RescheduleOutcome } from "@/types/class-session";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import {
  EMPTY_TIME_RANGE,
  MAX_REASON_LENGTH,
  REASON_VALIDATE,
  START_TIME_VALIDATE,
  canProposeReschedule,
  endTimeValidate,
  sessionDateValidate,
  toRescheduleRequest,
  type RescheduleFormValues,
} from "../_lib/class-session-rules";
import { useFetchLatestScheduledSession, useProposeReschedule } from "../_lib/class-sessions-api";
import { SessionFormModal, TimeRangeInputs } from "./SessionFormModal";

const STALE_SESSION_MESSAGE =
  "Buổi học đã thay đổi nên không còn đề nghị đổi lịch được. Danh sách đã được làm mới.";

const SECOND_REQUEST_WARNING =
  "Bạn đã dùng 1 lượt đổi lịch cho buổi này. Đề nghị lần thứ hai sẽ chuyển buổi học sang Đã hủy để hai bên tự sắp xếp lại.";

interface RescheduleModalProps {
  roadmap: RoadmapDetail;
  // null: hộp thoại đóng
  session: ClassSessionItem | null;
  onClose: () => void;
  onDone: (outcome: RescheduleOutcome | null) => void;
}

// SCR-TUT-08 hành vi 4 — Đề nghị đổi lịch (FR-20; BR-15, D22). Lượt thứ hai của gia sư cho cùng
// buổi phải xác nhận thêm vì backend sẽ hủy buổi thay vì tạo đề nghị
export function RescheduleModal({ roadmap, session, onClose, onDone }: RescheduleModalProps) {
  const proposeMutation = useProposeReschedule();
  const fetchLatestSession = useFetchLatestScheduledSession(roadmap.id);
  const {
    register,
    handleSubmit,
    reset,
    control,
    formState: { errors, isDirty, isSubmitting },
  } = useForm<RescheduleFormValues>({
    mode: "onTouched",
    defaultValues: { ...EMPTY_TIME_RANGE, reason: "" },
  });
  const reason = useWatch({ control, name: "reason" });
  const { reset: resetMutation } = proposeMutation;
  const [pendingValues, setPendingValues] = useState<RescheduleFormValues | null>(null);
  // Lượt đổi lịch đọc lại từ server lúc gửi; null: chưa đọc, dùng số trong danh sách
  const [latestCount, setLatestCount] = useState<number | null>(null);
  const [checkError, setCheckError] = useState<unknown>(null);
  const isOpen = session !== null;
  const isSecondRequest = (latestCount ?? session?.myRescheduleCount ?? 0) >= 1;
  const isPending = proposeMutation.isPending || isSubmitting;

  useEffect(() => {
    if (!isOpen) return;
    reset({ ...EMPTY_TIME_RANGE, reason: "" });
    resetMutation();
  }, [isOpen, reset, resetMutation]);

  function clearCheck() {
    setLatestCount(null);
    setCheckError(null);
  }

  function handleClose() {
    clearCheck();
    onClose();
  }

  function send(values: RescheduleFormValues) {
    if (!session) return;
    proposeMutation.mutate(
      { sessionId: session.id, body: toRescheduleRequest(values) },
      {
        onSuccess: (outcome) => {
          reset(values);
          setPendingValues(null);
          clearCheck();
          onDone(outcome);
        },
      }
    );
  }

  function askSecondRequest(values: RescheduleFormValues) {
    resetMutation();
    setPendingValues(values);
  }

  async function onSubmit(values: RescheduleFormValues) {
    if (!session) return;
    if (isSecondRequest) {
      askSecondRequest(values);
      return;
    }
    // Danh sách có thể đã cũ: tab khác vừa dùng lượt đổi lịch thì lần gửi này sẽ hủy buổi (D22),
    // nên đọc lại buổi học và hỏi xác nhận trước khi gửi
    resetMutation();
    setCheckError(null);
    try {
      const latest = await fetchLatestSession(session);
      if (!latest || !canProposeReschedule(latest, roadmap)) {
        setCheckError(STALE_SESSION_MESSAGE);
        return;
      }
      setLatestCount(latest.myRescheduleCount);
      if (latest.myRescheduleCount >= 1) {
        askSecondRequest(values);
        return;
      }
    } catch (error) {
      setCheckError(error);
      return;
    }
    send(values);
  }

  return (
    <>
      <SessionFormModal
        isOpen={isOpen && pendingValues === null}
        title="Đề nghị đổi lịch"
        submitText="Gửi đề nghị"
        isDirty={isDirty}
        isPending={isPending}
        error={
          checkError ??
          (proposeMutation.isError && pendingValues === null ? proposeMutation.error : null)
        }
        onSubmit={handleSubmit(onSubmit)}
        onClose={handleClose}
      >
        {session ? (
          <p className="rounded-2xl bg-surface-container-low px-4 py-3 text-sm text-on-surface">
            Giờ hiện tại: {formatVietnamDateTime(session.scheduledStartAtUtc)} –{" "}
            {formatVietnamTime(session.scheduledEndAtUtc)}
          </p>
        ) : null}
        {isSecondRequest ? (
          <div
            role="note"
            className="rounded-2xl border border-amber-200 bg-amber-100/60 p-4 flex items-start gap-3 text-sm text-amber-900"
          >
            <span className="text-amber-700 shrink-0 mt-0.5" aria-hidden="true">
              <Icons.Alert />
            </span>
            <p>{SECOND_REQUEST_WARNING}</p>
          </div>
        ) : null}
        <TimeRangeInputs
          dateLabel="Ngày học mới"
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
          endTime={register("endTime", { validate: endTimeValidate<RescheduleFormValues>("future") })}
        />
        <Textarea
          label="Lý do"
          required
          rows={3}
          maxLength={MAX_REASON_LENGTH}
          showCount
          currentValue={reason}
          disabled={isPending}
          error={errors.reason?.message}
          {...register("reason", { validate: REASON_VALIDATE })}
        />
      </SessionFormModal>

      <ConfirmDialog
        isOpen={isOpen && pendingValues !== null}
        onClose={() => {
          if (!isPending) setPendingValues(null);
        }}
        onConfirm={() => {
          if (pendingValues) send(pendingValues);
        }}
        isLoading={isPending}
        variant="danger"
        title="Gửi đề nghị đổi lịch lần thứ hai?"
        confirmText="Gửi và hủy buổi"
        cancelText="Quay lại"
        message={
          <div className="space-y-3 text-left">
            <p>{SECOND_REQUEST_WARNING}</p>
            {proposeMutation.isError ? <ApiErrorAlert error={proposeMutation.error} /> : null}
          </div>
        }
      />
    </>
  );
}
