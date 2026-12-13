export interface ReputationSummary {
  score: number | null;
  averageStars: number | null;
  reviewCount: number;
}

export const REPUTATION_FLAG_KIND_LABELS = {
  LowRating: "Nhiều đánh giá 1 sao",
  FraudReport: "Bị báo cáo lừa đảo",
} as const;

export type ReputationFlagKind = keyof typeof REPUTATION_FLAG_KIND_LABELS;
export type ReputationFlagStatus = "Open" | "Handled";

export interface ReputationFlagItem {
  id: string;
  kind: ReputationFlagKind;
  reason: string;
  tutor: {
    userId: string;
    fullName: string;
    reputationScore: number | null;
    reviewCount: number;
    oneStarCount: number;
  };
  reportId: string | null;
  createdAtUtc: string;
  handledAtUtc: string | null;
  handledByName: string | null;
  handlingNote: string | null;
}

export interface FlagReview {
  id: string;
  stars: number;
  comment: string | null;
  reply: string | null;
  repliedAtUtc: string | null;
  createdAtUtc: string;
  reviewerName: string;
}

export interface ReputationFlagPage<T> {
  items: T[];
  totalCount: number;
  page: number;
  pageSize: number;
}
