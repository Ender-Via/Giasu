"use client";

import { useState } from "react";
import { Badge, Button, EmptyState, ErrorAlert, Icons, LoadingSpinner, Pagination } from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime, formatVietnamShortDate } from "@/lib/datetime";
import { formatPercent, formatScore } from "@/lib/format";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import type { AssessmentItem, AssessmentList, ProgressReportItem, ScheduleStatus } from "@/types/progress";
import { PROGRESS_REPORTS_PAGE_SIZE, useAssessments, useProgressReports } from "../_lib/progress-api";
import { AssessmentModal } from "./AssessmentModal";
import { ProgressReportModal } from "./ProgressReportModal";

type AssessmentTarget = { assessment: AssessmentItem | null } | null;

interface ProgressTabProps {
  roadmap: RoadmapDetail;
  onSuccess: (message: string) => void;
}

// SCR-TUT-08 [6] — Điểm số & Tiến độ (FR-21 – FR-23)
export function ProgressTab({ roadmap, onSuccess }: ProgressTabProps) {
  const isActive = roadmap.status === "Active";
  const [reportPage, setReportPage] = useState(1);
  const assessments = useAssessments(roadmap.id);
  const reports = useProgressReports(roadmap.id, reportPage);
  const [assessmentTarget, setAssessmentTarget] = useState<AssessmentTarget>(null);
  const [isReportOpen, setIsReportOpen] = useState(false);

  return (
    <div className="space-y-6">
      {!isActive ? (
        <div
          role="note"
          className="rounded-2xl border border-slate-200 bg-surface-container-low p-4 text-sm text-on-surface-variant"
        >
          Lộ trình cần được phụ huynh đồng ý trước khi nhập điểm hoặc tạo báo cáo tiến độ.
        </div>
      ) : null}

      {/* Dải trạng thái tiến độ (FR-23) — chỉ có nghĩa khi lộ trình đang học */}
      {isActive && reports.data ? <ScheduleStatusBand status={reports.data.scheduleStatus} /> : null}

      {/* Điểm kiểm tra (FR-21) */}
      <section aria-labelledby="assessments-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="assessments-heading" className="text-lg font-bold text-on-surface">
            Điểm kiểm tra
          </h2>
          <Button
            variant="primary"
            disabled={!isActive}
            onClick={() => setAssessmentTarget({ assessment: null })}
            className="min-h-11 sm:min-h-0"
          >
            + Nhập điểm
          </Button>
        </div>

        {assessments.isPending ? <LoadingSpinner label="Đang tải điểm kiểm tra..." /> : null}
        {assessments.isError ? (
          <ErrorAlert
            title="Không tải được điểm kiểm tra"
            message={toApiError(assessments.error).message}
            onRetry={() => void assessments.refetch()}
          />
        ) : null}
        {assessments.data && assessments.data.items.length === 0 ? (
          <EmptyState title="Chưa có bài kiểm tra nào. Nhập điểm để theo dõi biểu đồ tiến bộ." />
        ) : null}
        {assessments.data && assessments.data.items.length > 0 ? (
          <>
            <SummaryRow summary={assessments.data.summary} />
            <ScoreChart items={assessments.data.items} />
            <AssessmentTable
              items={assessments.data.items}
              canEdit={isActive}
              onEdit={(assessment) => setAssessmentTarget({ assessment })}
            />
          </>
        ) : null}
      </section>

      {/* Báo cáo tiến độ (FR-22) */}
      <section aria-labelledby="reports-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="reports-heading" className="text-lg font-bold text-on-surface">
            Báo cáo tiến độ
          </h2>
          <Button
            variant="primary"
            disabled={!isActive}
            onClick={() => setIsReportOpen(true)}
            className="min-h-11 sm:min-h-0"
          >
            + Tạo báo cáo tiến độ
          </Button>
        </div>

        {reports.isPending ? <LoadingSpinner label="Đang tải báo cáo tiến độ..." /> : null}
        {reports.isError ? (
          <ErrorAlert
            title="Không tải được báo cáo tiến độ"
            message={toApiError(reports.error).message}
            onRetry={() => void reports.refetch()}
          />
        ) : null}
        {reports.data && reports.data.items.length === 0 ? (
          <EmptyState title="Chưa có báo cáo tiến độ nào. Hệ thống sẽ tự tổng hợp vào Chủ nhật hằng tuần." />
        ) : null}
        {reports.data && reports.data.items.length > 0 ? (
          <div aria-busy={reports.isFetching} className="space-y-3">
            {reports.data.items.map((report) => (
              <ReportCard key={report.id} report={report} />
            ))}
          </div>
        ) : null}
        {reports.data && reports.data.totalCount > PROGRESS_REPORTS_PAGE_SIZE ? (
          <Pagination
            currentPage={reportPage}
            totalPages={Math.ceil(reports.data.totalCount / PROGRESS_REPORTS_PAGE_SIZE)}
            totalItems={reports.data.totalCount}
            pageSize={PROGRESS_REPORTS_PAGE_SIZE}
            onPageChange={setReportPage}
          />
        ) : null}
      </section>

      <AssessmentModal
        isOpen={assessmentTarget !== null}
        roadmap={roadmap}
        assessment={assessmentTarget?.assessment ?? null}
        onClose={() => setAssessmentTarget(null)}
        onSaved={(created) => {
          setAssessmentTarget(null);
          onSuccess(created ? "Đã lưu điểm kiểm tra." : "Đã cập nhật điểm kiểm tra.");
        }}
      />
      <ProgressReportModal
        isOpen={isReportOpen}
        roadmap={roadmap}
        onClose={() => setIsReportOpen(false)}
        onCreated={() => {
          setIsReportOpen(false);
          setReportPage(1);
          onSuccess("Đã tạo báo cáo tiến độ và gửi phụ huynh.");
        }}
      />
    </div>
  );
}

