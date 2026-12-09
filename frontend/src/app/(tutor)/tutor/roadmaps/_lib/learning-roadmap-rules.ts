// Quy tắc ô nhập của form lộ trình (SCR-TUT-07 [6], SCR-TUT-08 [4]), cùng giới hạn với validator
// backend learning_roadmaps.py (FR-16, FR-17; BR-12).
import { EDUCATION_LEVEL_LABELS } from "@/types/catalog";
import type { ApplicationListItem } from "@/types/tutor-application";
import type {
  RoadmapDetail,
  RoadmapStatus,
  RoadmapWriteRequest,
} from "@/types/learning-roadmap";

export const ROADMAPS_PAGE_SIZE = 20;
export const MAX_SCHEDULE_SLOTS = 7;
export const MAX_PLAN_ITEMS = 52;
export const MAX_GOAL_LENGTH = 1000;
export const MAX_SCHEDULE_NOTE_LENGTH = 500;
export const MAX_PLAN_CONTENT_LENGTH = 1000;
const MIN_FEE = 50_000;
const MAX_FEE = 2_000_000;
const FEE_STEP = 1_000;

const ROADMAP_STATUSES: RoadmapStatus[] = ["Draft", "PendingParent", "Active", "Ended"];

export function parseRoadmapStatus(raw: string): RoadmapStatus | "" {
  return ROADMAP_STATUSES.find((status) => status === raw) ?? "";
}

// Ô số giữ dạng chuỗi để ô trống không thành 0
export interface ScheduleSlotFields {
  dayOfWeek: string;
  startTime: string;
  endTime: string;
}

export interface PlanItemFields {
  weekNumber: string;
  plannedSessions: string;
  plannedContent: string;
}

// applicationId chỉ dùng khi tạo; khi sửa giữ phiếu của lộ trình và không gửi lên
export interface RoadmapFormValues {
  applicationId: string;
  goal: string;
  scheduleSlots: ScheduleSlotFields[];
  scheduleNote: string;
  feePerSession: string;
  startDate: string;
  endDate: string;
  planItems: PlanItemFields[];
}

export const EMPTY_SCHEDULE_SLOT: ScheduleSlotFields = { dayOfWeek: "", startTime: "", endTime: "" };

export function emptyPlanItem(weekNumber: number): PlanItemFields {
  return { weekNumber: String(weekNumber), plannedSessions: "", plannedContent: "" };
}

export function emptyRoadmapForm(applicationId: string): RoadmapFormValues {
  return {
    applicationId,
    goal: "",
    scheduleSlots: [{ ...EMPTY_SCHEDULE_SLOT }],
    scheduleNote: "",
    feePerSession: "",
    startDate: "",
    endDate: "",
    planItems: [emptyPlanItem(1)],
  };
}

// Giá trị form từ lộ trình đã lưu (SCR-TUT-08, sửa khi Draft)
export function roadmapToFormValues(roadmap: RoadmapDetail): RoadmapFormValues {
  return {
    applicationId: roadmap.applicationId,
    goal: roadmap.goal,
    scheduleSlots: roadmap.scheduleSlots.map((slot) => ({
      dayOfWeek: String(slot.dayOfWeek),
      startTime: slot.startTime,
      endTime: slot.endTime,
    })),
    scheduleNote: roadmap.scheduleNote ?? "",
    feePerSession: String(roadmap.feePerSession),
    startDate: roadmap.startDate,
    endDate: roadmap.endDate ?? "",
    planItems: [...roadmap.planItems]
      .sort((a, b) => a.weekNumber - b.weekNumber)
      .map((item) => ({
        weekNumber: String(item.weekNumber),
        plannedSessions: String(item.plannedSessions),
        plannedContent: item.plannedContent,
      })),
  };
}

// Học phí cho phép dấu chấm, khoảng trắng ngăn hàng nghìn: "150.000"
export function parseFee(value: string): number | null {
  const digits = value.replace(/[.\s]/g, "");
  if (!/^\d+$/.test(digits)) return null;
  return Number(digits);
}

// Số tuần, số buổi: chỉ chữ số, không nhận "1.5"; "01" và "1" cùng là 1. Dùng chung cho kiểm tra,
// so trùng và tạo payload để form khớp với validator backend.
export function parseWholeNumber(value: string): number | null {
  const trimmed = value.trim();
  if (!/^\d+$/.test(trimmed)) return null;
  return Number(trimmed);
}

export function toRoadmapWriteRequest(values: RoadmapFormValues): RoadmapWriteRequest {
  const note = values.scheduleNote.trim();
  return {
    goal: values.goal.trim(),
    scheduleSlots: values.scheduleSlots.map((slot) => ({
      dayOfWeek: Number(slot.dayOfWeek),
      startTime: slot.startTime,
      endTime: slot.endTime,
    })),
    scheduleNote: note === "" ? null : note,
    feePerSession: parseFee(values.feePerSession) ?? 0,
    startDate: values.startDate,
    endDate: values.endDate === "" ? null : values.endDate,
    planItems: values.planItems.map((item) => ({
      weekNumber: parseWholeNumber(item.weekNumber) ?? 0,
      plannedSessions: parseWholeNumber(item.plannedSessions) ?? 0,
      plannedContent: item.plannedContent.trim(),
    })),
  };
}

