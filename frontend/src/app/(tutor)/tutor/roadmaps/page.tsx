"use client";

import { Suspense, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Button,
  EmptyState,
  ErrorAlert,
  Icons,
  LoadingSpinner,
  Pagination,
} from "@/components";
import { toApiError } from "@/lib/axios";
import {
  ROADMAP_STATUS_LABELS,
  type RoadmapQueryParams,
  type RoadmapStatus,
} from "@/types/learning-roadmap";
import { CreateRoadmapModal } from "./_components/CreateRoadmapModal";
import { RoadmapCard } from "./_components/RoadmapCard";
import {
  ROADMAPS_PAGE_SIZE,
  hiredApplicationLabel,
  parseRoadmapStatus,
} from "./_lib/learning-roadmap-rules";
import { useHiredApplications, useMyRoadmaps } from "./_lib/learning-roadmaps-api";

const STATUS_TABS: { value: RoadmapStatus | ""; label: string }[] = [
  { value: "", label: "Tất cả" },
  ...(Object.entries(ROADMAP_STATUS_LABELS) as [RoadmapStatus, string][]).map(
    ([value, label]) => ({ value, label })
  ),
];

function parsePage(raw: string | null): number {
  if (!raw || !/^\d+$/.test(raw)) return 1;
  const n = Number(raw);
  return Number.isSafeInteger(n) && n >= 1 ? n : 1;
}

function serializeRoadmapsUrl(status: RoadmapStatus | "", page: number): string {
  const params = new URLSearchParams();
  if (status) params.set("status", status);
  if (page > 1) params.set("page", String(page));
  const queryString = params.toString();
  return queryString ? `/tutor/roadmaps?${queryString}` : "/tutor/roadmaps";
}

// SCR-TUT-07 — Lộ trình và buổi học (FR-15, FR-16, FR-17). useSearchParams cần Suspense để dựng tĩnh.
export default function TutorRoadmapsPage() {
  return (
    <Suspense fallback={<LoadingSpinner label="Đang tải lộ trình học..." />}>
      <TutorRoadmapsContent />
    </Suspense>
  );
}

function TutorRoadmapsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const statusFilter = parseRoadmapStatus(searchParams.get("status") ?? "");
  const page = parsePage(searchParams.get("page"));
  const linkedApplicationId = searchParams.get("applicationId");

  const queryParams = useMemo<RoadmapQueryParams>(() => {
    const next: RoadmapQueryParams = { page, pageSize: ROADMAPS_PAGE_SIZE };
    if (statusFilter) next.status = statusFilter;
    return next;
  }, [statusFilter, page]);

  const { data, isPending, isError, isFetching, error, refetch } = useMyRoadmaps(queryParams);
  const hiredQuery = useHiredApplications();

  // Phiếu Hired chưa lập lộ trình (BR-11: mỗi phiếu một lộ trình)
  const pendingApplications = useMemo(
    () => (hiredQuery.data?.items ?? []).filter((application) => application.roadmapId === null),
    [hiredQuery.data]
  );
  const hasHired = (hiredQuery.data?.items.length ?? 0) > 0;
  const canCreate = pendingApplications.length > 0;

  // Hộp thoại mở bằng nút hoặc bằng ?applicationId= từ SCR-TUT-06. Phiếu từ URL chỉ dùng để mở
  // hộp thoại một lần; sau đó hộp thoại giữ mở đến khi người dùng đóng, để khi lưu bị 409 và danh
  // sách phiếu làm mới (phiếu không còn chờ lập) thì thông báo lỗi vẫn hiện.
  const [openApplicationId, setOpenApplicationId] = useState<string | null>(null);
  const [adoptedLinkId, setAdoptedLinkId] = useState<string | null>(null);
  const linkedIsPending =
    linkedApplicationId !== null &&
    pendingApplications.some((application) => application.id === linkedApplicationId);
  if (linkedIsPending && adoptedLinkId !== linkedApplicationId) {
    setAdoptedLinkId(linkedApplicationId);
    setOpenApplicationId(linkedApplicationId);
  }
  const isCreateOpen = openApplicationId !== null;
  const initialApplicationId = openApplicationId ?? "";

  function closeCreate() {
    setOpenApplicationId(null);
    if (linkedApplicationId !== null) {
      router.replace(serializeRoadmapsUrl(statusFilter, page), { scroll: false });
    }
  }

  function handleCreated(roadmapId: string) {
    setOpenApplicationId(null);
    router.push(`/tutor/roadmaps/${roadmapId}`);
  }

  function handleStatusChange(nextStatus: RoadmapStatus | "") {
    router.replace(serializeRoadmapsUrl(nextStatus, 1), { scroll: false });
  }

  function handlePageChange(nextPage: number) {
    router.replace(serializeRoadmapsUrl(statusFilter, nextPage), { scroll: false });
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.totalCount / ROADMAPS_PAGE_SIZE)) : 1;
  const displayPage = Math.min(page, totalPages);
  const firstPending = pendingApplications[0];

  return (
    <div className="py-8 space-y-4 sm:space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1">
          <h1 className="text-2xl font-bold text-on-surface">Lộ trình và buổi học</h1>
          <p className="text-sm text-on-surface-variant">
            Quản lý lộ trình đã lập, buổi học và tiến độ cho từng học sinh đã nhận dạy.
          </p>
        </div>

        {/* [1] Nút tạo lộ trình: khóa khi không còn phiếu Hired nào chưa có lộ trình */}
        <div className="flex flex-col items-start gap-1 sm:items-end">
          <Button
            variant="primary"
            disabled={!canCreate}
            onClick={() => setOpenApplicationId("")}
            className="min-h-11 sm:min-h-0"
          >
            + Tạo lộ trình
          </Button>
          {!canCreate && !hiredQuery.isPending ? (
            <span className="text-xs text-on-surface-variant">
              Chưa có phiếu nhận dạy nào cần lập lộ trình.
            </span>
          ) : null}
        </div>
      </div>

      {/* [2] Dải nhắc phiếu Hired chưa lập lộ trình */}
      {firstPending ? (
        <div
          role="status"
          className="rounded-2xl border border-primary/20 bg-primary-fixed/30 p-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between"
        >
          <div className="flex items-start gap-3">
            <span className="text-primary shrink-0 mt-0.5" aria-hidden="true">
              <Icons.Info />
            </span>
            <p className="text-sm text-on-surface">
              Bạn có {pendingApplications.length} phiếu đã nhận dạy chưa lập lộ trình:{" "}
              <span className="font-semibold">
                {pendingApplications.map(hiredApplicationLabel).join("; ")}
              </span>
              .
            </p>
          </div>
          <Button
            variant="outline"
            onClick={() => setOpenApplicationId(firstPending.id)}
            className="min-h-11 sm:min-h-0 shrink-0"
          >
            Lập ngay →
          </Button>
        </div>
      ) : null}

      {/* [3] Tab trạng thái */}
      <div role="group" aria-label="Lọc theo trạng thái" className="flex flex-wrap gap-2">
        {STATUS_TABS.map((tab) => {
          const active = tab.value === statusFilter;
          return (
            <button
              key={tab.value || "all"}
              type="button"
              aria-pressed={active}
              onClick={() => handleStatusChange(tab.value)}
              className={`min-h-11 sm:min-h-0 rounded-full px-4 py-2 text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                active
                  ? "bg-primary text-on-primary"
                  : "border border-slate-300 bg-surface-container-lowest text-on-surface hover:bg-surface-container-low"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {isPending ? (
        <LoadingSpinner label="Đang tải lộ trình học..." />
      ) : !data ? (
        <ErrorAlert
          title="Không tải được danh sách lộ trình"
          message={toApiError(error).message}
          onRetry={() => void refetch()}
        />
      ) : (
        <>
          {isError && !isFetching ? (
            <ErrorAlert
              title="Không làm mới được danh sách"
              message={toApiError(error).message}
              onRetry={() => void refetch()}
            />
          ) : null}

          {/* [4] Danh sách lộ trình */}
          {data.items.length === 0 ? (
            statusFilter !== "" ? (
              <EmptyState
                title="Không có lộ trình nào ở trạng thái này."
                message="Thử chọn trạng thái khác hoặc quay về xem tất cả lộ trình."
                actionText="Xem tất cả"
                onAction={() => handleStatusChange("")}
              />
            ) : hasHired ? (
              <EmptyState
                title="Chưa có lộ trình nào."
                message="Bấm 'Tạo lộ trình' để bắt đầu."
              />
            ) : (
              <EmptyState
                title="Bạn chưa có lộ trình học nào."
                message="Khi phụ huynh nhận bạn dạy chính thức, bạn có thể lập lộ trình tại đây."
                actionText="Xem ứng tuyển của tôi"
                onAction={() => router.push("/tutor/applications")}
              />
            )
          ) : (
            <div className="space-y-3">
              {data.items.map((roadmap) => (
                <RoadmapCard key={roadmap.id} roadmap={roadmap} />
              ))}
            </div>
          )}

          {/* [5] Phân trang */}
          {totalPages > 1 ? (
            <Pagination
              currentPage={displayPage}
              totalPages={totalPages}
              totalItems={data.totalCount}
              pageSize={ROADMAPS_PAGE_SIZE}
              onPageChange={handlePageChange}
            />
          ) : null}
        </>
      )}

      <CreateRoadmapModal
        isOpen={isCreateOpen}
        applications={pendingApplications}
        initialApplicationId={initialApplicationId}
        onClose={closeCreate}
        onCreated={handleCreated}
      />
    </div>
  );
}
