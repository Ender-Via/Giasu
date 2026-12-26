// Kiểu phản chiếu DTO lộ trình học của backend và bảng nhãn tiếng Việt (FR-15 – FR-17;
// business-rules.md §2.5, ui-screens.md §4.4). Dùng chung cho Gia sư và Phụ huynh.
import type { BadgeTone } from "@/components";
import type { EducationLevel, TeachingMode } from "./catalog";
import type { ReputationSummary } from "./review";

export type RoadmapStatus = "Draft" | "PendingParent" | "Active" | "Ended";

export const ROADMAP_STATUS_LABELS: Record<RoadmapStatus, string> = {
  Draft: "Nháp",
  PendingParent: "Chờ phụ huynh duyệt",
  Active: "Đang học",
  Ended: "Đã kết thúc",
};

// Tông nhãn theo design-system.md §3.2
export const ROADMAP_STATUS_TONES: Record<RoadmapStatus, BadgeTone> = {
  Draft: "neutral",
  PendingParent: "warning",
  Active: "positive",
  Ended: "neutral",
};

// dayOfWeek của backend: 1 = Thứ Hai ... 7 = Chủ nhật
export const DAY_OF_WEEK_LABELS: Record<number, string> = {
  1: "Thứ Hai",
  2: "Thứ Ba",
  3: "Thứ Tư",
  4: "Thứ Năm",
  5: "Thứ Sáu",
  6: "Thứ Bảy",
  7: "Chủ nhật",
};

export interface ScheduleSlot {
  dayOfWeek: number;
  startTime: string; // HH:mm
  endTime: string; // HH:mm
}

export interface PlanItemInput {
  weekNumber: number;
  plannedContent: string;
  plannedSessions: number;
}

export interface PlanItem extends PlanItemInput {
  id: string;
  isDone: boolean;
}

// PUT /api/learning-roadmaps/{id}
export interface RoadmapWriteRequest {
  goal: string;
  scheduleSlots: ScheduleSlot[];
  scheduleNote: string | null;
  feePerSession: number;
  startDate: string; // yyyy-MM-dd
  endDate: string | null;
  planItems: PlanItemInput[];
}

// POST /api/learning-roadmaps
export interface CreateRoadmapRequest extends RoadmapWriteRequest {
  applicationId: string;
}

export interface RoadmapResult {
  id: string;
  status: RoadmapStatus;
}

export interface RoadmapListItem extends RoadmapResult {
  applicationId: string;
  studentName: string | null;
  studentGradeLevel: number;
  subjectName: string;
  counterpart: { fullName: string; avatarUrl: string | null };
  startDate: string;
  feePerSession: number;
  updatedAtUtc: string;
}

// GET /api/learning-roadmaps/mine
export interface RoadmapPage {
  page: number;
  pageSize: number;
  totalCount: number;
  items: RoadmapListItem[];
}

export interface RoadmapQueryParams {
  status?: RoadmapStatus;
  page?: number;
  pageSize?: number;
}

export interface RoadmapRelation {
  subjectName: string;
  educationLevel: EducationLevel;
  sessionsPerWeek: number;
  teachingMode: TeachingMode;
  province: string | null;
  ward: string | null;
  address: string | null;
  requirements: string;
  studentName: string | null;
  studentGradeLevel: number;
  counterpart: {
    fullName: string;
    avatarUrl: string | null;
    phone: string;
    reputation: ReputationSummary;
  };
}

// GET /api/learning-roadmaps/{id}
export interface RoadmapDetail extends RoadmapResult {
  applicationId: string;
  goal: string;
  scheduleSlots: ScheduleSlot[];
  scheduleNote: string | null;
  feePerSession: number;
  startDate: string;
  endDate: string | null;
  planItems: PlanItem[];
  parentFeedback: string | null;
  relation: RoadmapRelation;
  createdAtUtc: string;
  updatedAtUtc: string;
  submittedAtUtc: string | null;
  approvedAtUtc: string | null;
}
