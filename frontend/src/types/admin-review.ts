import type { TutorProfileEvidenceResponse, TutorProfileResponse } from "@/types/tutor-profile";

export interface AdminReviewPerson {
  id: string;
  fullName: string;
  email: string;
  phone: string;
}

export interface AdminTutorReviewItem extends TutorProfileResponse {
  tutor: AdminReviewPerson & { verificationStatus: string; avatarUrl: string | null };
  reviewedByName: string | null;
  reviewedAtUtc: string | null;
}

export interface AdminTutorReviewDetail extends AdminTutorReviewItem {
  evidences: TutorProfileEvidenceResponse[];
}

export type AdminTutorReviewStatus = "PendingReview" | "Approved" | "Rejected";

export interface AdminTutorReviewPage {
  items: AdminTutorReviewItem[];
  page: number;
  pageSize: number;
  totalCount: number;
}

export type AdminJobReviewStatus =
  | "PendingReview"
  | "Recruiting"
  | "Rejected"
  | "Hired"
  | "Closed";

export interface AdminJobReviewItem {
  id: string;
  title: string | null;
  studentId: string;
  studentName: string;
  studentGradeLevel: number;
  subjectId: number;
  subjectName: string;
  educationLevel: string;
  teachingMode: string;
  province: string | null;
  ward: string | null;
  address: string | null;
  sessionsPerWeek: number;
  minFee: number;
  maxFee: number;
  requirements: string;
  status: AdminJobReviewStatus;
  openApplicationCount: number;
  rejectReason: string | null;
  expiresAtUtc: string | null;
  submittedAtUtc: string;
  reviewedAtUtc: string | null;
  reviewedByName: string | null;
  createdAtUtc: string;
  updatedAtUtc: string;
  parent: AdminReviewPerson;
}

export type AdminJobReviewDetail = AdminJobReviewItem;

export interface AdminJobReviewPage {
  items: AdminJobReviewItem[];
  page: number;
  pageSize: number;
  totalCount: number;
}

export interface RejectReviewRequest {
  reason: string;
}
