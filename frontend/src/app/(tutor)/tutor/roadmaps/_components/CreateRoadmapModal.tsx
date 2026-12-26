"use client";

import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { ApiErrorAlert, Button, ConfirmDialog, Modal, Select } from "@/components";
import type { ApplicationListItem } from "@/types/tutor-application";
import {
  APPLICATION_VALIDATE,
  emptyRoadmapForm,
  hiredApplicationLabel,
  toRoadmapWriteRequest,
  type RoadmapFormValues,
} from "../_lib/learning-roadmap-rules";
import { useCreateRoadmap } from "../_lib/learning-roadmaps-api";
import { RoadmapFields } from "./RoadmapFields";

const UNSAVED_MESSAGE = "Bạn có thay đổi chưa lưu. Rời trang?";

interface CreateRoadmapModalProps {
  isOpen: boolean;
  // Phiếu Hired chưa có lộ trình (BR-11)
  applications: ApplicationListItem[];
  initialApplicationId: string;
  onClose: () => void;
  onCreated: (roadmapId: string) => void;
}

// SCR-TUT-07 [6] — Hộp thoại "Tạo lộ trình học" (FR-15, FR-16, FR-17)
export function CreateRoadmapModal({
  isOpen,
  applications,
  initialApplicationId,
  onClose,
  onCreated,
}: CreateRoadmapModalProps) {
  const createMutation = useCreateRoadmap();
  const form = useForm<RoadmapFormValues>({
    defaultValues: emptyRoadmapForm(initialApplicationId),
    mode: "onTouched",
  });
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isDirty },
  } = form;
  const [isLeaveConfirmOpen, setIsLeaveConfirmOpen] = useState(false);
  const { reset: resetMutation } = createMutation;

  // Mỗi lần mở là một form mới, chọn sẵn phiếu được truyền vào (?applicationId= hoặc "Lập ngay")
  useEffect(() => {
    if (!isOpen) return;
    reset(emptyRoadmapForm(initialApplicationId));
    resetMutation();
  }, [isOpen, initialApplicationId, reset, resetMutation]);

  // Hỏi trước khi đóng tab hay tải lại khi form có thay đổi (ui-screens.md §4.3)
  useEffect(() => {
    if (!isOpen || !isDirty) return;
    const handleBeforeUnload = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [isOpen, isDirty]);

  function requestClose() {
    if (createMutation.isPending) return;
    if (isDirty) {
      setIsLeaveConfirmOpen(true);
      return;
    }
    onClose();
  }

  function onSubmit(values: RoadmapFormValues) {
    createMutation.mutate(
      { applicationId: values.applicationId, ...toRoadmapWriteRequest(values) },
      {
        onSuccess: (result) => {
          reset(values);
          if (result?.id) onCreated(result.id);
        },
      }
    );
  }

  const applicationOptions = applications.map((application) => ({
    value: application.id,
    label: hiredApplicationLabel(application),
  }));

  return (
    <>
      <Modal isOpen={isOpen} onClose={requestClose} title="Tạo lộ trình học" size="xl"
        className="max-h-[90dvh] overflow-y-auto">
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
          {createMutation.isError ? <ApiErrorAlert error={createMutation.error} /> : null}

          <Select
            label="Phiếu nhận dạy"
            required
            placeholder="Chọn phiếu đã nhận dạy"
            options={applicationOptions}
            disabled={createMutation.isPending}
            error={errors.applicationId?.message}
            {...register("applicationId", { validate: APPLICATION_VALIDATE })}
          />

          <RoadmapFields form={form} disabled={createMutation.isPending} />

          <div className="flex flex-col-reverse gap-2 border-t border-slate-200 pt-4 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="outline"
              onClick={requestClose}
              disabled={createMutation.isPending}
              className="min-h-11 sm:min-h-0"
            >
              Hủy
            </Button>
            <Button
              type="submit"
              variant="primary"
              isLoading={createMutation.isPending}
              className="min-h-11 sm:min-h-0"
            >
              Lưu lộ trình nháp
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
        message={UNSAVED_MESSAGE}
      />
    </>
  );
}
