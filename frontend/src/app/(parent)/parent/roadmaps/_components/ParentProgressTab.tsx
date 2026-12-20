"use client";

import { useState } from "react";
import {
  AssessmentCards,
  AssessmentTable,
  EmptyState,
  ErrorAlert,
  LoadingSpinner,
  Pagination,
  ReportCard,
  ScheduleStatusBand,
  ScoreChart,
  SummaryRow,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { useAssessments, useProgressReports } from "@/lib/progress-api";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import type { ProgressReportPage } from "@/types/progress";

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
  const reportAccessDenied = reportError?.status === 403 || reportError?.status === 404;
  const visibleReports = reportAccessDenied ? undefined : reports.data ?? reportPage.previous;
  const totalPages = visibleReports
    ? Math.max(1, Math.ceil(visibleReports.totalCount / visibleReports.pageSize))
    : 1;

  if (reports.data && !reports.isPlaceholderData && reportPage.number > totalPages) {
    setReportPage({ number: totalPages });
  }

  const assessmentError = assessments.isError ? toApiError(assessments.error) : null;
  const assessmentAccessDenied = assessmentError?.status === 403 || assessmentError?.status === 404;
  const visibleAssessments = assessmentAccessDenied ? undefined : assessments.data;
  const newestFirst = [...(visibleAssessments?.items ?? [])].reverse();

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
            title={
              visibleAssessments
                ? "Không thể làm mới điểm kiểm tra"
                : "Không tải được điểm kiểm tra"
            }
            message={assessmentError.message}
            onRetry={assessmentAccessDenied ? undefined : () => void assessments.refetch()}
          />
        )}
        {visibleAssessments && (
          visibleAssessments.items.length === 0 ? (
            <EmptyState title="Chưa có bài kiểm tra nào." />
          ) : (
            <>
              <SummaryRow summary={visibleAssessments.summary} />
              <ScoreChart items={visibleAssessments.items} />
              <AssessmentCards items={newestFirst} />
              <div className="hidden xl:block">
                <AssessmentTable items={newestFirst} />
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
            title={
              visibleReports
                ? "Không thể làm mới báo cáo tiến độ"
                : "Không tải được báo cáo tiến độ"
            }
            message={reportError.message}
            onRetry={reportAccessDenied ? undefined : () => void reports.refetch()}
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
