"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { ApiErrorAlert, Button, ConfirmDialog } from "@/components";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import {
  roadmapToFormValues,
  toRoadmapWriteRequest,
  type RoadmapFormValues,
} from "../_lib/learning-roadmap-rules";
import { useUpdateRoadmap } from "../_lib/learning-roadmaps-api";
import { RoadmapFields } from "./RoadmapFields";

const UNSAVED_MESSAGE = "Bạn có thay đổi chưa lưu. Rời trang?";

interface EditRoadmapFormProps {
  roadmap: RoadmapDetail;
  // Ẩn form khi đang ở tab khác; chỉ ẩn <form>, không ẩn ConfirmDialog rời trang
  hidden?: boolean;
  onDirtyChange: (isDirty: boolean) => void;
  onSaved: () => void;
}

// SCR-TUT-08 [4] khi Draft — sửa thông tin FR-16 và kế hoạch tuần FR-17
export function EditRoadmapForm({ roadmap, hidden = false, onDirtyChange, onSaved }: EditRoadmapFormProps) {
  const router = useRouter();
  const updateMutation = useUpdateRoadmap(roadmap.id);
  const form = useForm<RoadmapFormValues>({
    defaultValues: roadmapToFormValues(roadmap),
    mode: "onTouched",
  });
  const {
    handleSubmit,
    reset,
    formState: { isDirty },
  } = form;
  const [pendingHref, setPendingHref] = useState<string | null>(null);
  const [draftVersion, setDraftVersion] = useState(0);

  useEffect(() => {
    onDirtyChange(isDirty);
  }, [isDirty, onDirtyChange]);

  // Hỏi trước khi đóng tab, tải lại hoặc bấm liên kết rời trang khi có thay đổi (ui-screens.md §4.3)
  useEffect(() => {
    if (!isDirty) return;
    const handleBeforeUnload = (event: BeforeUnloadEvent) => event.preventDefault();
    const handleClickCapture = (event: MouseEvent) => {
      if (
        event.defaultPrevented ||
        event.button !== 0 ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey
      ) {
        return;
      }
      const target = event.target instanceof Element ? event.target : null;
      const anchor = target?.closest("a[href]");
      if (!(anchor instanceof HTMLAnchorElement)) return;
      if ((anchor.target && anchor.target !== "_self") || anchor.hasAttribute("download")) return;
      const url = new URL(anchor.href, window.location.href);
      if (url.origin !== window.location.origin) return;
      // Đổi tab trong cùng lộ trình không rời form
      if (url.pathname === window.location.pathname) return;
      event.preventDefault();
      event.stopPropagation();
      setPendingHref(url.pathname + url.search + url.hash);
    };
    window.addEventListener("beforeunload", handleBeforeUnload);
    window.addEventListener("click", handleClickCapture, true);
    return () => {
      window.removeEventListener("beforeunload", handleBeforeUnload);
      window.removeEventListener("click", handleClickCapture, true);
    };
  }, [isDirty]);

  function onSubmit(values: RoadmapFormValues) {
    updateMutation.mutate(toRoadmapWriteRequest(values), {
      onSuccess: () => {
        reset(values);
        setDraftVersion((version) => version + 1);
        onSaved();
      },
    });
  }

  return (
    <>
      <form onSubmit={handleSubmit(onSubmit)} noValidate hidden={hidden} className="space-y-5">
        {updateMutation.isError ? <ApiErrorAlert error={updateMutation.error} /> : null}

        <RoadmapFields key={draftVersion} form={form} disabled={updateMutation.isPending} />

        <div className="flex flex-col-reverse gap-2 border-t border-slate-200 pt-4 sm:flex-row sm:justify-end">
          <Button
            type="button"
            variant="outline"
            disabled={!isDirty || updateMutation.isPending}
            onClick={() => {
              reset(roadmapToFormValues(roadmap));
              setDraftVersion((version) => version + 1);
            }}
            className="min-h-11 sm:min-h-0"
          >
            Hủy thay đổi
          </Button>
          <Button
            type="submit"
            variant="primary"
            disabled={!isDirty}
            isLoading={updateMutation.isPending}
            className="min-h-11 sm:min-h-0"
          >
            Lưu thay đổi
          </Button>
        </div>
      </form>

      <ConfirmDialog
        isOpen={pendingHref !== null}
        onClose={() => setPendingHref(null)}
        onConfirm={() => {
          const href = pendingHref;
          setPendingHref(null);
          reset(roadmapToFormValues(roadmap));
          if (href) router.push(href);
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
