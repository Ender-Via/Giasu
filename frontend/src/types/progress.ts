// Điểm kiểm tra (FR-21) và báo cáo tiến độ (FR-22, FR-23) — dùng chung cho SCR-TUT-08, SCR-PAR-07
import type { SessionSummary } from "./class-session";

// POST /api/learning-roadmaps/{id}/assessments · PUT /api/assessments/{id}
export interface AssessmentWriteRequest {
  title: string;
  testDate: string;
  score: number;
  targetScore: number | null;
  note: string | null;
}

export interface AssessmentItem {
  id: string;
  roadmapId: string;
  title: string;
  testDate: string;
  score: number;
  targetScore: number | null;
  note: string | null;
  createdAtUtc: string;
  updatedAtUtc: string;
}

// GET /api/learning-roadmaps/{id}/assessments — bài cũ trước (AC-PROGRESS-03)
export interface AssessmentList {
  items: AssessmentItem[];
  summary: {
    count: number;
    averageScore: number | null;
    latestScore: number | null;
    latestTargetScore: number | null;
  };
}

// POST /api/learning-roadmaps/{id}/progress-reports
export interface ProgressReportCreateRequest {
  periodStart: string;
  periodEnd: string;
  tutorComment: string | null;
}

export interface ProgressReportItem {
  id: string;
  roadmapId: string;
  periodStart: string;
  periodEnd: string;
  sessionsCompleted: number;
  sessionSummary: SessionSummary;
  planCompletionPercent: number;
  averageScore: number | null;
  isBehindSchedule: boolean;
  tutorComment: string | null;
  isAuto: boolean;
  generatedAtUtc: string;
}

// Trạng thái lệch tiến độ tính tại lúc đọc (FR-23, D35)
export interface ScheduleStatus {
  isBehindSchedule: boolean;
  overdueWeeks: number[];
  lagWeeks: number;
}

// GET /api/learning-roadmaps/{id}/progress-reports
export interface ProgressReportPage {
  items: ProgressReportItem[];
  page: number;
  pageSize: number;
  totalCount: number;
  scheduleStatus: ScheduleStatus;
}
