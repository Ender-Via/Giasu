"use client";

import { useState } from "react";
import { toApiError } from "@/lib/axios";
import { DAY_OF_WEEK_LABELS, type RoadmapDetail } from "@/types/learning-roadmap";
import { useSetPlanItemCompletion } from "../_lib/learning-roadmaps-api";

interface RoadmapPlanViewProps {
  roadmap: RoadmapDetail;
  onError: (message: string) => void;
}

// SCR-TUT-08 [4] khi PendingParent/Active/Ended — chỉ đọc nội dung FR-16 và kế hoạch tuần FR-17.
// Khi Active, mỗi tuần có ô đánh dấu hoàn thành, bấm là ghi ngay (hành vi 2).
export function RoadmapPlanView({ roadmap, onError }: RoadmapPlanViewProps) {
  const completion = useSetPlanItemCompletion(roadmap.id);
  const [savingItemId, setSavingItemId] = useState<string | null>(null);
  const canMark = roadmap.status === "Active";
  const planItems = [...roadmap.planItems].sort((a, b) => a.weekNumber - b.weekNumber);
  const doneCount = planItems.filter((item) => item.isDone).length;

  function toggle(itemId: string, isDone: boolean) {
    setSavingItemId(itemId);
    completion.mutate(
      { itemId, isDone },
      {
        // Ô đọc isDone từ dữ liệu đã lưu nên lỗi thì tự giữ trạng thái cũ
        onError: (err) => onError(toApiError(err).message),
        onSettled: () => setSavingItemId(null),
      }
    );
  }

  return (
    <div className="space-y-5">
      <section className="space-y-2">
        <h2 className="text-base font-bold text-on-surface">Mục tiêu</h2>
        <p className="text-sm text-on-surface whitespace-pre-wrap break-words">{roadmap.goal}</p>
      </section>

      <section className="space-y-2">
        <h2 className="text-base font-bold text-on-surface">Lịch học</h2>
        <ul className="flex flex-wrap gap-2">
          {roadmap.scheduleSlots.map((slot) => (
            <li
              key={`${slot.dayOfWeek}-${slot.startTime}`}
              className="rounded-full border border-slate-300 px-3 py-1 text-sm text-on-surface"
            >
              {DAY_OF_WEEK_LABELS[slot.dayOfWeek]} {slot.startTime}–{slot.endTime}
            </li>
          ))}
        </ul>
        {roadmap.scheduleNote ? (
          <p className="text-sm text-on-surface-variant whitespace-pre-wrap break-words">
            {roadmap.scheduleNote}
          </p>
        ) : null}
      </section>

      <section className="space-y-2">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-base font-bold text-on-surface">Kế hoạch theo tuần</h2>
          {canMark ? (
            <span className="text-xs text-on-surface-variant">
              Đã hoàn thành {doneCount}/{planItems.length} tuần
            </span>
          ) : null}
        </div>
        <ul className="space-y-2">
          {planItems.map((item) => {
            const text = (
              <span className="min-w-0 flex-1 text-sm text-on-surface whitespace-pre-wrap break-words">
                <span className="font-semibold">
                  Tuần {item.weekNumber} ({item.plannedSessions} buổi):
                </span>{" "}
                {item.plannedContent}
              </span>
            );
            return (
              <li
                key={item.id}
                className="rounded-2xl border border-slate-200 bg-surface-container-lowest p-3"
              >
                {canMark ? (
                  <label className="flex min-h-11 items-start gap-3 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={item.isDone}
                      disabled={savingItemId === item.id}
                      onChange={(event) => toggle(item.id, event.target.checked)}
                      className="mt-0.5 h-5 w-5 shrink-0 accent-primary cursor-pointer disabled:cursor-wait"
                    />
                    {text}
                  </label>
                ) : (
                  <div className="flex items-start gap-3">
                    {item.isDone ? (
                      <span className="text-xs font-semibold text-primary shrink-0 mt-0.5">✓</span>
                    ) : null}
                    {text}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </section>
    </div>
  );
}
