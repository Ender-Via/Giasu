"use client";

import { Suspense, useCallback, useState } from "react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import {
  ApiErrorAlert,
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorAlert,
  Icons,
  LoadingSpinner,
  NoticeBanner,
  RoadmapReviews,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { getTodayVietnamDateString } from "@/lib/datetime";
import { useNotice } from "@/lib/use-notice";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import { EditRoadmapForm } from "../_components/EditRoadmapForm";
import { RoadmapHeader } from "../_components/RoadmapHeader";
import { RoadmapPlanView } from "../_components/RoadmapPlanView";
import { SessionsTab } from "../_components/SessionsTab";
import { useRoadmapDetail, useSubmitRoadmap } from "../_lib/learning-roadmaps-api";

type DetailTab = "plan" | "sessions" | "progress";

const TABS: { value: DetailTab; label: string }[] = [
  { value: "plan", label: "Lộ trình & Kế hoạch" },
  { value: "sessions", label: "Buổi học & Đổi lịch" },
  { value: "progress", label: "Điểm số & Tiến độ" },
];

function parseTab(raw: string | null): DetailTab {
  return TABS.find((tab) => tab.value === raw)?.value ?? "plan";
}

// SCR-TUT-08 — Chi tiết lộ trình (FR-15 – FR-18, FR-20). useSearchParams cần Suspense để dựng tĩnh.
export default function TutorRoadmapDetailPage() {
  return (
    <Suspense fallback={<LoadingSpinner label="Đang tải lộ trình học..." />}>
      <TutorRoadmapDetailContent />
    </Suspense>
  );
}

function TutorRoadmapDetailContent() {
  const params = useParams<{ id: string }>();
  const roadmapId = params.id;
  const router = useRouter();
  const searchParams = useSearchParams();
  const tab = parseTab(searchParams.get("tab"));

  const { data: roadmap, isPending, error, refetch, isError, isFetching } =
    useRoadmapDetail(roadmapId);

  const backLink = (
    <Link
      href="/tutor/roadmaps"
      className="inline-flex items-center gap-1 text-sm font-semibold text-primary hover:underline"
    >
      <Icons.ChevronLeft /> Lộ trình và buổi học
    </Link>
  );

  if (isPending) {
    return (
      <div className="py-8 space-y-4">
        {backLink}
        <LoadingSpinner label="Đang tải lộ trình học..." />
      </div>
    );
  }

  if (!roadmap) {
    const apiError = toApiError(error);
    return (
      <div className="py-8 space-y-4">
        {backLink}
        {apiError.status === 404 ? (
          <EmptyState
            title="Không tìm thấy lộ trình."
            message="Lộ trình không tồn tại hoặc không thuộc về bạn."
            actionText="Về danh sách lộ trình"
            onAction={() => router.push("/tutor/roadmaps")}
          />
        ) : (
          <ErrorAlert
            title="Không tải được lộ trình"
            message={apiError.message}
            onRetry={() => void refetch()}
          />
        )}
      </div>
    );
  }

  return (
    <div className="py-8 space-y-4 sm:space-y-6">
      {backLink}
      {isError && !isFetching ? (
        <ErrorAlert
          title="Không làm mới được lộ trình"
          message={toApiError(error).message}
          onRetry={() => void refetch()}
        />
      ) : null}
      <RoadmapDetailBody key={roadmap.id} roadmap={roadmap} tab={tab} />
    </div>
  );
}

