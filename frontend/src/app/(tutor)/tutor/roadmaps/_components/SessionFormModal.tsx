"use client";

import { useEffect, useState, type ReactNode } from "react";
import type { UseFormRegisterReturn } from "react-hook-form";
import { ApiErrorAlert, Button, ConfirmDialog, Input, Modal } from "@/components";

interface SessionFormModalProps {
  isOpen: boolean;
  title: string;
  submitText: string;
  isDirty: boolean;
  isPending: boolean;
  submitDisabled?: boolean;
  error: unknown;
  onSubmit: () => void;
  onClose: () => void;
  children: ReactNode;
}

// Khung chung cho các hộp thoại buổi học ở SCR-TUT-08 [5]: lỗi API phía trên các ô, nút Hủy / gửi,
// hỏi lại khi đóng mà còn thay đổi chưa lưu (ui-screens.md §4.3)
export function SessionFormModal({
  isOpen,
  title,
  submitText,
  isDirty,
  isPending,
  submitDisabled,
  error,
  onSubmit,
  onClose,
  children,
}: SessionFormModalProps) {
  const [isLeaveConfirmOpen, setIsLeaveConfirmOpen] = useState(false);

  useEffect(() => {
    if (!isOpen || !isDirty) return;
    const handleBeforeUnload = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [isOpen, isDirty]);

  function requestClose() {
    if (isPending) return;
    if (isDirty) {
      setIsLeaveConfirmOpen(true);
      return;
    }
    onClose();
  }

  return (
    <>
      <Modal isOpen={isOpen} onClose={requestClose} title={title} size="lg"
        className="max-h-[90dvh] overflow-y-auto">
        <form onSubmit={onSubmit} noValidate className="space-y-4">
          {error ? <ApiErrorAlert error={error} /> : null}
          {children}
          <div className="flex flex-col-reverse gap-2 border-t border-slate-200 pt-4 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="outline"
              onClick={requestClose}
              disabled={isPending}
              className="min-h-11 sm:min-h-0"
            >
              Hủy
            </Button>
            <Button type="submit" variant="primary" disabled={submitDisabled} isLoading={isPending} className="min-h-11 sm:min-h-0">
              {submitText}
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        isOpen={isLeaveConfirmOpen}
        onClose={() => setIsLeaveConfirmOpen(false)}
        onConfirm={() => {
          setIsLeaveConfirmOpen(false);
          onClose();
        }}
        variant="warning"
        title="Bỏ thay đổi?"
        confirmText="Rời trang"
        cancelText="Ở lại"
        message="Bạn có thay đổi chưa lưu. Rời trang?"
      />
    </>
  );
}

interface TimeRangeInputsProps {
  dateLabel: string;
  date: UseFormRegisterReturn;
  startTime: UseFormRegisterReturn;
  endTime: UseFormRegisterReturn;
  errors: { date?: string; startTime?: string; endTime?: string };
  minDate: string;
  maxDate?: string;
  disabled: boolean;
}

// Ngày + giờ bắt đầu + giờ kết thúc theo giờ Việt Nam; trên điện thoại xếp dọc
export function TimeRangeInputs({
  dateLabel,
  date,
  startTime,
  endTime,
  errors,
  minDate,
  maxDate,
  disabled,
}: TimeRangeInputsProps) {
  return (
    <div className="grid gap-3 sm:grid-cols-3">
      <Input
        type="date"
        label={dateLabel}
        required
        min={minDate}
        max={maxDate}
        disabled={disabled}
        error={errors.date}
        {...date}
      />
      <Input
        type="time"
        label="Giờ bắt đầu"
        required
        disabled={disabled}
        error={errors.startTime}
        {...startTime}
      />
      <Input
        type="time"
        label="Giờ kết thúc"
        required
        disabled={disabled}
        error={errors.endTime}
        {...endTime}
      />
    </div>
  );
}
