// Quy tắc lọc, định dạng và đồng bộ URL cho SCR-TUT-04 và SCR-TUT-05 (FR-07, FR-08, FR-34).
import type { BadgeTone } from "@/components";
import { formatMoney } from "@/lib/format";
import { PROVINCES } from "@/lib/provinces";
import {
  EDUCATION_LEVEL_LABELS,
  TEACHING_MODE_LABELS,
  type EducationLevel,
} from "@/types/catalog";
import type {
  SearchTeachingMode,
  TutorRequestSearchParams,
  TutorRequestSort,
  TutorRequestSummary,
} from "@/types/tutor-job";

export const JOBS_PAGE_SIZE = 20;
export const MAX_WARD_LENGTH = 100;
const MAX_FILTER_FEE = 2_147_483_647;

export type JobsTab = "search" | "saved";

export interface JobFilterFormValues {
  subjectId: string;
  educationLevel: EducationLevel | "";
  teachingMode: SearchTeachingMode | "";
  province: string;
  ward: string;
  feeFrom: string;
  feeTo: string;
}

export const EMPTY_JOB_FILTERS: JobFilterFormValues = {
  subjectId: "",
  educationLevel: "",
  teachingMode: "",
  province: "",
  ward: "",
  feeFrom: "",
  feeTo: "",
};

export const SEARCH_TEACHING_MODE_OPTIONS: { value: SearchTeachingMode; label: string }[] = [
  { value: "Offline", label: TEACHING_MODE_LABELS.Offline },
  { value: "Online", label: TEACHING_MODE_LABELS.Online },
];

export const SEARCH_SORT_OPTIONS: { value: TutorRequestSort; label: string }[] = [
  { value: "match", label: "Phù hợp nhất" },
  { value: "newest", label: "Mới nhất" },
];

const EDUCATION_LEVEL_MAP = new Map<string, EducationLevel>(
  (Object.keys(EDUCATION_LEVEL_LABELS) as EducationLevel[]).map((key) => [key, key])
);
const VALID_PROVINCES = new Set<string>(PROVINCES);

export function parseEducationLevel(value: string): EducationLevel | "" {
  return EDUCATION_LEVEL_MAP.get(value) ?? "";
}

export function parseSearchTeachingMode(value: string): SearchTeachingMode | "" {
  return value === "Offline" || value === "Online" ? value : "";
}

export function parseTutorRequestSort(value: string): TutorRequestSort {
  return value === "newest" ? "newest" : "match";
}

export function parseFeeFilter(value: string): number | null {
  const trimmed = value.trim();
  if (trimmed === "") return null;
  const digits = trimmed.replace(/[.\s]/g, "");
  if (!/^\d+$/.test(digits)) return Number.NaN;
  const parsed = Number(digits);
  if (!Number.isSafeInteger(parsed) || parsed < 0 || parsed > MAX_FILTER_FEE) {
    return Number.NaN;
  }
  return parsed;
}

// Kiểm tra bộ lọc phía client trước khi áp dụng (SCR-TUT-04 hành vi 2)
export function validateJobFilterValues(values: JobFilterFormValues): string | null {
  const ward = values.ward.trim();
  if (ward.length > MAX_WARD_LENGTH) {
    return "Phường/xã không quá 100 ký tự.";
  }
  if (ward !== "" && values.province === "") {
    return "Chọn tỉnh/thành trước khi lọc phường/xã.";
  }

  const feeFrom = parseFeeFilter(values.feeFrom);
  if (Number.isNaN(feeFrom)) {
    return "Học phí từ phải là số nguyên không âm.";
  }
  const feeTo = parseFeeFilter(values.feeTo);
  if (Number.isNaN(feeTo)) {
    return "Học phí đến phải là số nguyên không âm.";
  }
  if (feeFrom !== null && feeTo !== null && feeFrom > feeTo) {
    return "Học phí từ không được lớn hơn học phí đến";
  }
  return null;
}

// Đếm số tiêu chí đang lọc (trừ sắp xếp và phân trang) cho nút gập trên màn hẹp
export function countActiveFilters(values: JobFilterFormValues): number {
  return [
    values.subjectId,
    values.educationLevel,
    values.teachingMode,
    values.province,
    values.province ? values.ward.trim() : "",
    values.feeFrom.trim(),
    values.feeTo.trim(),
  ].filter(Boolean).length;
}

// Chuyển bộ lọc sang params cho API, bỏ qua tham số rỗng (SCR-TUT-04 hành vi 2)
export function buildSearchParams(
  values: JobFilterFormValues,
  sort: TutorRequestSort,
  page: number
): TutorRequestSearchParams {
  const params: TutorRequestSearchParams = {
    sort,
    page,
    pageSize: JOBS_PAGE_SIZE,
  };

  if (values.subjectId !== "") {
    const subjectId = Number(values.subjectId);
    if (Number.isInteger(subjectId) && subjectId >= 1) {
      params.subjectId = subjectId;
    }
  }
  if (values.educationLevel !== "") {
    params.educationLevel = values.educationLevel;
  }
  if (values.teachingMode !== "") {
    params.teachingMode = values.teachingMode;
  }
  if (values.province !== "") {
    params.province = values.province;
    const ward = values.ward.trim();
    if (ward !== "") {
      params.ward = ward;
    }
  }

  const feeFrom = parseFeeFilter(values.feeFrom);
  if (feeFrom !== null && !Number.isNaN(feeFrom)) {
    params.feeFrom = feeFrom;
  }
  const feeTo = parseFeeFilter(values.feeTo);
  if (feeTo !== null && !Number.isNaN(feeTo)) {
    params.feeTo = feeTo;
  }

  return params;
}

