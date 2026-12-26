// Kiểu phản chiếu DTO module REVIEW (FR-27, FR-28) — backend app/schemas/reviews.py

// Điểm uy tín tổng hợp (FR-28, D30). score null = chưa tính; averageStars null khi chưa có đánh giá
export interface ReputationSummary {
  score: number | null;
  averageStars: number | null;
  reviewCount: number;
}

// GET /api/reputation/me — chỉ số uy tín của tài khoản đang đăng nhập (FR-28).
export interface MyReputationResponse extends ReputationSummary {
  completedSessions: number;
  cancelledSessions: number;
  resolvedViolations: number;
  calculatedAtUtc: string | null;
}

export interface ReviewResponse {
  id: string;
  stars: number;
  comment: string | null;
  reply: string | null;
  repliedAtUtc: string | null;
  createdAtUtc: string;
  reviewerName: string;
}

// GET /api/learning-roadmaps/{id}/reviews
export interface RoadmapReviewsResponse {
  canReview: boolean;
  myReview: ReviewResponse | null;
  receivedReview: ReviewResponse | null;
}

// POST /api/learning-roadmaps/{id}/reviews — người được đánh giá do server đặt (AC-REVIEW-01)
export interface CreateReviewRequest {
  stars: number;
  comment: string | null;
}

// POST /api/reviews/{id}/reply
export interface ReplyReviewRequest {
  reply: string;
}

export const MAX_STARS = 5;

// Nhãn dưới ô chọn sao (ui-screens.md SCR-TUT-08 hành vi 6)
export const STAR_LABELS: Record<number, string> = {
  1: "Rất không hài lòng",
  2: "Không hài lòng",
  3: "Bình thường",
  4: "Hài lòng",
  5: "Rất hài lòng",
};
