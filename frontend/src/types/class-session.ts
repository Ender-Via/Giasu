// Kiểu phản chiếu DTO buổi học và đề nghị đổi lịch của backend, kèm bảng nhãn tiếng Việt
// (FR-18 – FR-20; business-rules.md §2.6, ui-screens.md §4.4). Dùng chung cho Gia sư và Phụ huynh.
import type { BadgeTone } from "@/components";

export type SessionStatus = "Scheduled" | "PendingConfirm" | "Completed" | "Disputed" | "Cancelled";
export type RescheduleStatus = "Pending" | "Accepted" | "Rejected";

export const SESSION_STATUSES: SessionStatus[] = [
  "Scheduled",
  "PendingConfirm",
  "Completed",
  "Disputed",
  "Cancelled",
];

export const SESSION_STATUS_LABELS: Record<SessionStatus, string> = {
  Scheduled: "Đã lên lịch",
  PendingConfirm: "Chờ phụ huynh xác nhận",
  Completed: "Đã hoàn thành",
  Disputed: "Đang khiếu nại",
  Cancelled: "Đã hủy",
};

// Tông nhãn theo design-system.md §3.2
export const SESSION_STATUS_TONES: Record<SessionStatus, BadgeTone> = {
  Scheduled: "info",
  PendingConfirm: "warning",
  Completed: "positive",
  Disputed: "danger",
  Cancelled: "neutral",
};

export const RESCHEDULE_STATUS_LABELS: Record<RescheduleStatus, string> = {
  Pending: "Chờ phản hồi",
  Accepted: "Đã chấp nhận",
  Rejected: "Đã từ chối",
};

export const RESCHEDULE_STATUS_TONES: Record<RescheduleStatus, BadgeTone> = {
  Pending: "warning",
  Accepted: "positive",
  Rejected: "danger",
};

// Mức tiếp thu 1–5 (BR-14)
export const UNDERSTANDING_LEVEL_LABELS: Record<number, string> = {
  1: "Rất yếu",
  2: "Yếu",
  3: "Trung bình",
  4: "Tốt",
  5: "Rất tốt",
};

export interface RescheduleRequestItem {
  id: string;
  requestedBy: string;
  proposedStartAtUtc: string;
  proposedEndAtUtc: string;
  reason: string;
  status: RescheduleStatus;
  createdAtUtc: string;
  respondedAtUtc: string | null;
  canRespond: boolean;
}

export interface ClassSessionItem {
  id: string;
  roadmapId: string;
  status: SessionStatus;
  scheduledStartAtUtc: string;
  scheduledEndAtUtc: string;
  taughtContent: string | null;
  homework: string | null;
  understandingLevel: number | null;
  tutorNote: string | null;
  recordedAtUtc: string | null;
  confirmedAtUtc: string | null;
  disputeReason: string | null;
  canRecord: boolean;
  canConfirm: boolean;
  canDispute: boolean;
  canCancel: boolean;
  myRescheduleCount: number;
  rescheduleRequests: RescheduleRequestItem[];
}

export interface SessionSummary {
  total: number;
  scheduled: number;
  completed: number;
  pendingConfirm: number;
  disputed: number;
  cancelled: number;
  completionPercent: number | null;
  averageUnderstanding: number | null;
}

export interface ClassSessionPage {
  summary: SessionSummary;
  items: ClassSessionItem[];
  page: number;
  pageSize: number;
  totalCount: number;
}

export interface ClassSessionQueryParams {
  status?: SessionStatus;
  page: number;
  pageSize: number;
}

// POST /api/learning-roadmaps/{id}/sessions/schedule
export interface ScheduleSessionRequest {
  scheduledStartAtUtc: string;
  scheduledEndAtUtc: string;
}

// POST /api/class-sessions/{id}/record
export interface RecordSessionRequest {
  taughtContent: string;
  homework: string | null;
  understandingLevel: number;
  tutorNote: string | null;
}

// POST /api/learning-roadmaps/{id}/sessions (ghi nhận trực tiếp buổi chưa lên lịch)
export type RecordDirectSessionRequest = ScheduleSessionRequest & RecordSessionRequest;

// POST /api/class-sessions/{id}/reschedule-requests
export interface ProposeRescheduleRequest {
  proposedStartAtUtc: string;
  proposedEndAtUtc: string;
  reason: string;
}

export interface SessionResult {
  id: string;
  status: SessionStatus;
}

export interface GeneratedSessions {
  createdCount: number;
}

export interface RescheduleOutcome {
  outcome: "Pending" | "SessionCancelled";
  sessionStatus: SessionStatus;
  request: RescheduleRequestItem | null;
}

export interface RescheduleResult {
  id: string;
  status: RescheduleStatus;
  sessionStatus: SessionStatus;
}
