"use client";

import { useForm } from "react-hook-form";
import { ApiErrorAlert, Button, Input, Modal, Textarea } from "@/components";
import { isFutureVietnamDateTime, toVietnamIsoString } from "@/lib/datetime";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import type { SessionAction } from "../_lib/class-sessions";

const MAX_REASON_LENGTH = 500;

type FormFields = { reason: string; start: string; end: string };

export const SECOND_RESCHEDULE_WARNING =
  "Bạn đã dùng 1 lượt đổi lịch cho buổi này. Đề nghị lần thứ hai sẽ chuyển buổi học sang Đã hủy để hai bên tự sắp xếp lại.";

export function SessionActionDialog({
  kind, sessionId, secondRequest, roadmap, error, pending, onClose, onSubmit,
}: {
  kind: "dispute" | "propose";
  sessionId: string;
  secondRequest: boolean;
  roadmap: Pick<RoadmapDetail, "startDate" | "endDate">;
  error: unknown;
  pending: boolean;
  onClose: () => void;
  onSubmit: (action: SessionAction) => Promise<void>;
}) {
  const { register, handleSubmit, formState: { errors } } = useForm<FormFields>({
    defaultValues: { reason: "", start: "", end: "" },
  });
  const propose = kind === "propose";

  async function submit({ reason, start, end }: FormFields) {
    if (!propose) {
      await onSubmit({ kind, id: sessionId, reason: reason.trim() });
      return;
    }
    await onSubmit({
      kind,
      id: sessionId,
      reason: reason.trim(),
      proposedStartAtUtc: new Date(toVietnamIsoString(start)).toISOString(),
      proposedEndAtUtc: new Date(toVietnamIsoString(end)).toISOString(),
    });
  }

  return (
    <Modal
      isOpen
      title={propose ? "Đề nghị đổi lịch" : "Khiếu nại buổi học"}
      description={propose ? "Nhập ngày và giờ theo giờ Việt Nam." : undefined}
      onClose={onClose}
      closeOnEscape={!pending}
      closeOnBackdropClick={!pending}
      showCloseButton={!pending}
      className="max-h-[calc(100dvh-2rem)] overflow-y-auto"
    >
      <form noValidate onSubmit={handleSubmit(submit)} className="space-y-4">
        <ApiErrorAlert error={error} />
        <fieldset disabled={pending} className="space-y-4">
          {secondRequest && (
            <p className="rounded-xl bg-amber-100 p-3 text-amber-800">
              {SECOND_RESCHEDULE_WARNING}
            </p>
          )}
          {propose && (
            <>
              <Input
                label="Giờ bắt đầu mới"
                type="datetime-local"
                required
                autoFocus
                {...register("start", {
                  validate: (value) => {
                    if (!isFutureVietnamDateTime(value)) return "Giờ bắt đầu phải ở tương lai.";
                    const day = value.slice(0, 10);
                    if (day < roadmap.startDate || (roadmap.endDate && day > roadmap.endDate)) {
                      return "Ngày đề xuất phải nằm trong thời gian của lộ trình.";
                    }
                    return true;
                  },
                })}
                error={errors.start?.message}
              />
              <Input
                label="Giờ kết thúc mới"
                type="datetime-local"
                required
                {...register("end", {
                  validate: (value, fields) =>
                    Date.parse(toVietnamIsoString(value)) > Date.parse(toVietnamIsoString(fields.start)) ||
                    "Giờ kết thúc phải sau giờ bắt đầu.",
                })}
                error={errors.end?.message}
              />
            </>
          )}
          <Textarea
            label={propose ? "Lý do đổi lịch" : "Lý do khiếu nại"}
            required
            autoFocus={!propose}
            maxLength={MAX_REASON_LENGTH}
            showCount
            {...register("reason", {
              validate: (value) => {
                const length = value.trim().length;
                return (length >= 1 && length <= MAX_REASON_LENGTH) ||
                  `${propose ? "Lý do đổi lịch" : "Lý do khiếu nại"} từ 1 đến ${MAX_REASON_LENGTH} ký tự`;
              },
            })}
            error={errors.reason?.message}
          />
        </fieldset>
        <div className="flex justify-end gap-2">
          <Button className="min-h-11" variant="outline" disabled={pending} onClick={onClose}>
            Hủy
          </Button>
          <Button className="min-h-11" type="submit" isLoading={pending}>
            {secondRequest ? "Tiếp tục" : "Gửi yêu cầu"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
