import type { BadgeTone } from "@/components";

export const SESSION_STATUS_LABELS = {
  Scheduled: "Đã lên lịch",
  PendingConfirm: "Chờ phụ huynh xác nhận",
  Completed: "Đã hoàn thành",
  Disputed: "Đang khiếu nại",
  Cancelled: "Đã hủy",
} as const;

export type SessionStatus = keyof typeof SESSION_STATUS_LABELS;

export const SESSION_STATUS_TONES: Record<SessionStatus, BadgeTone> = {
  Scheduled: "info",
  PendingConfirm: "warning",
  Completed: "positive",
  Disputed: "danger",
  Cancelled: "neutral",
};

export const RESCHEDULE_STATUS_LABELS = {
  Pending: "Chờ phản hồi",
  Accepted: "Đã chấp nhận",
  Rejected: "Đã từ chối",
} as const;

export interface RescheduleRequest {
  id: string;
  requestedBy: string;
  proposedStartAtUtc: string;
  proposedEndAtUtc: string;
  reason: string;
  status: keyof typeof RESCHEDULE_STATUS_LABELS;
  createdAtUtc: string;
  respondedAtUtc: string | null;
  canRespond: boolean;
}

export interface ClassSession {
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
  rescheduleRequests: RescheduleRequest[];
}

export interface ClassSessionPage {
  items: ClassSession[];
  page: number;
  pageSize: number;
  totalCount: number;
}
