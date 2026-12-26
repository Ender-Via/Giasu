"use client";

import { useId, useState } from "react";
import { Icons } from "./Icons";
import { formatScore } from "@/lib/format";
import type { ReputationSummary } from "@/types/review";

// Chưa có đánh giá thì không có điểm; "Chưa có điểm" là đã có đánh giá nhưng hệ thống chưa tính
export function formatReputation(score: number | null, reviewCount: number): string {
  if (reviewCount === 0) return "Chưa có đánh giá";
  return score === null ? "Chưa có điểm" : `${formatScore(score)}/100`;
}

// Dòng điểm uy tín chỉ đọc (FR-28, D30): "Uy tín phụ huynh: 86,5/100 · ★ 4,5 (2 đánh giá)".
// Dùng ở SCR-TUT-08, SCR-PAR-07, SCR-PAR-05 (ui-screens.md SCR-TUT-08 hành vi 7).
export function ReputationLine({
  label,
  reputation,
  className = "",
}: {
  label: string;
  reputation: ReputationSummary | Pick<ReputationSummary, "score" | "reviewCount">;
  className?: string;
}) {
  const [showHelp, setShowHelp] = useState(false);
  const helpId = useId();
  const { score, reviewCount } = reputation;
  const averageStars = "averageStars" in reputation ? reputation.averageStars : null;

  return (
    <div className={`text-sm text-on-surface-variant ${className}`}>
      <p className="flex flex-wrap items-center gap-x-1">
        <span>
          {label}:{" "}
          <span className="font-semibold text-on-surface">
            {formatReputation(score, reviewCount)}
          </span>
          {reviewCount > 0 && averageStars !== null ? (
            <>
              {" · "}
              <span aria-hidden="true" className="text-amber-600">★</span>{" "}
              <span className="sr-only">trung bình </span>
              {formatScore(averageStars)} ({reviewCount} đánh giá)
            </>
          ) : null}
        </span>
        <button
          type="button"
          onClick={() => setShowHelp((value) => !value)}
          aria-expanded={showHelp}
          aria-controls={helpId}
          aria-label="Cách tính điểm uy tín"
          className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-full text-on-surface-variant hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary sm:min-h-8 sm:min-w-8"
        >
          <Icons.Info />
        </button>
      </p>
      <p id={helpId} hidden={!showHelp} className="text-xs">
        Điểm 0–100 tính từ đánh giá, tỷ lệ buổi học hoàn thành và số lần bị xử lý vi phạm.
      </p>
    </div>
  );
}
