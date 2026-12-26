"use client";

import { Suspense, useId, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ApiErrorAlert,
  Badge,
  ConfirmDialog,
  EmptyState,
  ErrorAlert,
  LoadingSpinner,
  NoticeBanner,
  Pagination,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { useStartConversation } from "@/lib/conversations-api";
import { EDUCATION_LEVEL_LABELS } from "@/types/catalog";
import {
  TUTOR_APPLICATION_STATUS_LABELS,
  type ApplicationItem,
  type ApplicationQueryParams,
  type TutorApplicationStatus,
} from "@/types/tutor-application";
import { useNotice } from "../profiles/_lib/use-notice";
import { ApplicationCard } from "./_components/ApplicationCard";
import { ApplicationDetailModal } from "./_components/ApplicationDetailModal";
import {
  APPLICATIONS_PAGE_SIZE,
  MAX_OPEN_APPLICATIONS,
  parseTutorApplicationStatus,
} from "./_lib/tutor-application-rules";
import {
  useMyApplications,
  useWithdrawApplication,
} from "./_lib/tutor-applications-api";

const STATUS_FILTER_OPTIONS: { value: TutorApplicationStatus | ""; label: string }[] = [
  { value: "", label: "Tất cả" },
  ...(Object.entries(TUTOR_APPLICATION_STATUS_LABELS) as [TutorApplicationStatus, string][]).map(
    ([value, label]) => ({ value, label })
  ),
];

function parsePage(raw: string | null): number {
  if (!raw || !/^\d+$/.test(raw)) return 1;
  const n = Number(raw);
  return Number.isSafeInteger(n) && n >= 1 ? n : 1;
}

function serializeApplicationsUrl(status: TutorApplicationStatus | "", page: number): string {
  const params = new URLSearchParams();
  if (status) params.set("status", status);
  if (page > 1) params.set("page", String(page));
  const queryString = params.toString();
  return queryString ? `/tutor/applications?${queryString}` : "/tutor/applications";
}

// SCR-TUT-06 — Ứng tuyển của tôi (FR-09, FR-10, FR-12). useSearchParams cần Suspense để dựng tĩnh.
export default function TutorApplicationsPage() {
  return (
    <Suspense fallback={<LoadingSpinner label="Đang tải phiếu ứng tuyển..." />}>
      <TutorApplicationsContent />
    </Suspense>
  );
}

function TutorApplicationsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const statusFilterId = useId();
  const { notice, showSuccess, showError, clear } = useNotice();

  const statusFilter = parseTutorApplicationStatus(searchParams.get("status") ?? "");
  const page = parsePage(searchParams.get("page"));

  const queryParams = useMemo<ApplicationQueryParams>(() => {
    const next: ApplicationQueryParams = {
      page,
      pageSize: APPLICATIONS_PAGE_SIZE,
    };
    if (statusFilter) next.status = statusFilter;
    return next;
  }, [statusFilter, page]);

  const { data, isPending, isError, isFetching, error, refetch } = useMyApplications(queryParams);
  const withdrawMutation = useWithdrawApplication();
  const startConversation = useStartConversation();

  const [detailId, setDetailId] = useState<string | null>(null);
  const [withdrawTarget, setWithdrawTarget] = useState<ApplicationItem | null>(null);
  const [withdrawError, setWithdrawError] = useState<unknown>(null);
  const [messagingId, setMessagingId] = useState<string | null>(null);

  function handleStatusChange(nextStatus: TutorApplicationStatus | "") {
    clear();
    router.replace(serializeApplicationsUrl(nextStatus, 1), { scroll: false });
  }

  function handlePageChange(nextPage: number) {
    router.replace(serializeApplicationsUrl(statusFilter, nextPage), { scroll: false });
  }

  function openWithdrawDialog(application: ApplicationItem) {
    setWithdrawError(null);
    setWithdrawTarget(application);
  }

  async function confirmWithdraw() {
    if (!withdrawTarget) return;
    setWithdrawError(null);
    try {
      await withdrawMutation.mutateAsync(withdrawTarget.id);
      setWithdrawTarget(null);
      showSuccess("Đã rút phiếu.");
      if (statusFilter !== "" && data && data.items.length <= 1 && page > 1) {
        handlePageChange(page - 1);
      }
    } catch (err) {
      // 409 (ví dụ phụ huynh vừa mời dạy thử): giữ hộp thoại mở để đọc message, danh sách tự làm mới
      setWithdrawError(err);
    }
  }

  function handleStartMessage(application: ApplicationItem) {
    clear();
    setMessagingId(application.id);
    startConversation.mutate(application.id, {
      onSuccess: (conversation) => {
        if (conversation?.id) {
          router.push(`/tutor/chat?c=${conversation.id}`);
        }
      },
      onError: (err) => showError(toApiError(err).message),
      onSettled: () => setMessagingId(null),
    });
  }

  const totalPages = data
    ? Math.max(1, Math.ceil(data.totalCount / APPLICATIONS_PAGE_SIZE))
    : 1;
  const displayPage = Math.min(page, totalPages);
  const openCount = data?.openCount ?? 0;
  const isWaitingFull = openCount >= MAX_OPEN_APPLICATIONS;

  return (
    <div className="py-8 space-y-4 sm:space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1">
          <h1 className="text-2xl font-bold text-on-surface">Ứng tuyển của tôi</h1>
          <p className="text-sm text-on-surface-variant">
            Theo dõi phản hồi của phụ huynh, lịch dạy thử và quản lý các phiếu đang chờ xử lý.
          </p>
        </div>

        {/* [1] Bộ đếm phiếu đang chờ / 5 */}
        {data ? (
          <div className="flex flex-col items-start gap-1 sm:items-end">
            <Badge tone={isWaitingFull ? "warning" : "info"}>
              Phiếu đang chờ: {openCount}/{MAX_OPEN_APPLICATIONS}
            </Badge>
            {isWaitingFull ? (
              <span className="text-xs font-medium text-amber-800">
                Rút bớt phiếu để ứng tuyển tin mới
              </span>
            ) : null}
          </div>
        ) : null}
      </div>

      {/* [2] Lọc trạng thái */}
      <div className="flex flex-wrap items-center gap-2">
        <label
          htmlFor={statusFilterId}
          className="text-sm font-semibold text-on-surface shrink-0"
        >
          Trạng thái:
        </label>
        <select
          id={statusFilterId}
          value={statusFilter}
          onChange={(e) => handleStatusChange(parseTutorApplicationStatus(e.target.value))}
          className="min-h-11 sm:min-h-0 rounded-2xl border border-slate-300 bg-surface-container-lowest px-3.5 py-2 text-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary cursor-pointer"
        >
          {STATUS_FILTER_OPTIONS.map((option) => (
            <option key={option.value || "all"} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>

      {notice ? (
        <NoticeBanner message={notice.message} role={notice.role} onClose={clear} />
      ) : null}

      {isPending ? (
        <LoadingSpinner label="Đang tải phiếu ứng tuyển..." />
      ) : !data ? (
        <ErrorAlert
          title="Không tải được danh sách ứng tuyển"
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

          {/* [3] Danh sách phiếu ứng tuyển */}
          {data.items.length === 0 ? (
            statusFilter === "" ? (
              <EmptyState
                title="Bạn chưa ứng tuyển tin nào."
                message="Hãy tìm tin tìm gia sư phù hợp và gửi phiếu ứng tuyển đầu tiên."
                actionText="Tìm tin tuyển"
                onAction={() => router.push("/tutor/jobs")}
              />
            ) : (
              <EmptyState
                title="Không có phiếu nào ở trạng thái này."
                message="Thử chọn trạng thái khác hoặc quay về xem tất cả phiếu."
                actionText="Xem tất cả"
                onAction={() => handleStatusChange("")}
              />
            )
          ) : (
            <div className="space-y-3">
              {data.items.map((application) => (
                <ApplicationCard
                  key={application.id}
                  application={application}
                  isMessaging={messagingId === application.id}
                  onViewDetail={(item) => setDetailId(item.id)}
                  onWithdraw={openWithdrawDialog}
                  onStartMessage={handleStartMessage}
                />
              ))}
            </div>
          )}

          {/* [4] Phân trang */}
          {totalPages > 1 ? (
            <Pagination
              currentPage={displayPage}
              totalPages={totalPages}
              totalItems={data.totalCount}
              pageSize={APPLICATIONS_PAGE_SIZE}
              onPageChange={handlePageChange}
            />
          ) : null}
        </>
      )}

      <ApplicationDetailModal applicationId={detailId} onClose={() => setDetailId(null)} />

      <ConfirmDialog
        isOpen={withdrawTarget !== null}
        onClose={() => setWithdrawTarget(null)}
        onConfirm={confirmWithdraw}
        isLoading={withdrawMutation.isPending}
        variant="danger"
        title="Rút phiếu ứng tuyển?"
        confirmText="Rút phiếu"
        message={
          <div className="space-y-3 text-left">
            <p>
              Rút phiếu ứng tuyển tin{" "}
              <span className="font-semibold text-on-surface">
                {withdrawTarget?.request.subjectName} ·{" "}
                {withdrawTarget
                  ? EDUCATION_LEVEL_LABELS[withdrawTarget.request.educationLevel]
                  : ""}
              </span>
              ? Phụ huynh sẽ không xét phiếu này nữa. Bạn có thể ứng tuyển lại sau.
            </p>
            {withdrawError ? <ApiErrorAlert error={withdrawError} /> : null}
          </div>
        }
      />
    </div>
  );
}
