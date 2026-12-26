"use client";

import { useFieldArray, useWatch, type UseFormReturn } from "react-hook-form";
import { Button, Input, Select, Textarea } from "@/components";
import { formatMoney } from "@/lib/format";
import { DAY_OF_WEEK_LABELS } from "@/types/learning-roadmap";
import { RoadmapAssistant } from "./RoadmapAssistant";
import {
  DAY_OF_WEEK_VALIDATE,
  EMPTY_SCHEDULE_SLOT,
  END_DATE_VALIDATE,
  FEE_VALIDATE,
  GOAL_VALIDATE,
  MAX_GOAL_LENGTH,
  MAX_PLAN_CONTENT_LENGTH,
  MAX_PLAN_ITEMS,
  MAX_SCHEDULE_NOTE_LENGTH,
  MAX_SCHEDULE_SLOTS,
  PLAN_CONTENT_VALIDATE,
  PLAN_ITEMS_VALIDATE,
  PLANNED_SESSIONS_VALIDATE,
  SCHEDULE_NOTE_VALIDATE,
  SCHEDULE_SLOTS_VALIDATE,
  START_DATE_VALIDATE,
  START_TIME_VALIDATE,
  emptyPlanItem,
  endTimeValidate,
  nextWeekNumber,
  parseFee,
  weekNumberValidate,
  type RoadmapFormValues,
} from "../_lib/learning-roadmap-rules";

const DAY_OPTIONS = Object.entries(DAY_OF_WEEK_LABELS).map(([value, label]) => ({ value, label }));

interface RoadmapFieldsProps {
  form: UseFormReturn<RoadmapFormValues>;
  disabled?: boolean;
}

