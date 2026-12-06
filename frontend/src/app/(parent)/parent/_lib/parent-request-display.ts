import type { BadgeTone } from "@/components";
import { EDUCATION_LEVEL_LABELS } from "@/types/catalog";

import type { ParentRequest, RequestStatus } from "./parent-requests-api";

export const REQUEST_STATUS: Record<RequestStatus, { label: string; tone: BadgeTone }> = {
  PendingReview: { label: "Chờ duyệt", tone: "warning" },
  Recruiting: { label: "Đang tuyển", tone: "positive" },
  Rejected: { label: "Bị từ chối", tone: "danger" },
  Hired: { label: "Đã tuyển", tone: "info" },
  Closed: { label: "Đã đóng", tone: "neutral" },
};

export const PRIMARY_LINK =
  "inline-flex min-h-11 items-center justify-center rounded-full bg-primary px-4 py-2 text-sm font-semibold text-on-primary hover:bg-primary/90 focus-visible:outline-2 focus-visible:outline-primary";

export const ACTION_LINK =
  "inline-flex min-h-11 items-center justify-center rounded-full border border-slate-300 px-4 py-2 text-sm font-semibold text-on-surface hover:bg-surface-container-low focus-visible:outline-2 focus-visible:outline-primary";

export function requestHeading(request: ParentRequest) {
  return request.subjectName + " · " + EDUCATION_LEVEL_LABELS[request.educationLevel];
}
