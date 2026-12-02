// Kiểu phản chiếu DTO tìm kiếm và lưu tin tìm gia sư của backend (FR-07, FR-08, FR-34).
import type { EducationLevel, TeachingMode } from "./catalog";

export type TutorRequestSort = "match" | "newest";
export type SearchTeachingMode = Extract<TeachingMode, "Offline" | "Online">;

export interface TutorRequestSummary {
  id: string;
  title: string | null;
  subjectName: string;
  studentGradeLevel: number;
  educationLevel: EducationLevel;
  teachingMode: TeachingMode;
  province: string | null;
  ward: string | null;
  sessionsPerWeek: number;
  minFee: number;
  maxFee: number;
  requirements: string;
  approvedAtUtc: string | null;
}

export interface MatchingBreakdown {
  subject: number;
  area: number;
  fee: number;
}

// GET /api/tutor-requests/{id} cho vai trò Gia sư
export interface TutorRequestPublicResponse extends TutorRequestSummary {
  hasOpenApplication: boolean;
  isSaved: boolean;
  matchingScore: number | null;
  matchingBreakdown: MatchingBreakdown | null;
  scoringProfileId: string | null;
}

export interface SearchItem extends TutorRequestSummary {
  isSaved: boolean;
  hasOpenApplication: boolean;
  matchingScore: number | null;
}

// GET /api/tutor-requests/search
export interface SearchPage {
  page: number;
  pageSize: number;
  totalCount: number;
  items: SearchItem[];
  scoringProfileId: string | null;
}

export interface SavedRequestItem extends TutorRequestSummary {
  isSaved: boolean;
  hasOpenApplication: boolean;
  savedAtUtc: string;
  isAvailable: boolean;
}

// GET /api/saved-tutor-requests
export interface SavedRequestPage {
  page: number;
  pageSize: number;
  totalCount: number;
  items: SavedRequestItem[];
}

export interface TutorRequestSearchParams {
  subjectId?: number;
  educationLevel?: EducationLevel;
  teachingMode?: SearchTeachingMode;
  province?: string;
  ward?: string;
  feeFrom?: number;
  feeTo?: number;
  sort?: TutorRequestSort;
  page?: number;
  pageSize?: number;
}