// Các ô FR-16 (thông tin lộ trình) và FR-17 (kế hoạch tuần), dùng chung cho hộp thoại tạo
// (SCR-TUT-07 [6]) và form sửa lộ trình nháp (SCR-TUT-08 [4])
export function RoadmapFields({ form, disabled = false }: RoadmapFieldsProps) {
  const {
    register,
    control,
    trigger,
    formState: { errors },
  } = form;
  const slots = useFieldArray({
    control,
    name: "scheduleSlots",
    rules: { validate: SCHEDULE_SLOTS_VALIDATE },
  });
  const plan = useFieldArray({
    control,
    name: "planItems",
    rules: { validate: PLAN_ITEMS_VALIDATE },
  });
  const goal = useWatch({ control, name: "goal" });
  const applicationId = useWatch({ control, name: "applicationId" });
  const scheduleNote = useWatch({ control, name: "scheduleNote" });
  const feeInput = useWatch({ control, name: "feePerSession" });
  const planItems = useWatch({ control, name: "planItems" });
  const parsedFee = parseFee(feeInput ?? "");

  // Đổi một khung lịch có thể làm khung khác hết (hoặc mới) chồng nhau: kiểm lại mọi giờ kết thúc
  function revalidateSlots() {
    void trigger(slots.fields.map((_, index) => `scheduleSlots.${index}.endTime` as const));
  }

  function revalidateWeeks() {
    void trigger(plan.fields.map((_, index) => `planItems.${index}.weekNumber` as const));
  }

  return (
    <div className="space-y-5">
      <RoadmapAssistant
        key={applicationId} applicationId={applicationId}
        form={form} replace={plan.replace} disabled={disabled}
      />
      <Textarea
        label="Mục tiêu"
        required
        rows={3}
        maxLength={MAX_GOAL_LENGTH}
        showCount
        currentValue={goal}
        disabled={disabled}
        placeholder="Ví dụ: Lấy lại nền tảng đại số, đạt 8 điểm bài kiểm tra cuối kỳ."
        error={errors.goal?.message}
        {...register("goal", { validate: GOAL_VALIDATE })}
      />

      {/* Lịch học (FR-16): 1–7 khung, cùng ngày không chồng nhau */}
      <fieldset className="space-y-3">
        <legend className="text-sm font-semibold text-on-surface">
          Lịch học ({slots.fields.length}/{MAX_SCHEDULE_SLOTS})
          <span className="ml-1 text-error">*</span>
        </legend>
        {slots.fields.map((field, index) => {
          const slotErrors = errors.scheduleSlots?.[index];
          return (
            <div
              key={field.id}
              className="rounded-2xl border border-slate-200 p-3 grid gap-3 sm:grid-cols-[1fr_1fr_1fr_auto] sm:items-start"
            >
              <Select
                label="Thứ"
                placeholder="Chọn thứ"
                options={DAY_OPTIONS}
                disabled={disabled}
                error={slotErrors?.dayOfWeek?.message}
                {...register(`scheduleSlots.${index}.dayOfWeek`, {
                  validate: DAY_OF_WEEK_VALIDATE,
                  onChange: revalidateSlots,
                })}
              />
              <Input
                type="time"
                label="Từ"
                disabled={disabled}
                error={slotErrors?.startTime?.message}
                {...register(`scheduleSlots.${index}.startTime`, {
                  validate: START_TIME_VALIDATE,
                  onChange: revalidateSlots,
                })}
              />
              <Input
                type="time"
                label="Đến"
                disabled={disabled}
                error={slotErrors?.endTime?.message}
                {...register(`scheduleSlots.${index}.endTime`, {
                  validate: endTimeValidate(index),
                  onChange: revalidateSlots,
                })}
              />
              <Button
                type="button"
                variant="ghost"
                disabled={disabled || slots.fields.length <= 1}
                onClick={() => {
                  slots.remove(index);
                  revalidateSlots();
                }}
                className="min-h-11 sm:mt-7"
                aria-label={`Gỡ khung lịch ${index + 1}`}
              >
                Gỡ
              </Button>
            </div>
          );
        })}
        {errors.scheduleSlots?.root?.message ? (
          <p role="alert" className="text-xs font-medium text-error">
            {errors.scheduleSlots.root.message}
          </p>
        ) : null}
        <Button
          type="button"
          variant="outline"
          disabled={disabled || slots.fields.length >= MAX_SCHEDULE_SLOTS}
          onClick={() => slots.append({ ...EMPTY_SCHEDULE_SLOT })}
          className="min-h-11 sm:min-h-0"
        >
          + Thêm khung lịch
        </Button>
      </fieldset>

      <Textarea
        label="Ghi chú lịch"
        rows={2}
        maxLength={MAX_SCHEDULE_NOTE_LENGTH}
        showCount
        currentValue={scheduleNote}
        disabled={disabled}
        placeholder="Ví dụ: Có thể đổi sang tối thứ Bảy khi học sinh thi học kỳ."
        error={errors.scheduleNote?.message}
        {...register("scheduleNote", { validate: SCHEDULE_NOTE_VALIDATE })}
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <Input
          label="Học phí mỗi buổi (₫)"
          required
          inputMode="numeric"
          disabled={disabled}
          placeholder="200000"
          error={errors.feePerSession?.message}
          helperText={parsedFee ? `${formatMoney(parsedFee)}/buổi` : undefined}
          {...register("feePerSession", { validate: FEE_VALIDATE })}
        />
        <Input
          type="date"
          label="Ngày bắt đầu"
          required
          disabled={disabled}
          error={errors.startDate?.message}
          {...register("startDate", {
            validate: START_DATE_VALIDATE,
            onChange: () => void trigger("endDate"),
          })}
        />
        <Input
          type="date"
          label="Ngày kết thúc"
          disabled={disabled}
          error={errors.endDate?.message}
          {...register("endDate", { validate: END_DATE_VALIDATE })}
        />
      </div>

      {/* Kế hoạch theo tuần (FR-17): 1–52 mục, số tuần không trùng */}
      <fieldset className="space-y-3">
        <legend className="text-sm font-semibold text-on-surface">
          Kế hoạch theo tuần ({plan.fields.length}/{MAX_PLAN_ITEMS})
          <span className="ml-1 text-error">*</span>
        </legend>
        {plan.fields.map((field, index) => {
          const itemErrors = errors.planItems?.[index];
          return (
            <div
              key={field.id}
              className="rounded-2xl border border-slate-200 p-3 grid gap-3 sm:grid-cols-[6rem_6rem_1fr_auto] sm:items-start"
            >
              <Input
                label="Tuần"
                inputMode="numeric"
                disabled={disabled}
                error={itemErrors?.weekNumber?.message}
                {...register(`planItems.${index}.weekNumber`, {
                  validate: weekNumberValidate(index),
                  onChange: revalidateWeeks,
                })}
              />
              <Input
                label="Số buổi"
                inputMode="numeric"
                disabled={disabled}
                error={itemErrors?.plannedSessions?.message}
                {...register(`planItems.${index}.plannedSessions`, {
                  validate: PLANNED_SESSIONS_VALIDATE,
                })}
              />
              <Textarea
                label="Nội dung"
                rows={2}
                maxLength={MAX_PLAN_CONTENT_LENGTH}
                disabled={disabled}
                error={itemErrors?.plannedContent?.message}
                {...register(`planItems.${index}.plannedContent`, {
                  validate: PLAN_CONTENT_VALIDATE,
                })}
              />
              <Button
                type="button"
                variant="ghost"
                disabled={disabled || plan.fields.length <= 1}
                onClick={() => {
                  plan.remove(index);
                  revalidateWeeks();
                }}
                className="min-h-11 sm:mt-7"
                aria-label={`Gỡ mục kế hoạch ${index + 1}`}
              >
                Gỡ
              </Button>
            </div>
          );
        })}
        {errors.planItems?.root?.message ? (
          <p role="alert" className="text-xs font-medium text-error">
            {errors.planItems.root.message}
          </p>
        ) : null}
        <Button
          type="button"
          variant="outline"
          disabled={disabled || plan.fields.length >= MAX_PLAN_ITEMS}
          onClick={() => plan.append(emptyPlanItem(nextWeekNumber(planItems ?? [])))}
          className="min-h-11 sm:min-h-0"
        >
          + Thêm tuần
        </Button>
      </fieldset>
    </div>
  );
}
