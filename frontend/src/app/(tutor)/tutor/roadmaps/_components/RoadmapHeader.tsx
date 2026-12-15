"use client";

import type { ReactNode } from "react";
import { Badge, ReputationLine } from "@/components";
import { formatVietnamShortDate } from "@/lib/datetime";
import { formatMoney } from "@/lib/format";
import { EDUCATION_LEVEL_LABELS, TEACHING_MODE_LABELS } from "@/types/catalog";
import {
  ROADMAP_STATUS_LABELS,
  ROADMAP_STATUS_TONES,
  type RoadmapDetail,
} from "@/types/learning-roadmap";

// Địa chỉ dạy: "12 Lê Lợi, P. Bến Thành, TP. HCM"; dạy trực tuyến thì không có
function formatTeachingPlace(roadmap: RoadmapDetail): string {
  const { relation } = roadmap;
  const parts = [relation.address, relation.ward, relation.province].filter(
    (part): part is string => Boolean(part?.trim())
  );
  const mode = TEACHING_MODE_LABELS[relation.teachingMode];
  return parts.length > 0 ? `${mode}: ${parts.join(", ")}` : mode;
}

// SCR-TUT-08 [1] — Đầu trang lộ trình: học sinh, phụ huynh và liên hệ, học phí, nút hành động
export function RoadmapHeader({ roadmap, action }: { roadmap: RoadmapDetail; action: ReactNode }) {
  const { relation } = roadmap;
  return (
    <section className="rounded-2xl border border-slate-200/90 bg-surface-container-lowest p-4 sm:p-5 shadow-sm space-y-3">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <h1 className="text-xl font-bold text-on-surface break-words">
          {relation.subjectName} · Học sinh {relation.studentName} (Lớp {relation.studentGradeLevel})
        </h1>
        <Badge tone={ROADMAP_STATUS_TONES[roadmap.status]}>
          {ROADMAP_STATUS_LABELS[roadmap.status]}
        </Badge>
      </div>

      <p className="text-sm text-on-surface-variant break-words">
        Phụ huynh: <span className="font-medium text-on-surface">{relation.counterpart.fullName}</span>{" "}
        · {relation.counterpart.phone} · {formatTeachingPlace(roadmap)}
      </p>
      <p className="text-sm text-on-surface-variant">
        {EDUCATION_LEVEL_LABELS[relation.educationLevel]} · {relation.sessionsPerWeek} buổi/tuần theo
        tin tuyển
      </p>
      <ReputationLine label="Uy tín phụ huynh" reputation={relation.counterpart.reputation} />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-on-surface">
          <span className="font-semibold">{formatMoney(roadmap.feePerSession)}/buổi</span> · Bắt đầu{" "}
          {formatVietnamShortDate(roadmap.startDate)}
          {roadmap.endDate ? ` · Kết thúc ${formatVietnamShortDate(roadmap.endDate)}` : ""}
        </p>
        {action}
      </div>

      {relation.requirements.trim() ? (
        <details className="text-sm text-on-surface-variant">
          <summary className="cursor-pointer font-semibold text-on-surface">Yêu cầu gốc của tin</summary>
          <p className="mt-2 whitespace-pre-wrap break-words">{relation.requirements}</p>
        </details>
      ) : null}
    </section>
  );
}
