// Kiểu phản chiếu DTO phiếu ứng tuyển của backend và bảng nhãn tiếng Việt (FR-09, FR-10; business-rules.md §2.4).
import type { BadgeTone } from "@/components";
import type { TutorRequestSummary } from "./tutor-job";

export type TutorApplicationStatus =
  | "Pending"
  | "Viewed"
  | "TrialInvited"
  | "Hired"
  | "NotHired"
  | "Rejected"
  | "Withdrawn";

export const TUTOR_APPLICATION_STATUS_LABELS: Record<TutorApplicationStatus, string> = {
  Pending: "Đang chờ xử lý",
  Viewed: "Đã xem",
  TrialInvited: "Mời dạy thử",
  Hired: "Nhận dạy chính thức",
  NotHired: "Không nhận",
  Rejected: "Bị từ chối",
  Withdrawn: "Đã rút",
};

// Tông nhãn theo design-system.md §3.2
export const TUTOR_APPLICATION_STATUS_TONES: Record<TutorApplicationStatus, BadgeTone> = {
  Pending: "info",
  Viewed: "info",
  TrialInvited: "warning",
  Hired: "positive",
  NotHired: "danger",
  Rejected: "danger",
  Withdrawn: "neutral",
};

// POST /api/tutor-applications
export interface ApplyRequest {
  requestId: string;
  profileId: string;
  introduction: string;
}

export interface ApplicationResult {
  id: string;
  status: TutorApplicationStatus;
}

export interface ApplicationItem extends ApplicationResult {
  requestId: string;
  profileId: string;
  profileTitle: string;
  request: TutorRequestSummary;
  requestAvailable: boolean;
  trialScheduledAtUtc: string | null;
  trialNote: string | null;
  // Các trường phụ thuộc thẻ sau (FR-11/FR-12, FR-14) để tương thích trước và sau khi BE bổ sung
  decisionReason?: string | null;
  conversationId?: string | null;
  createdAtUtc: string;
  updatedAtUtc: string;
}

// GET /api/tutor-applications/{id}
export interface ApplicationDetail extends ApplicationItem {
  introduction: string;
}

// GET /api/tutor-applications/mine
export interface ApplicationPage {
  page: number;
  pageSize: number;
  totalCount: number;
  openCount: number;
  items: ApplicationItem[];
}

export interface ApplicationQueryParams {
  status?: TutorApplicationStatus;
  page?: number;
  pageSize?: number;
}
