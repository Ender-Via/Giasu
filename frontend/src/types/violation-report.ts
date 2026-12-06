// Kiểu phản chiếu DTO báo cáo vi phạm của backend và bảng nhãn tiếng Việt (FR-30, BR-20;
// business-rules.md §2.8, design-system.md §3.2).
import type { BadgeTone } from "@/components";
import type { ApplicationDetail } from "./tutor-application";

export type ViolationCategory = "Fraud" | "NoShow" | "Harassment" | "Payment" | "Other";
export type ViolationReportStatus = "Submitted" | "NeedMoreEvidence" | "Resolved" | "Dismissed";

export const VIOLATION_CATEGORY_LABELS: Record<ViolationCategory, string> = {
  Fraud: "Lừa đảo, đòi phí",
  NoShow: "Không đến buổi học",
  Harassment: "Quấy rối",
  Payment: "Tranh chấp tiền",
  Other: "Khác",
};

export const VIOLATION_REPORT_STATUS_LABELS: Record<ViolationReportStatus, string> = {
  Submitted: "Đã gửi",
  NeedMoreEvidence: "Cần bổ sung",
  Resolved: "Đã xử lý",
  Dismissed: "Bác bỏ",
};

export const VIOLATION_REPORT_STATUS_TONES: Record<ViolationReportStatus, BadgeTone> = {
  Submitted: "info",
  NeedMoreEvidence: "warning",
  Resolved: "positive",
  Dismissed: "neutral",
};

// POST /api/violation-reports, POST /api/violation-reports/{id}/supplement
export interface ViolationReportCreated {
  id: string;
  status: ViolationReportStatus;
}

export interface ViolationReportListItem {
  id: string;
  category: ViolationCategory;
  status: ViolationReportStatus;
  reportedUserName: string;
  evidenceRequest: string | null;
  createdAtUtc: string;
  updatedAtUtc: string;
}

// GET /api/violation-reports/mine
export interface ViolationReportPage {
  items: ViolationReportListItem[];
  page: number;
  pageSize: number;
  totalCount: number;
}

export interface ViolationEvidence {
  id: string;
  fileName: string;
  url: string | null;
  createdAtUtc: string;
}

// GET /api/violation-reports/{id} cho người gửi báo cáo
export interface ViolationReportDetail {
  id: string;
  applicationId: string;
  category: ViolationCategory;
  description: string;
  status: ViolationReportStatus;
  reportedUserName: string;
  evidences: ViolationEvidence[];
  evidenceRequest: string | null;
  supplementNote: string | null;
  resolution: string | null;
  createdAtUtc: string;
  updatedAtUtc: string;
  resolvedAtUtc: string | null;
}

export interface CreateViolationReportRequest {
  applicationId: string;
  category: ViolationCategory;
  description: string;
  files: File[];
}

export interface SupplementViolationReportRequest {
  note: string;
  files: File[];
}

// GET /api/tutor-applications/{id}: gia sư nhận ApplicationDetail; phụ huynh nhận thêm `tutor`
// (CandidateDetail). Form báo cáo chỉ đọc phần chung và tên gia sư.
export interface ReportTargetApplication extends ApplicationDetail {
  tutor?: { fullName: string };
}