function ScheduleStatusBand({ status }: { status: ScheduleStatus }) {
  if (!status.isBehindSchedule) {
    return (
      <div
        role="status"
        className="rounded-2xl border border-primary/20 bg-primary-fixed/50 p-4 flex items-center gap-3 text-sm text-primary"
      >
        <span className="shrink-0" aria-hidden="true">
          <Icons.Check />
        </span>
        <p className="font-semibold">Đúng tiến độ</p>
      </div>
    );
  }
  const weeks = status.overdueWeeks.map((week) => `Tuần ${week}`).join(", ");
  return (
    <div
      role="note"
      className="rounded-2xl border border-amber-200 bg-amber-100/60 p-4 flex items-start gap-3 text-sm text-amber-900"
    >
      <span className="text-amber-700 shrink-0 mt-0.5" aria-hidden="true">
        <Icons.Alert />
      </span>
      <p className="min-w-0 flex-1">
        <span className="font-semibold">Cảnh báo lệch tiến độ: </span>
        {weeks} đã quá hạn từ 2 tuần trở lên mà chưa đánh dấu hoàn thành (chậm {status.lagWeeks} tuần).
        Đánh dấu ở tab Lộ trình & Kế hoạch khi đã dạy xong.
      </p>
    </div>
  );
}

function SummaryRow({ summary }: { summary: AssessmentList["summary"] }) {
  const stats = [
    { label: "Số bài kiểm tra", value: String(summary.count) },
    { label: "Điểm trung bình", value: formatScore(summary.averageScore) },
    { label: "Điểm gần nhất", value: formatScore(summary.latestScore) },
    { label: "Mục tiêu gần nhất", value: formatScore(summary.latestTargetScore) },
  ];
  return (
    <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {stats.map((stat) => (
        <div key={stat.label} className="rounded-2xl border border-slate-200 bg-surface-container-lowest p-4">
          <dt className="text-xs font-semibold text-on-surface-variant">{stat.label}</dt>
          <dd className="mt-1 text-xl font-bold text-on-surface">{stat.value}</dd>
        </div>
      ))}
    </dl>
  );
}

// Biểu đồ cột HTML/Tailwind thuần (D03): cột là điểm, vạch ngang là điểm mục tiêu, thang 0–10
function ScoreChart({ items }: { items: AssessmentItem[] }) {
  return (
    <figure className="rounded-2xl border border-slate-200 bg-surface-container-lowest p-4">
      <figcaption className="mb-3 flex flex-wrap items-center gap-4 text-xs text-on-surface-variant">
        <span className="font-semibold text-on-surface">Biểu đồ điểm (thang 10)</span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-sm bg-primary" aria-hidden="true" /> Điểm
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-0.5 w-4 bg-amber-600" aria-hidden="true" /> Mục tiêu
        </span>
      </figcaption>
      <div className="overflow-x-auto">
        <ol className="flex h-48 min-w-max items-end gap-3 border-b border-slate-300 px-1">
          {items.map((item) => (
            <li
              key={item.id}
              className="relative flex h-full w-12 flex-col justify-end"
              aria-label={`${item.title}, ${formatVietnamShortDate(item.testDate)}: ${formatScore(item.score)} điểm${
                item.targetScore !== null ? `, mục tiêu ${formatScore(item.targetScore)}` : ""
              }`}
            >
              <span className="mb-1 text-center text-xs font-semibold text-on-surface" aria-hidden="true">
                {formatScore(item.score)}
              </span>
              <span
                className="block w-full rounded-t-md bg-primary"
                style={{ height: `${(item.score / 10) * 85}%` }}
                aria-hidden="true"
              />
              {item.targetScore !== null ? (
                <span
                  className="absolute -left-1 -right-1 h-0.5 bg-amber-600"
                  style={{ bottom: `${(item.targetScore / 10) * 85}%` }}
                  aria-hidden="true"
                />
              ) : null}
            </li>
          ))}
        </ol>
        <ol className="flex min-w-max gap-3 px-1 pt-1" aria-hidden="true">
          {items.map((item) => (
            <li key={item.id} className="w-12 text-center text-[11px] text-on-surface-variant">
              {formatVietnamShortDate(item.testDate).slice(0, 5)}
            </li>
          ))}
        </ol>
      </div>
    </figure>
  );
}

