"use client";

import { useState } from "react";
import { useForm, type UseFormReturn } from "react-hook-form";
import { ApiErrorAlert, Button, ConfirmDialog, Input, Textarea } from "@/components";
import { useSuggestPlan, type SuggestedPlan } from "../_lib/learning-ai-api";
import {
  MAX_PLAN_ITEMS, type PlanItemFields, type RoadmapFormValues,
} from "../_lib/learning-roadmap-rules";

type Draft = Pick<RoadmapFormValues, "goal" | "planItems">;

interface Props {
  form: UseFormReturn<RoadmapFormValues>;
  replace: (items: PlanItemFields[]) => void;
  applicationId: string;
  disabled: boolean;
}

function hasContent(draft: Draft) {
  return draft.goal.trim() || draft.planItems.length > 1 || draft.planItems.some(
    (item) => item.plannedContent.trim() || item.plannedSessions || item.weekNumber !== "1"
  );
}

export function RoadmapAssistant({ form, replace, applicationId, disabled }: Props) {
  const ai = useSuggestPlan();
  const options = useForm({
    defaultValues: { weeks: Math.max(4, form.getValues("planItems").length), prompt: "" },
  });
  const [preview, setPreview] = useState<Draft | null>(null);
  const [undo, setUndo] = useState<Draft | null>(null);
  const [message, setMessage] = useState("");
  const busy = disabled || ai.isPending;

  function snapshot(): Draft {
    return {
      goal: form.getValues("goal"),
      planItems: form.getValues("planItems").map((item) => ({ ...item })),
    };
  }

  function apply(next: Draft, restoring = false) {
    if (disabled) return;
    setUndo(restoring ? null : snapshot());
    setPreview(null);
    form.clearErrors(["goal", "planItems"]);
    form.setValue("goal", next.goal, { shouldDirty: true });
    replace(next.planItems);
    setMessage(restoring ? "Đã hoàn tác." : "Đã điền bản nháp. Hãy kiểm tra trước khi lưu.");
  }

  function receive(result: SuggestedPlan) {
    const next = {
      goal: result.goal,
      planItems: result.planItems.map((item) => ({
        weekNumber: String(item.weekNumber),
        plannedSessions: String(item.plannedSessions),
        plannedContent: item.plannedContent,
      })),
    };
    // Kiểm tra lúc có kết quả để giữ cả những thay đổi vừa nhập trong khi chờ.
    if (hasContent(snapshot())) setPreview(next);
    else apply(next);
  }

  async function suggest(edit: boolean) {
    if (!applicationId || busy) return;
    ai.reset();
    setMessage("");
    const prompt = options.getValues("prompt").trim();
    if (edit && !prompt) {
      options.setError("prompt", { message: "Nhập yêu cầu chỉnh sửa bản nháp." }, { shouldFocus: true });
      return;
    }
    if (!edit && !(await options.trigger("weeks"))) return;
    if (edit && !(await form.trigger(["goal", "planItems"]))) {
      setMessage("Hãy điền đủ mục tiêu, số buổi và nội dung từng tuần trước khi chỉnh sửa.");
      return;
    }
    const { goal, planItems } = snapshot();
    const body = edit ? {
      applicationId, weeks: planItems.length, instruction: prompt,
      draft: {
        goal,
        planItems: planItems.map((item) => ({
          weekNumber: Number(item.weekNumber),
          plannedSessions: Number(item.plannedSessions),
          plannedContent: item.plannedContent,
        })),
      },
    } : { applicationId, weeks: Number(options.getValues("weeks")), notes: prompt || undefined };
    ai.mutate(body, { onSuccess: (result) => { if (result) receive(result); } });
  }

  return (
    <section aria-label="Trợ lý lộ trình" className="space-y-3 rounded-2xl bg-surface-container-low p-4">
      <h3 className="font-semibold">Soạn lộ trình với AI</h3>
      <div className="grid items-start gap-3 sm:grid-cols-[9rem_1fr]">
        <Input
          label="Số tuần gợi ý"
          type="number" min={1} max={MAX_PLAN_ITEMS} disabled={busy}
          onKeyDown={(event) => { if (event.key === "Enter") event.preventDefault(); }}
          error={options.formState.errors.weeks?.message}
          {...options.register("weeks", {
            valueAsNumber: true,
            validate: (n) => (Number.isInteger(n) && n >= 1 && n <= MAX_PLAN_ITEMS) || "Chọn từ 1 đến 52 tuần.",
          })}
        />
        <Textarea
          label="Ghi chú hoặc yêu cầu chỉnh sửa"
          placeholder="Ví dụ: Giảm tải tuần 3 để ôn giữa kỳ."
          maxLength={1000} rows={2} disabled={busy}
          error={options.formState.errors.prompt?.message}
          {...options.register("prompt", { onChange: () => options.clearErrors("prompt") })}
        />
      </div>
      <p className="text-xs text-on-surface-variant">
        {applicationId ? "Ghi chú là tùy chọn khi tạo mới. Chỉnh sửa giữ số tuần của bản nháp." : "Chọn phiếu nhận dạy để dùng AI."}
        {" "}Chỉ nhập yêu cầu học tập, tránh thông tin cá nhân.
      </p>
      <div className="flex flex-wrap gap-2">
        <Button disabled={busy || !applicationId} onClick={() => void suggest(false)}>AI gợi ý</Button>
        <Button variant="outline" disabled={busy || !applicationId} onClick={() => void suggest(true)}>AI chỉnh sửa</Button>
        {undo && <Button variant="ghost" disabled={busy} onClick={() => apply(undo, true)}>Hoàn tác</Button>}
      </div>
      {ai.isError && <ApiErrorAlert error={ai.error} />}
      <p role="status" className="text-sm empty:hidden">{ai.isPending ? "AI đang soạn lộ trình…" : message}</p>
      <ConfirmDialog
        isOpen={preview !== null} title="Thay nội dung bản nháp?"
        confirmText="Thay nội dung" cancelText="Giữ bản cũ"
        onClose={() => setPreview(null)}
        onConfirm={() => { if (preview) apply(preview); }}
        message={
          <div className="space-y-3">
            <p>Chỉ thay mục tiêu và kế hoạch tuần. Lịch học, học phí và ngày bắt đầu được giữ nguyên.</p>
            <div className="max-h-60 space-y-2 overflow-y-auto break-words">
              <strong>{preview?.goal}</strong>
              {preview?.planItems.map((item) => (
                <p key={item.weekNumber}>Tuần {item.weekNumber} ({item.plannedSessions} buổi) · {item.plannedContent}</p>
              ))}
            </div>
          </div>
        }
      />
    </section>
  );
}
