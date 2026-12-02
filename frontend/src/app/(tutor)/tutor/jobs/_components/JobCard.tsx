"use client";

import Link from "next/link";
import { Badge, Button, Icons } from "@/components";
import { formatVietnamDateFromUtc } from "@/lib/datetime";
import { EDUCATION_LEVEL_LABELS } from "@/types/catalog";
import type { SearchItem } from "@/types/tutor-job";
import { formatFeeRange, formatJobArea, getMatchingScoreTone } from "../_lib/tutor-job-rules";

interface JobCardProps {
  job: SearchItem;
  isTogglingSave: boolean;
  onToggleSave: (job: SearchItem) => void;
}

// SCR-TUT-04 [5] — Thẻ một tin tuyển trong danh sách tìm kiếm
export function JobCard({ job, isTogglingSave, onToggleSave }: JobCardProps) {
  const detailHref = `/tutor/jobs/${job.id}`;
  const headline = `${job.subjectName} · ${EDUCATION_LEVEL_LABELS[job.educationLevel]} · Học sinh lớp ${job.studentGradeLevel}`;

  return (
    <article className="relative rounded-2xl border border-slate-200/90 bg-surface-container-lowest p-4 shadow-sm space-y-3 transition-colors hover:border-slate-300">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            {job.matchingScore !== null ? (
              <Badge tone={getMatchingScoreTone(job.matchingScore)}>
                {job.matchingScore} Phù hợp
              </Badge>
            ) : null}
            <h2 className="text-base font-bold text-on-surface break-words">
              {job.title?.trim() || headline}
            </h2>
          </div>

          {job.title?.trim() ? (
            <p className="text-sm font-medium text-on-surface">{headline}</p>
          ) : null}
        </div>

        <Button
          variant={job.isSaved ? "secondary" : "outline"}
          size="sm"
          aria-pressed={job.isSaved}
          isLoading={isTogglingSave}
          onClick={() => onToggleSave(job)}
          className="relative z-10 shrink-0 min-h-11 sm:min-h-0"
        >
          <span aria-hidden="true">{job.isSaved ? "★" : "☆"}</span>{" "}
          {job.isSaved ? "Đã lưu" : "Lưu tin"}
        </Button>
      </div>

      <div className="space-y-1 text-sm text-on-surface-variant">
        <p className="break-words">
          {formatJobArea(job)} · {job.sessionsPerWeek} buổi/tuần
        </p>
        <p>
          <span className="font-semibold text-on-surface">
            {formatFeeRange(job.minFee, job.maxFee)}
          </span>
          {job.approvedAtUtc ? ` · Đăng ${formatVietnamDateFromUtc(job.approvedAtUtc)}` : ""}
        </p>
      </div>

      <p className="text-sm text-on-surface-variant whitespace-pre-wrap break-words line-clamp-2">
        {job.requirements}
      </p>

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
        <div>
          {job.hasOpenApplication ? (
            <Badge tone="info" icon={<Icons.Check />}>
              Đã ứng tuyển
            </Badge>
          ) : null}
        </div>

        {/* Trên điện thoại (< sm), pseudo-element trải khắp thẻ để bấm đâu trên thẻ cũng vào chi tiết */}
        <Link
          href={detailHref}
          className="inline-flex min-h-11 sm:min-h-0 items-center justify-center rounded-full border border-slate-300 bg-surface-container-lowest px-4 py-2 text-sm font-semibold text-on-surface hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary after:absolute after:inset-0 sm:after:hidden"
        >
          Xem chi tiết
        </Link>
      </div>
    </article>
  );
}