export interface ParsedJobsUrlState {
  tab: JobsTab;
  filters: JobFilterFormValues;
  sort: TutorRequestSort;
  page: number;
  savedPage: number;
}

function parsePositivePage(raw: string | null): number {
  if (!raw || !/^\d+$/.test(raw)) return 1;
  const n = Number(raw);
  return Number.isSafeInteger(n) && n >= 1 ? n : 1;
}

export function parseJobsUrlState(searchParams: URLSearchParams): ParsedJobsUrlState {
  const tab: JobsTab = searchParams.get("tab") === "saved" ? "saved" : "search";
  const rawSubject = searchParams.get("subjectId") ?? "";
  const subjectId = /^\d+$/.test(rawSubject) && Number(rawSubject) >= 1 ? rawSubject : "";

  const educationLevel = parseEducationLevel(searchParams.get("educationLevel") ?? "");
  const teachingMode = parseSearchTeachingMode(searchParams.get("teachingMode") ?? "");

  const rawProvince = searchParams.get("province") ?? "";
  const province = VALID_PROVINCES.has(rawProvince) ? rawProvince : "";
  const rawWard = searchParams.get("ward") ?? "";
  const ward = province && rawWard.trim().length <= MAX_WARD_LENGTH ? rawWard.trim() : "";

  const rawFeeFrom = searchParams.get("feeFrom") ?? "";
  const parsedFeeFrom = parseFeeFilter(rawFeeFrom);
  const feeFrom = parsedFeeFrom !== null && !Number.isNaN(parsedFeeFrom) ? String(parsedFeeFrom) : "";

  const rawFeeTo = searchParams.get("feeTo") ?? "";
  const parsedFeeTo = parseFeeFilter(rawFeeTo);
  const feeTo = parsedFeeTo !== null && !Number.isNaN(parsedFeeTo) ? String(parsedFeeTo) : "";

  const filters: JobFilterFormValues =
    feeFrom && feeTo && Number(feeFrom) > Number(feeTo)
      ? { subjectId, educationLevel, teachingMode, province, ward, feeFrom: "", feeTo: "" }
      : { subjectId, educationLevel, teachingMode, province, ward, feeFrom, feeTo };

  const sort = parseTutorRequestSort(searchParams.get("sort") ?? "");
  const page = parsePositivePage(searchParams.get("page"));
  const savedPage = parsePositivePage(searchParams.get("savedPage"));

  return { tab, filters, sort, page, savedPage };
}

export function serializeJobsUrlState(state: ParsedJobsUrlState): string {
  const params = new URLSearchParams();
  if (state.tab === "saved") {
    params.set("tab", "saved");
  }
  if (state.filters.subjectId) params.set("subjectId", state.filters.subjectId);
  if (state.filters.educationLevel) params.set("educationLevel", state.filters.educationLevel);
  if (state.filters.teachingMode) params.set("teachingMode", state.filters.teachingMode);
  if (state.filters.province) {
    params.set("province", state.filters.province);
    if (state.filters.ward.trim()) {
      params.set("ward", state.filters.ward.trim());
    }
  }
  if (state.filters.feeFrom.trim()) {
    const feeFrom = parseFeeFilter(state.filters.feeFrom);
    if (feeFrom !== null && !Number.isNaN(feeFrom)) params.set("feeFrom", String(feeFrom));
  }
  if (state.filters.feeTo.trim()) {
    const feeTo = parseFeeFilter(state.filters.feeTo);
    if (feeTo !== null && !Number.isNaN(feeTo)) params.set("feeTo", String(feeTo));
  }
  if (state.sort !== "match") params.set("sort", state.sort);
  if (state.page > 1) params.set("page", String(state.page));
  if (state.savedPage > 1) params.set("savedPage", String(state.savedPage));

  const queryString = params.toString();
  return queryString ? `/tutor/jobs?${queryString}` : "/tutor/jobs";
}

// Tông điểm phù hợp theo SCR-TUT-04 hành vi 5: >= 70 positive, 40-69 info, < 40 neutral
export function getMatchingScoreTone(score: number): BadgeTone {
  if (score >= 70) return "positive";
  if (score >= 40) return "info";
  return "neutral";
}

// Tin chỉ dạy Online hiển thị "Trực tuyến"; còn lại kèm tỉnh/thành — phường/xã (SCR-TUT-04 [5])
export function formatJobArea(
  job: Pick<TutorRequestSummary, "teachingMode" | "province" | "ward">
): string {
  const modeLabel = TEACHING_MODE_LABELS[job.teachingMode];
  if (job.teachingMode === "Online") {
    return modeLabel;
  }
  const location = [job.province, job.ward].filter(Boolean).join(" — ");
  return location ? `${modeLabel} · ${location}` : modeLabel;
}

export function formatFeeRange(minFee: number, maxFee: number): string {
  if (minFee === maxFee) {
    return `${formatMoney(minFee)}/buổi`;
  }
  return `${formatMoney(minFee)} – ${formatMoney(maxFee)}/buổi`;
}