// ── Câu thông báo phía client (SCR-TUT-07 hành vi 1) ──────────────────────────────────────────

export const APPLICATION_VALIDATE = {
  required: (value: string) => value !== "" || "Vui lòng chọn phiếu nhận dạy",
};

export const GOAL_VALIDATE = {
  length: (value: string) => {
    const length = value.trim().length;
    return (length >= 10 && length <= MAX_GOAL_LENGTH) || "Mục tiêu từ 10 đến 1000 ký tự";
  },
};

export const SCHEDULE_SLOTS_VALIDATE = (slots: ScheduleSlotFields[]) =>
  slots.length >= 1 || "Cần ít nhất một khung lịch học";

export const DAY_OF_WEEK_VALIDATE = {
  required: (value: string) => value !== "" || "Vui lòng chọn thứ",
};

export const START_TIME_VALIDATE = {
  required: (value: string) => value !== "" || "Vui lòng nhập giờ bắt đầu",
};

// Kiểm giờ kết thúc sau giờ bắt đầu và không chồng với khung khác cùng ngày
export function endTimeValidate(index: number) {
  return {
    required: (value: string) => value !== "" || "Vui lòng nhập giờ kết thúc",
    order: (value: string, values: RoadmapFormValues) => {
      const slot = values.scheduleSlots[index];
      if (!slot?.startTime) return true;
      return value > slot.startTime || "Giờ kết thúc phải sau giờ bắt đầu";
    },
    overlap: (_value: string, values: RoadmapFormValues) => {
      const slot = values.scheduleSlots[index];
      if (!slot?.dayOfWeek || !slot.startTime || !slot.endTime) return true;
      const overlaps = values.scheduleSlots.some(
        (other, otherIndex) =>
          otherIndex !== index &&
          other.dayOfWeek === slot.dayOfWeek &&
          other.startTime !== "" &&
          other.endTime !== "" &&
          other.startTime < slot.endTime &&
          slot.startTime < other.endTime
      );
      return !overlaps || "Các khung lịch cùng ngày không được chồng nhau";
    },
  };
}

export const SCHEDULE_NOTE_VALIDATE = {
  length: (value: string) =>
    value.trim().length <= MAX_SCHEDULE_NOTE_LENGTH || "Ghi chú lịch không quá 500 ký tự",
};

export const FEE_VALIDATE = {
  range: (value: string) => {
    const fee = parseFee(value);
    return (
      (fee !== null && fee >= MIN_FEE && fee <= MAX_FEE && fee % FEE_STEP === 0) ||
      "Học phí từ 50.000 đến 2.000.000 đồng, bội số của 1.000"
    );
  },
};

export const START_DATE_VALIDATE = {
  required: (value: string) => value !== "" || "Vui lòng chọn ngày bắt đầu",
};

export const END_DATE_VALIDATE = {
  order: (value: string, values: RoadmapFormValues) =>
    value === "" ||
    values.startDate === "" ||
    value >= values.startDate ||
    "Ngày kết thúc phải từ ngày bắt đầu trở đi",
};

export const PLAN_ITEMS_VALIDATE = (items: PlanItemFields[]) =>
  items.length >= 1 || "Cần ít nhất một mục kế hoạch tuần";

export function weekNumberValidate(index: number) {
  return {
    range: (value: string, values: RoadmapFormValues) => {
      const week = parseWholeNumber(value);
      const duplicated =
        week !== null &&
        values.planItems.some(
          (item, otherIndex) => otherIndex !== index && parseWholeNumber(item.weekNumber) === week
        );
      return (
        (week !== null && week >= 1 && week <= MAX_PLAN_ITEMS && !duplicated) ||
        "Số tuần từ 1 đến 52 và không được trùng"
      );
    },
  };
}

export const PLANNED_SESSIONS_VALIDATE = {
  range: (value: string) => {
    const sessions = parseWholeNumber(value);
    return (sessions !== null && sessions >= 1 && sessions <= 7) || "Số buổi mỗi tuần từ 1 đến 7";
  },
};

export const PLAN_CONTENT_VALIDATE = {
  length: (value: string) => {
    const length = value.trim().length;
    return (length >= 1 && length <= MAX_PLAN_CONTENT_LENGTH) || "Nội dung tuần từ 1 đến 1000 ký tự";
  },
};

// Số tuần kế tiếp khi bấm "+ Thêm tuần": lớn nhất hiện có + 1, tối đa 52
export function nextWeekNumber(items: PlanItemFields[]): number {
  const weeks = items.map((item) => parseWholeNumber(item.weekNumber) ?? 0);
  return Math.min(MAX_PLAN_ITEMS, Math.max(0, ...weeks) + 1);
}

// Nhãn một phiếu Hired ở ô chọn và dải nhắc: "Toán · THPT (Lớp 11)"
export function hiredApplicationLabel(application: ApplicationListItem): string {
  const { request } = application;
  return `${request.subjectName} · ${EDUCATION_LEVEL_LABELS[request.educationLevel]} (Lớp ${request.studentGradeLevel})`;
}
