// Quy tắc ô nhập đánh giá và phản hồi, cùng giới hạn với backend app/schemas/reviews.py (FR-27, D29)
import { MAX_STARS } from "@/types/review";

export const REVIEW_COMMENT_MAX_LENGTH = 1000;
export const REVIEW_REPLY_MAX_LENGTH = 1000;

export const starsRules = {
  validate: (value: number | null) =>
    (value !== null && Number.isInteger(value) && value >= 1 && value <= MAX_STARS) ||
    "Vui lòng chọn số sao",
};

// Nhận xét không bắt buộc; chuỗi chỉ có khoảng trắng gửi đi là null (ui-screens.md §4.3)
export const commentRules = {
  validate: (value: string) =>
    value.trim().length <= REVIEW_COMMENT_MAX_LENGTH || "Nhận xét không quá 1000 ký tự",
};

export const replyRules = {
  validate: (value: string) => {
    const length = value.trim().length;
    return (length >= 1 && length <= REVIEW_REPLY_MAX_LENGTH) || "Phản hồi từ 1 đến 1000 ký tự";
  },
};
