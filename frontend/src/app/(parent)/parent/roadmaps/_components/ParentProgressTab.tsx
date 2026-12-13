"use client";

import { useState } from "react";
import { EmptyState, ErrorAlert, LoadingSpinner, Pagination } from "@/components";
import {
  AssessmentTable,
  ReportCard,
  ScheduleStatusBand,
  ScoreChart,
  SummaryRow,
} from "@/components/progress/ProgressReadout";
import { toApiError } from "@/lib/axios";
import { formatVietnamShortDate } from "@/lib/datetime";
import { formatScore } from "@/lib/format";
import { useAssessments, useProgressReports } from "@/lib/progress-api";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import type { AssessmentItem, ProgressReportPage } from "@/types/progress";

interface ReportPageSelection {
  number: number;
  previous?: ProgressReportPage;
}

// SCR-PAR-07 [6] — Điểm số & Tiến độ (FR-22, FR-23)
export function ParentProgressTab({ roadmap }: { roadmap: RoadmapDetail }) {
  const [reportPage, setReportPage] = useState<ReportPageSelection>({ number: 1 });
  const assessments = useAssessments(roadmap.id);
  const reports = useProgressReports(roadmap.id, reportPage.number);
  const reportError = reports.isError ? toApiError(reports.error) : null;
  const rejected = reportError?.status === 404 || reportError?.status === 403;
  const visibleReports = rejected ? undefined : reports.data ?? reportPage.previous;
  const totalPages = visibleReports
    ? Math.max(1, Math.ceil(visibleReports.totalCount / visibleReports.pageSize))
    : 1;

  if (reports.data && !reports.isPlaceholderData && reportPage.number > totalPages) {
    setReportPage({ number: totalPages });
  }

  const assessmentError = assessments.isError ? toApiError(assessments.error) : null;
  const visibleAssessments =
    assessmentError?.status === 404 || assessmentError?.status === 403
      ? undefined
      : assessments.data;

  return (
    <div className="min-w-0 space-y-6">
      {roadmap.status === "Active" && visibleReports && (
        <ScheduleStatusBand status={visibleReports.scheduleStatus} />
      )}

      <section className="space-y-4" aria-labelledby="parent-assessments">
        <h2 id="parent-assessments" className="text-lg font-bold">Điểm kiểm tra</h2>
        {assessments.isPending && <LoadingSpinner label="Đang tải điểm kiểm tra..." />}
        {assessmentError && (
          <ErrorAlert
            title={visibleAssessments ? "Không thể làm mới điểm kiểm tra" : "Không tải được điểm kiểm tra"}
            message={assessmentError.message}
            onRetry={() => void assessments.refetch()}
          />
        )}
        {visibleAssessments && (
          visibleAssessments.items.length === 0 ? (
            <EmptyState title="Chưa có bài kiểm tra nào." />
          ) : (
            <>
              <SummaryRow summary={visibleAssessments.summary} />
              <ScoreChart items={visibleAssessments.items} />
              <AssessmentCards items={visibleAssessments.items} />
              <div className="hidden xl:block">
                <AssessmentTable items={visibleAssessments.items} />
              </div>
            </>
          )
        )}
      </section>

      <section className="space-y-4" aria-labelledby="parent-progress-reports">
        <h2 id="parent-progress-reports" className="text-lg font-bold">Báo cáo tiến độ</h2>
        {reports.isPending && !visibleReports && (
          <LoadingSpinner label="Đang tải báo cáo tiến độ..." />
        )}
        {reportError && (
          <ErrorAlert
            title={visibleReports ? "Không thể làm mới báo cáo tiến độ" : "Không tải được báo cáo tiến độ"}
            message={reportError.message}
            onRetry={() => void reports.refetch()}
          />
        )}
        {visibleReports && (
          <>
            {visibleReports.items.length === 0 ? (
              <EmptyState title="Chưa có báo cáo tiến độ nào." />
            ) : (
              <div className="space-y-3" aria-busy={reports.isFetching}>
                {visibleReports.items.map((report) => (
                  <ReportCard key={report.id} report={report} />
                ))}
              </div>
            )}
            {totalPages > 1 && (
              <Pagination
                currentPage={visibleReports.page}
                totalPages={totalPages}
                totalItems={visibleReports.totalCount}
                pageSize={visibleReports.pageSize}
                onPageChange={(number) => setReportPage({ number, previous: visibleReports })}
              />
            )}
          </>
        )}
      </section>
    </div>
  );
}

function AssessmentCards({ items }: { items: AssessmentItem[] }) {
  return (
    <ul className="space-y-3 xl:hidden" aria-label="Danh sách bài kiểm tra">
      {items.map((item) => (
        <li key={item.id} className="space-y-2 rounded-2xl border border-slate-200 p-4">
          <div>
            <p className="break-words font-semibold">{item.title}</p>
            <time className="text-sm text-on-surface-variant" dateTime={item.testDate}>
              {formatVietnamShortDate(item.testDate)}
            </time>
          </div>
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <div>
              <dt className="text-on-surface-variant">Điểm</dt>
              <dd className="font-semibold">{formatScore(item.score)}</dd>
            </div>
            <div>
              <dt className="text-on-surface-variant">Mục tiêu</dt>
              <dd className="font-semibold">{formatScore(item.targetScore)}</dd>
            </div>
          </dl>
          {item.note && <p className="whitespace-pre-wrap break-words text-sm">{item.note}</p>}
        </li>
      ))}
    </ul>
  );
}
