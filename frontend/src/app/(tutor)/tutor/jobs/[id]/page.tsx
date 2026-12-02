"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  Badge,
  Button,
  EmptyState,
  ErrorAlert,
  LoadingSpinner,
  NoticeBanner,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateFromUtc } from "@/lib/datetime";
import { EDUCATION_LEVEL_LABELS } from "@/types/catalog";
import { useMyTutorProfiles } from "../../profiles/_lib/tutor-profiles-api";
import { useNotice } from "../../profiles/_lib/use-notice";
import { ScoringProfileReminder } from "../_components/ScoringProfileReminder";
import {
  formatFeeRange,
  formatJobArea,
  getMatchingScoreTone,
} from "../_lib/tutor-job-rules";
import {
  useSaveTutorJob,
  useTutorJobDetail,
  useUnsaveTutorJob,
} from "../_lib/tutor-jobs-api";
import { ApplySection } from "./_components/ApplySection";

// SCR-TUT-05 — Chi tiết tin (FR-07, FR-08, FR-09, FR-34)
export default function TutorJobDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data: job, isPending, isError, isFetching, error, refetch } = useTutorJobDetail(id);
  const profilesQuery = useMyTutorProfiles();
  const saveJob = useSaveTutorJob();
  const unsaveJob = useUnsaveTutorJob();
  const { notice, showSuccess, showError, clear } = useNotice();

  const backLink = (
    <Link
      href="/tutor/jobs"
      className="inline-flex min-h-11 sm:min-h-0 items-center text-sm font-semibold text-primary hover:underline"
    >
      ← Tìm tin tuyển
    </Link>
  );

  if (isPending) {
    return (
      <div className="py-8 space-y-4">
        {backLink}
        <LoadingSpinner label="Đang tải chi tiết tin..." />
      </div>
    );
  }

  if (!job) {
    const apiError = toApiError(error);
    return (
      <div className="py-8 space-y-4">
        {backLink}
        {apiError.status === 404 || !error ? (
          <EmptyState
            title="Tin không còn tuyển hoặc không tồn tại."
            message="Tin tìm gia sư này có thể đã được tuyển, đã đóng hoặc không còn hiển thị."
            actionText="Về Tìm tin tuyển"
            onAction={() => router.push("/tutor/jobs")}
          />
        ) : (
          <ErrorAlert
            title="Không tải được chi tiết tin"
            message={apiError.message}
            onRetry={() => void refetch()}
          />
        )}
      </div>
    );
  }

  const headline = `${job.subjectName} · ${EDUCATION_LEVEL_LABELS[job.educationLevel]} — Học sinh lớp ${job.studentGradeLevel}`;
  const isTogglingSave = saveJob.isPending || unsaveJob.isPending;
  const scoringProfile = job.scoringProfileId
    ? profilesQuery.data?.find((profile) => profile.id === job.scoringProfileId)
    : undefined;

  function handleToggleSave() {
    if (!job) return;
    clear();
    const mutation = job.isSaved ? unsaveJob : saveJob;
    mutation.mutate(job.id, {
      onError: (err) => showError(toApiError(err).message),
    });
  }

  return (
    <div className="py-8 space-y-4 sm:space-y-6">
      <div className="space-y-2">
        {backLink}

        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 flex-1 space-y-1">
            <h1 className="text-2xl font-bold text-on-surface break-words">
              {job.title?.trim() || headline}
            </h1>
            {job.title?.trim() ? (
              <p className="text-sm font-medium text-on-surface-variant">{headline}</p>
            ) : null}
          </div>

          {/* [1] Nút lưu tin */}
          <Button
            variant={job.isSaved ? "secondary" : "outline"}
            aria-pressed={job.isSaved}
            isLoading={isTogglingSave}
            onClick={handleToggleSave}
            className="shrink-0 min-h-11 sm:min-h-0"
          >
            <span aria-hidden="true">{job.isSaved ? "★" : "☆"}</span>{" "}
            {job.isSaved ? "Đã lưu" : "Lưu tin"}
          </Button>
        </div>
      </div>

      {isError && !isFetching ? (
        <ErrorAlert
          title="Không làm mới được chi tiết tin"
          message={toApiError(error).message}
          onRetry={() => void refetch()}
        />
      ) : null}

      {notice ? (
        <NoticeBanner message={notice.message} role={notice.role} onClose={clear} />
      ) : null}

      {/* [2] Tóm tắt & [3] Yêu cầu với gia sư */}
      <section className="rounded-3xl border border-slate-200/90 bg-surface-container-lowest p-4 sm:p-6 shadow-sm space-y-4">
        <div className="space-y-1.5 text-sm text-on-surface-variant">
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

        <div className="border-t border-slate-200/80 pt-4 space-y-2">
          <h2 className="text-base font-bold text-on-surface">Yêu cầu với gia sư</h2>
          <p className="text-sm text-on-surface whitespace-pre-wrap break-words leading-relaxed">
            {job.requirements}
          </p>
        </div>
      </section>

      {/* [4] Điểm phù hợp */}
      {job.matchingScore !== null && job.matchingBreakdown !== null ? (
        <section className="rounded-3xl border border-slate-200/90 bg-surface-container-lowest p-4 sm:p-6 shadow-sm space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-bold text-on-surface">
              Điểm phù hợp: {job.matchingScore}/100
            </h2>
            <Badge tone={getMatchingScoreTone(job.matchingScore)}>
              {job.matchingScore} Phù hợp
            </Badge>
            {scoringProfile ? (
              <span className="text-sm text-on-surface-variant">
                (theo hồ sơ &quot;{scoringProfile.title}&quot;)
              </span>
            ) : null}
          </div>
          <p className="text-sm text-on-surface-variant">
            Môn {job.matchingBreakdown.subject}/50 · Khu vực {job.matchingBreakdown.area}/30 ·
            Học phí {job.matchingBreakdown.fee}/20
          </p>
        </section>
      ) : (
        <ScoringProfileReminder />
      )}

      {/* [5] Ứng tuyển */}
      <ApplySection
        requestId={job.id}
        hasOpenApplication={job.hasOpenApplication}
        onApplied={showSuccess}
      />
    </div>
  );
}
