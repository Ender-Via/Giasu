// Quy tắc ô nhập của tab Điểm số & Tiến độ (SCR-TUT-08 [6]), cùng giới hạn và câu với validator
// backend assessments.py và progress_reports.py (FR-21, FR-22; BR-16, D35).
import { getTodayVietnamDateString } from "@/lib/datetime";
import type {
  AssessmentItem,
  AssessmentWriteRequest,
  ProgressReportCreateRequest,
} from "@/types/progress";
import type { RoadmapDetail } from "@/types/learning-roadmap";

export const MIN_TITLE_LENGTH = 2;
export const MAX_TITLE_LENGTH = 150;
export const MAX_NOTE_LENGTH = 500;
export const MAX_TUTOR_COMMENT_LENGTH = 1000;

// 0–10, tối đa 2 chữ số thập phân; nhận cả dấu phẩy kiểu Việt Nam ("8,5")
const SCORE_PATTERN = /^\d{1,2}([.,]\d{1,2})?$/;

export function parseScoreInput(raw: string): number | null {
  const value = raw.trim();
  if (!SCORE_PATTERN.test(value)) return null;
  const score = Number(value.replace(",", "."));
  return score >= 0 && score <= 10 ? score : null;
}

// Số → chuỗi điền sẵn vào ô khi sửa: 8.5 → "8,5"
function toScoreInput(score: number | null): string {
  return score === null ? "" : String(score).replace(".", ",");
}

// ── Điểm kiểm tra (FR-21) ──────────────────────────────────────────────────────────────────────

export interface AssessmentFormValues {
  title: string;
  testDate: string;
  score: string;
  targetScore: string;
  note: string;
}

export function toAssessmentForm(item: AssessmentItem | null): AssessmentFormValues {
  if (!item) return { title: "", testDate: getTodayVietnamDateString(), score: "", targetScore: "", note: "" };
  return {
    title: item.title,
    testDate: item.testDate,
    score: toScoreInput(item.score),
    targetScore: toScoreInput(item.targetScore),
    note: item.note ?? "",
  };
}

export function toAssessmentRequest(values: AssessmentFormValues): AssessmentWriteRequest {
  const target = values.targetScore.trim();
  const note = values.note.trim();
  return {
    title: values.title.trim(),
    testDate: values.testDate,
    score: parseScoreInput(values.score) ?? 0,
    targetScore: target ? parseScoreInput(target) : null,
    note: note || null,
  };
}

export const TITLE_VALIDATE = {
  length: (value: string) => {
    const length = value.trim().length;
    return (
      (length >= MIN_TITLE_LENGTH && length <= MAX_TITLE_LENGTH) ||
      `Tên bài kiểm tra phải từ ${MIN_TITLE_LENGTH} đến ${MAX_TITLE_LENGTH} ký tự`
    );
  },
};

export const SCORE_VALIDATE = {
  required: (value: string) => value.trim() !== "" || "Vui lòng nhập điểm kiểm tra",
  range: (value: string) =>
    value.trim() === "" ||
    parseScoreInput(value) !== null ||
    "Điểm phải từ 0 đến 10, tối đa 2 chữ số thập phân",
};

export const TARGET_SCORE_VALIDATE = {
  range: (value: string) =>
    value.trim() === "" ||
    parseScoreInput(value) !== null ||
    "Điểm mục tiêu phải từ 0 đến 10, tối đa 2 chữ số thập phân",
};

export const NOTE_VALIDATE = {
  length: (value: string) =>
    value.trim().length <= MAX_NOTE_LENGTH || `Nhận xét tối đa ${MAX_NOTE_LENGTH} ký tự`,
};

// Ngày kiểm tra từ ngày bắt đầu lộ trình đến hôm nay (giờ Việt Nam)
export function testDateValidate(roadmap: RoadmapDetail) {
  return {
    required: (value: string) => value !== "" || "Vui lòng chọn ngày kiểm tra",
    range: (value: string) => {
      if (value === "") return true;
      if (value < roadmap.startDate) return "Ngày kiểm tra không được trước ngày bắt đầu lộ trình";
      if (value > getTodayVietnamDateString()) return "Ngày kiểm tra không được ở tương lai";
      return true;
    },
  };
}

// ── Báo cáo tiến độ (FR-22) ────────────────────────────────────────────────────────────────────

export interface ReportFormValues {
  periodStart: string;
  periodEnd: string;
  tutorComment: string;
}

export function emptyReportForm(roadmap: RoadmapDetail): ReportFormValues {
  const today = getTodayVietnamDateString();
  return { periodStart: roadmap.startDate <= today ? roadmap.startDate : "", periodEnd: today, tutorComment: "" };
}

export function toReportRequest(values: ReportFormValues): ProgressReportCreateRequest {
  const comment = values.tutorComment.trim();
  return { periodStart: values.periodStart, periodEnd: values.periodEnd, tutorComment: comment || null };
}

// startDate ≤ periodStart ≤ periodEnd ≤ hôm nay (giờ Việt Nam)
export function periodStartValidate(roadmap: RoadmapDetail) {
  return {
    required: (value: string) => value !== "" || "Vui lòng chọn ngày bắt đầu",
    range: (value: string) => {
      if (value === "") return true;
      if (value < roadmap.startDate) return "Ngày bắt đầu không được trước ngày bắt đầu lộ trình";
      if (value > getTodayVietnamDateString()) return "Ngày bắt đầu không được ở tương lai";
      return true;
    },
  };
}

export const PERIOD_END_VALIDATE = {
  required: (value: string) => value !== "" || "Vui lòng chọn ngày kết thúc",
  order: (value: string, values: ReportFormValues) =>
    !value || !values.periodStart || value >= values.periodStart ||
    "Ngày kết thúc phải sau hoặc bằng ngày bắt đầu",
  future: (value: string) =>
    !value || value <= getTodayVietnamDateString() || "Ngày kết thúc không được ở tương lai",
};

export const TUTOR_COMMENT_VALIDATE = {
  length: (value: string) =>
    value.trim().length <= MAX_TUTOR_COMMENT_LENGTH ||
    `Nhận xét tối đa ${MAX_TUTOR_COMMENT_LENGTH} ký tự`,
};