function RoadmapDetailBody({ roadmap, tab }: { roadmap: RoadmapDetail; tab: DetailTab }) {
  const router = useRouter();
  const { notice, showSuccess, showError, clear } = useNotice();
  const submitMutation = useSubmitRoadmap(roadmap.id);
  const [isFormDirty, setIsFormDirty] = useState(false);
  const [isSubmitConfirmOpen, setIsSubmitConfirmOpen] = useState(false);
  const handleDirtyChange = useCallback((dirty: boolean) => setIsFormDirty(dirty), []);

  const isDraft = roadmap.status === "Draft";

  function changeTab(next: DetailTab) {
    const url = next === "plan" ? `/tutor/roadmaps/${roadmap.id}` : `/tutor/roadmaps/${roadmap.id}?tab=${next}`;
    router.replace(url, { scroll: false });
  }

  // SCR-TUT-08 hành vi 1: lưu trước rồi mới gửi; ngày bắt đầu không được ở quá khứ (giờ VN)
  function openSubmit() {
    clear();
    if (isFormDirty) {
      showError("Bạn có thay đổi chưa lưu. Hãy lưu thay đổi trước khi gửi phụ huynh duyệt.");
      return;
    }
    if (roadmap.startDate < getTodayVietnamDateString()) {
      showError("Ngày bắt đầu phải từ hôm nay trở đi");
      return;
    }
    submitMutation.reset();
    setIsSubmitConfirmOpen(true);
  }

  function confirmSubmit() {
    submitMutation.mutate(undefined, {
      onSuccess: () => {
        setIsSubmitConfirmOpen(false);
        showSuccess("Đã gửi lộ trình cho phụ huynh.");
      },
    });
  }

  return (
    <>
      {/* [1] Đầu trang, liên hệ và nút hành động */}
      <RoadmapHeader
        roadmap={roadmap}
        action={
          isDraft ? (
            <Button variant="primary" onClick={openSubmit} className="min-h-11 sm:min-h-0">
              Gửi phụ huynh duyệt
            </Button>
          ) : null
        }
      />

      {/* [2] Góp ý của phụ huynh khi lộ trình bị trả về sửa */}
      {isDraft && roadmap.parentFeedback?.trim() ? (
        <div
          role="note"
          className="rounded-2xl border border-amber-200 bg-amber-100/60 p-4 flex items-start gap-3 text-sm text-amber-900"
        >
          <span className="text-amber-700 shrink-0 mt-0.5" aria-hidden="true">
            <Icons.Alert />
          </span>
          <p className="min-w-0 flex-1 whitespace-pre-wrap break-words">
            <span className="font-semibold">Góp ý của phụ huynh: </span>
            {roadmap.parentFeedback}
          </p>
        </div>
      ) : null}

      {/* [7] Đánh giá hai chiều (S10-06), chỉ hiện khi Active hoặc Ended */}
      <RoadmapReviews
        roadmapId={roadmap.id}
        applicationId={roadmap.applicationId}
        status={roadmap.status}
        counterpartLabel="phụ huynh"
        reportPath="/tutor/reports/new"
        onSuccess={showSuccess}
      />

      {notice ? <NoticeBanner message={notice.message} role={notice.role} onClose={clear} /> : null}

      {/* [3] Thanh tab */}
      <div role="group" aria-label="Phần của lộ trình" className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {TABS.map((item) => {
          const active = item.value === tab;
          return (
            <button
              key={item.value}
              type="button"
              aria-pressed={active}
              onClick={() => changeTab(item.value)}
              className={`min-h-11 sm:min-h-0 rounded-full px-4 py-2 text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                active
                  ? "bg-primary text-on-primary"
                  : "border border-slate-300 bg-surface-container-lowest text-on-surface hover:bg-surface-container-low"
              }`}
            >
              {item.label}
            </button>
          );
        })}
      </div>

      {/* [4] Lộ trình & Kế hoạch. Form nháp luôn được giữ trên trang (chỉ ẩn khi sang tab khác)
          để thay đổi chưa lưu không mất khi đổi tab; hộp thoại rời trang của form vẫn hiện ở mọi tab. */}
      {isDraft ? (
        <EditRoadmapForm
          roadmap={roadmap}
          hidden={tab !== "plan"}
          onDirtyChange={handleDirtyChange}
          onSaved={() => showSuccess("Đã lưu thay đổi lộ trình.")}
        />
      ) : null}
      {tab === "plan" && !isDraft ? <RoadmapPlanView roadmap={roadmap} onError={showError} /> : null}

      {/* [5] Buổi học & Đổi lịch (S08-04) */}
      {tab === "sessions" ? <SessionsTab roadmap={roadmap} onSuccess={showSuccess} /> : null}

      {/* [6] Điểm số & Tiến độ: làm ở S09-04 */}
      {tab === "progress" ? (
        <div className="space-y-3">
          {roadmap.status !== "Active" ? (
            <div
              role="note"
              className="rounded-2xl border border-slate-200 bg-surface-container-low p-4 text-sm text-on-surface-variant"
            >
              Lộ trình cần được phụ huynh đồng ý trước khi nhập điểm hoặc tạo báo cáo tiến độ.
            </div>
          ) : null}
          <EmptyState
            title="Chưa có bài kiểm tra nào."
            message="Phần này sẽ có trong bản cập nhật tiếp theo."
          />
        </div>
      ) : null}

      <ConfirmDialog
        isOpen={isSubmitConfirmOpen}
        onClose={() => setIsSubmitConfirmOpen(false)}
        onConfirm={confirmSubmit}
        isLoading={submitMutation.isPending}
        title="Gửi lộ trình cho phụ huynh?"
        confirmText="Gửi duyệt"
        message={
          <div className="space-y-3 text-left">
            <p>
              Gửi lộ trình học cho phụ huynh duyệt? Trong lúc chờ duyệt bạn không sửa được nội dung.
            </p>
            {submitMutation.isError ? <ApiErrorAlert error={submitMutation.error} /> : null}
          </div>
        }
      />

    </>
  );
}