function AssessmentTable({
  items,
  canEdit,
  onEdit,
}: {
  items: AssessmentItem[];
  canEdit: boolean;
  onEdit: (item: AssessmentItem) => void;
}) {
  // Bảng xem mới nhất trước; biểu đồ giữ thứ tự thời gian tăng dần
  const rows = [...items].reverse();
  return (
    <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-surface-container-lowest">
      <table className="w-full min-w-[640px] text-left text-sm">
        <thead className="bg-surface-container-low text-xs font-semibold text-on-surface-variant">
          <tr>
            <th scope="col" className="px-4 py-3">Ngày</th>
            <th scope="col" className="px-4 py-3">Bài kiểm tra</th>
            <th scope="col" className="px-4 py-3 text-right">Điểm</th>
            <th scope="col" className="px-4 py-3 text-right">Mục tiêu</th>
            <th scope="col" className="px-4 py-3">Nhận xét</th>
            {canEdit ? <th scope="col" className="px-4 py-3"><span className="sr-only">Thao tác</span></th> : null}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200">
          {rows.map((item) => (
            <tr key={item.id}>
              <td className="whitespace-nowrap px-4 py-3">{formatVietnamShortDate(item.testDate)}</td>
              <td className="px-4 py-3 font-semibold text-on-surface break-words">{item.title}</td>
              <td className="px-4 py-3 text-right font-semibold">{formatScore(item.score)}</td>
              <td className="px-4 py-3 text-right">{formatScore(item.targetScore)}</td>
              <td className="px-4 py-3 text-on-surface-variant whitespace-pre-wrap break-words">{item.note ?? "—"}</td>
              {canEdit ? (
                <td className="px-4 py-3 text-right">
                  <Button variant="outline" size="sm" onClick={() => onEdit(item)} className="min-h-11 sm:min-h-0">
                    Sửa
                  </Button>
                </td>
              ) : null}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ReportCard({ report }: { report: ProgressReportItem }) {
  return (
    <article className="space-y-3 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-bold text-on-surface">
          {formatVietnamShortDate(report.periodStart)} – {formatVietnamShortDate(report.periodEnd)}
        </h3>
        <div className="flex flex-wrap gap-2">
          {report.isBehindSchedule ? <Badge tone="warning">Lệch tiến độ</Badge> : null}
          <Badge tone={report.isAuto ? "neutral" : "info"}>{report.isAuto ? "Tự động" : "Gia sư tạo"}</Badge>
        </div>
      </div>
      <dl className="grid grid-cols-1 gap-2 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-on-surface-variant">Buổi đã hoàn thành</dt>
          <dd className="font-semibold text-on-surface">{report.sessionsCompleted} buổi</dd>
        </div>
        <div>
          <dt className="text-on-surface-variant">Hoàn thành kế hoạch</dt>
          <dd className="font-semibold text-on-surface">{formatPercent(report.planCompletionPercent)}</dd>
        </div>
        <div>
          <dt className="text-on-surface-variant">Điểm trung bình</dt>
          <dd className="font-semibold text-on-surface">{formatScore(report.averageScore)}</dd>
        </div>
      </dl>
      {report.tutorComment ? (
        <p className="whitespace-pre-wrap break-words rounded-xl bg-surface-container-low px-3 py-2 text-sm text-on-surface">
          {report.tutorComment}
        </p>
      ) : null}
      <p className="text-xs text-on-surface-variant">Tạo lúc {formatVietnamDateTime(report.generatedAtUtc)}</p>
    </article>
  );
}
