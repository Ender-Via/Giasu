"use client";

import { useId, useState } from "react";
import { Icons } from "./Icons";
import { formatScore } from "@/lib/format";
import type { ReputationSummary } from "@/types/review";

// Dòng điểm uy tín chỉ đọc (FR-28, D30): "Uy tín phụ huynh: 86,5/100 · ★ 4,5 (2 đánh giá)".
// Dùng ở SCR-TUT-08, SCR-PAR-07, SCR-PAR-05 (ui-screens.md SCR-TUT-08 hành vi 7).
export function ReputationLine({
  label,
  reputation,
  className = "",
}: {
  label: string;
  reputation: ReputationSummary | Pick<ReputationSummary, "score">;
  className?: string;
}) {
  const [showHelp, setShowHelp] = useState(false);
  const helpId = useId();
  const { score } = reputation;
  const reviewStats = "averageStars" in reputation ? reputation : null;

  return (
    <div className={`text-sm text-on-surface-variant ${className}`}>
      <p className="flex flex-wrap items-center gap-x-1">
        <span>
          {label}:{" "}
          <span className="font-semibold text-on-surface">
            {score === null ? "Chưa có" : `${formatScore(score)}/100`}
          </span>
          {reviewStats && (reviewStats.reviewCount > 0 && reviewStats.averageStars !== null ? (
            <>
              {" · "}
              <span aria-hidden="true" className="text-amber-600">★</span>{" "}
              <span className="sr-only">trung bình </span>
              {formatScore(reviewStats.averageStars)} ({reviewStats.reviewCount} đánh giá)
            </>
          ) : (
            " · chưa có đánh giá"
          ))}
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
