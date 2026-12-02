// Quy tắc kiểm tra và hành vi cho SCR-TUT-05 [5] và SCR-TUT-06 (FR-09, FR-10, BR-08, BR-09, D21).
import {
  TUTOR_APPLICATION_STATUS_LABELS,
  type TutorApplicationStatus,
} from "@/types/tutor-application";

const APPLICATION_STATUS_MAP = new Map<string, TutorApplicationStatus>(
  (Object.keys(TUTOR_APPLICATION_STATUS_LABELS) as TutorApplicationStatus[]).map((key) => [key, key])
);

export function parseTutorApplicationStatus(value: string): TutorApplicationStatus | "" {
  return APPLICATION_STATUS_MAP.get(value) ?? "";
}

export const APPLICATIONS_PAGE_SIZE = 20;
export const MAX_OPEN_APPLICATIONS = 5; // BR-08, D21
export const MIN_INTRODUCTION_LENGTH = 20;
export const MAX_INTRODUCTION_LENGTH = 1000;

export interface ApplyFormValues {
  profileId: string;
  introduction: string;
}

export const APPLY_PROFILE_VALIDATE = {
  required: (value: string) => value.trim() !== "" || "Vui lòng chọn hồ sơ",
};

export const APPLY_INTRODUCTION_VALIDATE = {
  length: (value: string) => {
    const length = value.trim().length;
    return (
      (length >= MIN_INTRODUCTION_LENGTH && length <= MAX_INTRODUCTION_LENGTH) ||
      "Lời giới thiệu từ 20 đến 1000 ký tự"
    );
  },
};

// BR-09: chỉ rút được phiếu đang Pending hoặc Viewed
export function canWithdrawApplication(status: TutorApplicationStatus): boolean {
  return status === "Pending" || status === "Viewed";
}

// SCR-TUT-06 hành vi 1: xem tin khi Pending, Viewed, TrialInvited và requestAvailable = true
export function canViewJobFromApplication(
  status: TutorApplicationStatus,
  requestAvailable: boolean
): boolean {
  if (!requestAvailable) return false;
  return status === "Pending" || status === "Viewed" || status === "TrialInvited";
}

// SCR-TUT-06 hành vi 1 & 3:
// - Viewed, TrialInvited, Hired → "Nhắn tin"
// - Rejected, NotHired, Withdrawn → "Xem tin nhắn" nếu đã có hội thoại (conversationId)
export function getMessageButtonLabel(
  status: TutorApplicationStatus,
  conversationId?: string | null
): string | null {
  if (status === "Viewed" || status === "TrialInvited" || status === "Hired") {
    return "Nhắn tin";
  }
  if (
    (status === "Rejected" || status === "NotHired" || status === "Withdrawn") &&
    conversationId
  ) {
    return "Xem tin nhắn";
  }
  return null;
}
