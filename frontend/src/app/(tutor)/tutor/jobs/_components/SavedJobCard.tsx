"use client";

import Link from "next/link";
import { Badge, Button, Icons } from "@/components";
import { formatVietnamDateFromUtc, formatVietnamDateTime } from "@/lib/datetime";
import { EDUCATION_LEVEL_LABELS } from "@/types/catalog";
import type { SavedRequestItem } from "@/types/tutor-job";
import { formatFeeRange, formatJobArea } from "../_lib/tutor-job-rules";

interface SavedJobCardProps {
  job: SavedRequestItem;
  isUnsaving: boolean;
  onUnsave: (job: SavedRequestItem) => void;
}

// SCR-TUT-04 [5] (tab Tin đã lưu): không hiện điểm phù hợp; tin không còn tuyển làm mờ, chỉ còn Bỏ lưu
export function SavedJobCard({ job, isUnsaving, onUnsave }: SavedJobCardProps) {
  const headline = `${job.subjectName} · ${EDUCATION_LEVEL_LABELS[job.educationLevel]} · Học sinh lớp ${job.studentGradeLevel}`;

  return (
    <article
      className={`rounded-2xl border border-slate-200/90 p-4 shadow-sm space-y-3 ${
        job.isAvailable
          ? "bg-surface-container-lowest"
          : "bg-slate-100/70 opacity-75"
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            {!job.isAvailable ? (
              <Badge tone="neutral">Tin không còn tuyển</Badge>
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
          variant="outline"
          size="sm"
          isLoading={isUnsaving}
          onClick={() => onUnsave(job)}
          className="shrink-0 min-h-11 sm:min-h-0"
        >
          Bỏ lưu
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
          {` · Lưu lúc ${formatVietnamDateTime(job.savedAtUtc)}`}
        </p>
      </div>

      <p className="text-sm text-on-surface-variant whitespace-pre-wrap break-words line-clamp-2">
        {job.requirements}
      </p>

      {job.isAvailable ? (
        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <div>
            {job.hasOpenApplication ? (
              <Badge tone="info" icon={<Icons.Check />}>
                Đã ứng tuyển
              </Badge>
            ) : null}
          </div>

          <Link
            href={`/tutor/jobs/${job.id}`}
            className="inline-flex min-h-11 sm:min-h-0 items-center justify-center rounded-full border border-slate-300 bg-surface-container-lowest px-4 py-2 text-sm font-semibold text-on-surface hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            Xem chi tiết
          </Link>
        </div>
      ) : null}
    </article>
  );
}
