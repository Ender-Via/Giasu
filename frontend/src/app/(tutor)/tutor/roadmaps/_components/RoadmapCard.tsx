"use client";

import Link from "next/link";
import { Badge } from "@/components";
import { formatVietnamDateTime, formatVietnamShortDate } from "@/lib/datetime";
import { formatMoney } from "@/lib/format";
import {
  ROADMAP_STATUS_LABELS,
  ROADMAP_STATUS_TONES,
  type RoadmapListItem,
} from "@/types/learning-roadmap";

const LINK_CLASS =
  "inline-flex min-h-11 sm:min-h-0 items-center justify-center rounded-full border border-slate-300 bg-surface-container-lowest px-4 py-2 text-sm font-semibold text-on-surface hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary";

// SCR-TUT-07 [4] — Thẻ một lộ trình học của gia sư (FR-15)
export function RoadmapCard({ roadmap }: { roadmap: RoadmapListItem }) {
  return (
    <article className="rounded-2xl border border-slate-200/90 bg-surface-container-lowest p-4 shadow-sm space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Badge tone={ROADMAP_STATUS_TONES[roadmap.status]}>
          {ROADMAP_STATUS_LABELS[roadmap.status]}
        </Badge>
        <span className="text-xs text-on-surface-variant">
          Cập nhật {formatVietnamDateTime(roadmap.updatedAtUtc)}
        </span>
      </div>

      <div className="space-y-1">
        <h2 className="text-base font-bold text-on-surface break-words">
          {roadmap.subjectName} · Học sinh {roadmap.studentName} (Lớp {roadmap.studentGradeLevel})
        </h2>
        <p className="text-sm text-on-surface-variant break-words">
          Phụ huynh: {roadmap.counterpart.fullName} · Bắt đầu{" "}
          {formatVietnamShortDate(roadmap.startDate)} · {formatMoney(roadmap.feePerSession)}/buổi
        </p>
      </div>

      <div className="flex flex-wrap justify-end gap-2">
        {roadmap.status === "Active" ? (
          <Link href={`/tutor/roadmaps/${roadmap.id}?tab=sessions`} className={LINK_CLASS}>
            Buổi học
          </Link>
        ) : null}
        <Link href={`/tutor/roadmaps/${roadmap.id}`} className={LINK_CLASS}>
          Xem chi tiết
        </Link>
      </div>
    </article>
  );
}
