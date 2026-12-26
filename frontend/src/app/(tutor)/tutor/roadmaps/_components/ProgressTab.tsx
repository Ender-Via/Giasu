"use client";

import { useState } from "react";
import {
  AssessmentCards,
  AssessmentTable,
  Button,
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
import type { RoadmapDetail } from "@/types/learning-roadmap";
import type { AssessmentItem } from "@/types/progress";
import { PROGRESS_REPORTS_PAGE_SIZE, useAssessments, useProgressReports } from "@/lib/progress-api";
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
  const editAssessment = isActive
    ? (assessment: AssessmentItem) => setAssessmentTarget({ assessment })
    : undefined;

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
      {isActive && reports.data ? (
        <ScheduleStatusBand status={reports.data.scheduleStatus}>
          Đánh dấu ở tab Lộ trình & Kế hoạch khi đã dạy xong.
        </ScheduleStatusBand>
      ) : null}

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
        {/* Lần tải lại lỗi khi đã có dữ liệu: giữ dữ liệu cũ, cảnh báo phía trên (§4.2) */}
        {assessments.isError && !assessments.isFetching ? (
          <ErrorAlert
            title={assessments.data ? "Không làm mới được điểm kiểm tra" : "Không tải được điểm kiểm tra"}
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
            {/* Bảng từ xl, thẻ dưới xl (§4.6) */}
            <AssessmentCards items={[...assessments.data.items].reverse()} onEdit={editAssessment} />
            <div className="hidden xl:block">
              <AssessmentTable items={[...assessments.data.items].reverse()} onEdit={editAssessment} />
            </div>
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
        {reports.isError && !reports.isFetching ? (
          <ErrorAlert
            title={reports.data ? "Không làm mới được báo cáo tiến độ" : "Không tải được báo cáo tiến độ"}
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
      {isReportOpen && (
        <ProgressReportModal
          isOpen
          roadmap={roadmap}
          onClose={() => setIsReportOpen(false)}
          onCreated={() => {
            setIsReportOpen(false);
            setReportPage(1);
            onSuccess("Đã tạo báo cáo tiến độ và gửi phụ huynh.");
          }}
        />
      )}
    </div>
  );
}
