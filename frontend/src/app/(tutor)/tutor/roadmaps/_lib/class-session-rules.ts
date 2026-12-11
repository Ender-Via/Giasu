// Quy tắc ô nhập của các hộp thoại buổi học (SCR-TUT-08 [5]), cùng giới hạn và câu với validator
// backend class_sessions.py (FR-18, FR-20; BR-14, BR-15).
import { getTodayVietnamDateString } from "@/lib/datetime";
import type {
  ClassSessionItem,
  ProposeRescheduleRequest,
  RecordSessionRequest,
  ScheduleSessionRequest,
  SessionStatus,
} from "@/types/class-session";
import { SESSION_STATUSES } from "@/types/class-session";
import type { RoadmapDetail } from "@/types/learning-roadmap";

export const SESSIONS_PAGE_SIZE = 20;
export const MAX_TAUGHT_CONTENT_LENGTH = 2000;
export const MAX_HOMEWORK_LENGTH = 1000;
export const MAX_TUTOR_NOTE_LENGTH = 1000;
export const MAX_REASON_LENGTH = 500;
// Đổi lịch phải trước giờ học ít nhất 2 giờ (BR-15)
const MIN_RESCHEDULE_NOTICE_MS = 2 * 60 * 60 * 1000;

export function parseSessionStatus(raw: string): SessionStatus | "" {
  return SESSION_STATUSES.find((status) => status === raw) ?? "";
}

// ── Khung giờ: một ngày + giờ bắt đầu + giờ kết thúc, theo giờ Việt Nam ─────────────────────────

export interface TimeRangeFields {
  date: string; // yyyy-MM-dd
  startTime: string; // HH:mm
  endTime: string; // HH:mm
}

export const EMPTY_TIME_RANGE: TimeRangeFields = { date: "", startTime: "", endTime: "" };

// Ghép ngày giờ Việt Nam thành chuỗi ISO có múi giờ +07:00 để gửi backend
export function toVietnamIso(date: string, time: string): string {
  return `${date}T${time}:00+07:00`;
}

function toMillis(date: string, time: string): number {
  return new Date(toVietnamIso(date, time)).getTime();
}

export function toTimeRangeRequest(fields: TimeRangeFields): ScheduleSessionRequest {
  return {
    scheduledStartAtUtc: toVietnamIso(fields.date, fields.startTime),
    scheduledEndAtUtc: toVietnamIso(fields.date, fields.endTime),
  };
}

// Ngày phải nằm trong thời gian của lộ trình (startDate ≤ ngày ≤ endDate nếu có). Ghi nhận trực
// tiếp buổi đã dạy thì bỏ mốc endDate (enforceEnd = false), giống backend record_direct (FR-18)
export function sessionDateValidate(roadmap: RoadmapDetail, enforceEnd = true) {
  return {
    required: (value: string) => value !== "" || "Vui lòng chọn ngày học",
    range: (value: string) => {
      if (value === "") return true;
      if (value < roadmap.startDate) return "Ngày học không được trước ngày bắt đầu lộ trình";
      if (enforceEnd && roadmap.endDate && value > roadmap.endDate) {
        return "Ngày học không được sau ngày kết thúc lộ trình";
      }
      return true;
    },
  };
}

export const START_TIME_VALIDATE = {
  required: (value: string) => value !== "" || "Vui lòng nhập giờ bắt đầu",
};

// Giờ kết thúc sau giờ bắt đầu; when quyết định buổi phải ở tương lai (lên lịch, đổi lịch) hay đã
// kết thúc (ghi nhận trực tiếp, BR-14)
export function endTimeValidate<T extends TimeRangeFields>(when: "future" | "past") {
  return {
    required: (value: string) => value !== "" || "Vui lòng nhập giờ kết thúc",
    order: (value: string, values: T) =>
      !values.startTime || value > values.startTime || "Giờ kết thúc phải sau giờ bắt đầu",
    time: (value: string, values: T) => {
      if (!values.date || !values.startTime || !value) return true;
      if (when === "future") {
        return (
          toMillis(values.date, values.startTime) > Date.now() ||
          "Giờ bắt đầu phải ở tương lai"
        );
      }
      return (
        toMillis(values.date, value) <= Date.now() || "Không thể ghi nhận buổi học ở tương lai."
      );
    },
  };
}

