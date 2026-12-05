"use client";

import { Suspense, useId, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  EmptyState,
  ErrorAlert,
  LoadingSpinner,
  NoticeBanner,
  Pagination,
} from "@/components";
import { toApiError } from "@/lib/axios";
import type { SavedRequestItem, SearchItem, TutorRequestSort } from "@/types/tutor-job";
import { useNotice } from "../profiles/_lib/use-notice";
import { JobCard } from "./_components/JobCard";
import { JobFilters } from "./_components/JobFilters";
import { SavedJobCard } from "./_components/SavedJobCard";
import { ScoringProfileReminder } from "./_components/ScoringProfileReminder";
import {
  buildSearchParams,
  countActiveFilters,
  EMPTY_JOB_FILTERS,
  JOBS_PAGE_SIZE,
  parseJobsUrlState,
  parseTutorRequestSort,
  SEARCH_SORT_OPTIONS,
  serializeJobsUrlState,
  type JobFilterFormValues,
  type JobsTab,
  type ParsedJobsUrlState,
} from "./_lib/tutor-job-rules";
import {
  useSavedTutorJobs,
  useSaveTutorJob,
  useSearchTutorJobs,
  useUnsaveTutorJob,
} from "./_lib/tutor-jobs-api";

// SCR-TUT-04 — Tìm tin tuyển (FR-07, FR-08, FR-34). useSearchParams cần Suspense để dựng tĩnh.
export default function TutorJobsPage() {
  return (
    <Suspense fallback={<LoadingSpinner label="Đang tải danh sách tin tuyển..." />}>
      <TutorJobsContent />
    </Suspense>
  );
}

function TutorJobsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const sortSelectId = useId();
  const { notice, showError, clear } = useNotice();
  const [togglingJobId, setTogglingJobId] = useState<string | null>(null);

  const urlState = useMemo(
    () => parseJobsUrlState(new URLSearchParams(searchParams.toString())),
    [searchParams]
  );

  const apiSearchParams = useMemo(
    () => buildSearchParams(urlState.filters, urlState.sort, urlState.page),
    [urlState.filters, urlState.sort, urlState.page]
  );

  const searchQuery = useSearchTutorJobs(apiSearchParams, urlState.tab === "search");
  const savedQuery = useSavedTutorJobs(
    urlState.tab === "saved" ? urlState.savedPage : 1,
    JOBS_PAGE_SIZE,
    true
  );

  const saveJob = useSaveTutorJob();
  const unsaveJob = useUnsaveTutorJob();

  const hasActiveFilters = countActiveFilters(urlState.filters) > 0;
  const filtersKey = JSON.stringify(urlState.filters);

  function updateUrlState(next: ParsedJobsUrlState) {
    router.replace(serializeJobsUrlState(next), { scroll: false });
  }

  function handleTabChange(nextTab: JobsTab) {
    if (nextTab === urlState.tab) return;
    clear();
    updateUrlState({ ...urlState, tab: nextTab });
  }

  function handleApplyFilters(nextFilters: JobFilterFormValues) {
    clear();
    updateUrlState({ ...urlState, filters: nextFilters, page: 1 });
  }

  function handleResetFilters() {
    clear();
    updateUrlState({ ...urlState, filters: EMPTY_JOB_FILTERS, page: 1 });
  }

  function handleSortChange(nextSort: TutorRequestSort) {
    clear();
    updateUrlState({ ...urlState, sort: nextSort, page: 1 });
  }

  function handleSearchPageChange(nextPage: number) {
    updateUrlState({ ...urlState, page: nextPage });
  }

  function handleSavedPageChange(nextPage: number) {
    updateUrlState({ ...urlState, savedPage: nextPage });
  }

  // Lưu/bỏ lưu: bấm là ghi, cập nhật ngay và làm mới cả hai danh sách; 404 → hiện message (hành vi 3)
  function handleToggleSave(job: SearchItem) {
    clear();
    setTogglingJobId(job.id);
    const mutation = job.isSaved ? unsaveJob : saveJob;
    mutation.mutate(job.id, {
      onError: (err) => showError(toApiError(err).message),
      onSettled: () => setTogglingJobId(null),
    });
  }

  function handleUnsaveFromSavedTab(job: SavedRequestItem) {
    clear();
    setTogglingJobId(job.id);
    unsaveJob.mutate(job.id, {
      onSuccess: () => {
        if (
          savedQuery.data &&
          savedQuery.data.items.length <= 1 &&
          urlState.savedPage > 1
        ) {
          handleSavedPageChange(urlState.savedPage - 1);
        }
      },
      onError: (err) => showError(toApiError(err).message),
      onSettled: () => setTogglingJobId(null),
    });
  }

  const savedCount = savedQuery.data?.totalCount;
  const searchData = searchQuery.data;
  const searchTotalPages = searchData
    ? Math.max(1, Math.ceil(searchData.totalCount / JOBS_PAGE_SIZE))
    : 1;
  const searchDisplayPage = Math.min(urlState.page, searchTotalPages);

  const savedData = savedQuery.data;
  const savedTotalPages = savedData
    ? Math.max(1, Math.ceil(savedData.totalCount / JOBS_PAGE_SIZE))
    : 1;
  const savedDisplayPage = Math.min(urlState.savedPage, savedTotalPages);

  return (
    <div className="py-8 space-y-4 sm:space-y-6">
      <div className="space-y-1">
        <h1 className="text-2xl font-bold text-on-surface">Tìm tin tuyển</h1>
        <p className="text-sm text-on-surface-variant">
          Tìm tin đang tuyển phù hợp với hồ sơ của bạn và lưu lại để xem sau.
        </p>
      </div>

      {/* [1] Tab Tìm tin / Tin đã lưu */}
      <div role="group" aria-label="Chế độ xem tin tuyển" className="flex flex-wrap gap-2">
        <TabButton
          active={urlState.tab === "search"}
          onClick={() => handleTabChange("search")}
        >
          Tìm tin
        </TabButton>
        <TabButton
          active={urlState.tab === "saved"}
          onClick={() => handleTabChange("saved")}
        >
          Tin đã lưu{savedCount !== undefined ? ` ${savedCount}` : ""}
        </TabButton>
      </div>

      {notice ? (
        <NoticeBanner message={notice.message} role={notice.role} onClose={clear} />
      ) : null}

      {urlState.tab === "search" ? (
        <>
          {/* [2] Bộ lọc */}
          <JobFilters
            key={filtersKey}
            appliedFilters={urlState.filters}
            onApply={handleApplyFilters}
            onReset={handleResetFilters}
          />

          {/* [3] Dải nhắc hoàn thiện hồ sơ mặc định khi chưa có scoringProfileId */}
          {searchData && searchData.scoringProfileId === null ? (
            <ScoringProfileReminder />
          ) : null}

          {searchQuery.isPending ? (
            <LoadingSpinner label="Đang tải tin tuyển..." />
          ) : !searchData ? (
            <ErrorAlert
              title="Không tải được danh sách tin"
              message={toApiError(searchQuery.error).message}
              onRetry={() => void searchQuery.refetch()}
            />
          ) : (
            <>
              {searchQuery.isError && !searchQuery.isFetching ? (
                <ErrorAlert
                  title="Không làm mới được danh sách"
                  message={toApiError(searchQuery.error).message}
                  onRetry={() => void searchQuery.refetch()}
                />
              ) : null}

              {/* [4] Số kết quả, sắp xếp */}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-sm font-semibold text-on-surface">
                  {searchData.totalCount} tin
                </p>
                <div className="flex items-center gap-2">
                  <label
                    htmlFor={sortSelectId}
                    className="text-sm font-medium text-on-surface-variant shrink-0"
                  >
                    Sắp xếp:
                  </label>
                  <select
                    id={sortSelectId}
                    value={urlState.sort}
                    onChange={(e) => handleSortChange(parseTutorRequestSort(e.target.value))}
                    className="min-h-11 sm:min-h-0 rounded-2xl border border-slate-300 bg-surface-container-lowest px-3 py-1.5 text-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary cursor-pointer"
                  >
                    {SEARCH_SORT_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {/* [5] Danh sách tìm kiếm */}
              {searchData.items.length === 0 ? (
                hasActiveFilters ? (
                  <EmptyState
                    title="Không có tin nào khớp bộ lọc."
                    message="Thử điều chỉnh tiêu chí hoặc xóa bộ lọc để xem thêm tin đang tuyển."
                    actionText="Xóa bộ lọc"
                    onAction={handleResetFilters}
                  />
                ) : (
                  <EmptyState
                    title="Chưa có tin nào đang tuyển. Quay lại sau nhé."
                    message="Hiện chưa có tin tìm gia sư nào đang mở tuyển."
                  />
                )
              ) : (
                <div className="space-y-3">
                  {searchData.items.map((job) => (
                    <JobCard
                      key={job.id}
                      job={job}
                      isTogglingSave={togglingJobId === job.id}
                      onToggleSave={handleToggleSave}
                    />
                  ))}
                </div>
              )}

              {/* [6] Phân trang */}
              {searchTotalPages > 1 ? (
                <Pagination
                  currentPage={searchDisplayPage}
                  totalPages={searchTotalPages}
                  totalItems={searchData.totalCount}
                  pageSize={JOBS_PAGE_SIZE}
                  onPageChange={handleSearchPageChange}
                />
              ) : null}
            </>
          )}
        </>
      ) : savedQuery.isPending ? (
        <LoadingSpinner label="Đang tải tin đã lưu..." />
      ) : !savedData ? (
        <ErrorAlert
          title="Không tải được tin đã lưu"
          message={toApiError(savedQuery.error).message}
          onRetry={() => void savedQuery.refetch()}
        />
      ) : (
        <>
          {savedQuery.isError && !savedQuery.isFetching ? (
            <ErrorAlert
              title="Không làm mới được tin đã lưu"
              message={toApiError(savedQuery.error).message}
              onRetry={() => void savedQuery.refetch()}
            />
          ) : null}

          {savedData.items.length === 0 ? (
            <EmptyState
              title="Bạn chưa lưu tin nào. Bấm ☆ trên một tin để lưu lại xem sau."
              message="Các tin bạn đánh dấu lưu sẽ nằm gọn ở đây để tiện theo dõi."
              actionText="Tìm tin tuyển"
              onAction={() => handleTabChange("search")}
            />
          ) : (
            <div className="space-y-3">
              {savedData.items.map((job) => (
                <SavedJobCard
                  key={job.id}
                  job={job}
                  isUnsaving={togglingJobId === job.id}
                  onUnsave={handleUnsaveFromSavedTab}
                />
              ))}
            </div>
          )}

          {savedTotalPages > 1 ? (
            <Pagination
              currentPage={savedDisplayPage}
              totalPages={savedTotalPages}
              totalItems={savedData.totalCount}
              pageSize={JOBS_PAGE_SIZE}
              onPageChange={handleSavedPageChange}
            />
          ) : null}
        </>
      )}
    </div>
  );
}

function TabButton({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={`min-h-11 sm:min-h-0 rounded-full px-4 py-2 text-sm font-semibold transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
        active
          ? "bg-primary text-on-primary shadow-sm"
          : "border border-slate-300 bg-surface-container-lowest text-on-surface hover:bg-surface-container-low"
      }`}
    >
      {children}
    </button>
  );
}
