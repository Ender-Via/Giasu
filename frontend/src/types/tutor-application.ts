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
  // Lý do Từ chối/Không nhận (FR-11, FR-12) và hội thoại đã mở từ phiếu (FR-14)
  decisionReason: string | null;
  conversationId: string | null;
  createdAtUtc: string;
  updatedAtUtc: string;
}

// GET /api/tutor-applications/{id}
export interface ApplicationDetail extends ApplicationItem {
  introduction: string;
}

// Một dòng của GET /api/tutor-applications/mine: kèm lộ trình đã lập từ phiếu Hired (FR-15)
export interface ApplicationListItem extends ApplicationItem {
  roadmapId: string | null;
}

// GET /api/tutor-applications/mine
export interface ApplicationPage {
  page: number;
  pageSize: number;
  totalCount: number;
  openCount: number;
  items: ApplicationListItem[];
}

// POST /api/conversations (FR-14, S05-01): 201 khi tạo mới, 200 khi hội thoại đã có
export interface OpenConversationResponse {
  id: string;
  applicationId: string;
}

export interface ApplicationQueryParams {
  status?: TutorApplicationStatus;
  page?: number;
  pageSize?: number;
}