// Ngày mặc định của ô chọn ngày: hôm nay theo giờ Việt Nam, kẹp vào khoảng của lộ trình
// (enforceEnd như sessionDateValidate)
export function defaultSessionDate(roadmap: RoadmapDetail, enforceEnd = true): string {
  const today = getTodayVietnamDateString();
  if (today < roadmap.startDate) return roadmap.startDate;
  if (enforceEnd && roadmap.endDate && today > roadmap.endDate) return roadmap.endDate;
  return today;
}

// ── Ghi nhận buổi học (FR-18) ───────────────────────────────────────────────────────────────────

export interface RecordFormValues extends TimeRangeFields {
  taughtContent: string;
  homework: string;
  understandingLevel: string;
  tutorNote: string;
}

export const TAUGHT_CONTENT_VALIDATE = {
  length: (value: string) => {
    const length = value.trim().length;
    return (
      (length >= 5 && length <= MAX_TAUGHT_CONTENT_LENGTH) || "Nội dung đã dạy từ 5 đến 2000 ký tự"
    );
  },
};

export const HOMEWORK_VALIDATE = {
  length: (value: string) =>
    value.trim().length <= MAX_HOMEWORK_LENGTH || "Bài tập về nhà không quá 1000 ký tự",
};

export const UNDERSTANDING_LEVEL_VALIDATE = {
  required: (value: string) => value !== "" || "Vui lòng chọn mức tiếp thu",
};

export const TUTOR_NOTE_VALIDATE = {
  length: (value: string) =>
    value.trim().length <= MAX_TUTOR_NOTE_LENGTH || "Nhận xét không quá 1000 ký tự",
};

function optionalText(value: string): string | null {
  const trimmed = value.trim();
  return trimmed === "" ? null : trimmed;
}

export function toRecordRequest(values: RecordFormValues): RecordSessionRequest {
  return {
    taughtContent: values.taughtContent.trim(),
    homework: optionalText(values.homework),
    understandingLevel: Number(values.understandingLevel),
    tutorNote: optionalText(values.tutorNote),
  };
}

// ── Đề nghị đổi lịch (FR-20) ────────────────────────────────────────────────────────────────────

export interface RescheduleFormValues extends TimeRangeFields {
  reason: string;
}

export const REASON_VALIDATE = {
  length: (value: string) => {
    const length = value.trim().length;
    return (length >= 1 && length <= MAX_REASON_LENGTH) || "Lý do từ 1 đến 500 ký tự";
  },
};

export function toRescheduleRequest(values: RescheduleFormValues): ProposeRescheduleRequest {
  return {
    proposedStartAtUtc: toVietnamIso(values.date, values.startTime),
    proposedEndAtUtc: toVietnamIso(values.date, values.endTime),
    reason: values.reason.trim(),
  };
}

// Nút đổi lịch chỉ bật ở buổi Scheduled của lộ trình Active, trước giờ học ≥ 2 giờ, chưa có đề
// nghị Pending (SCR-TUT-08 hành vi 4)
export function canProposeReschedule(
  session: ClassSessionItem,
  roadmap: RoadmapDetail,
  now: number = Date.now()
): boolean {
  return (
    roadmap.status === "Active" &&
    session.status === "Scheduled" &&
    new Date(session.scheduledStartAtUtc).getTime() - now >= MIN_RESCHEDULE_NOTICE_MS &&
    !session.rescheduleRequests.some((request) => request.status === "Pending")
  );
}
