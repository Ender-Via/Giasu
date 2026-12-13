"use client";

import { useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { ApiErrorAlert, Button, ErrorAlert, Input, LoadingSpinner } from "@/components";
import { toApiError } from "@/lib/axios";
import {
  addDaysToDateString,
  formatVietnamDateTime,
  formatVietnamShortDate,
  getTodayVietnamDateString,
} from "@/lib/datetime";
import type { AdminDashboard, DashboardDateRange } from "@/types/admin-dashboard";
import { useAdminDashboard } from "../_lib/admin-dashboard-api";
import { DashboardMetrics } from "./DashboardMetrics";

const MAX_RANGE_DAYS = 366;
const DAY_MS = 86_400_000;

function isDateString(value: string | null): value is string {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value) || value.startsWith("0000-")) {
    return false;
  }
  const date = new Date(`${value}T00:00:00Z`);
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

function isRangeEmpty(data: AdminDashboard): boolean {
  const { requests, funnel, roadmaps, assessments, tuition, violations } = data;
  return assessments.averageScore === null && [
    requests.created, requests.approved, requests.hired, requests.closed,
    ...Object.values(funnel), roadmaps.startedInRange, roadmaps.endedInRange,
    assessments.count, ...Object.values(tuition),
    violations.reportsCreated, violations.resolved, violations.dismissed,
    ...Object.values(violations.sanctions),
  ].every((count) => count === 0);
}

export function AdminDashboardScreen() {
  const router = useRouter();
  const pathname = usePathname();
  const search = useSearchParams();
  const today = getTodayVietnamDateString();
  const defaultRange = { fromDate: addDaysToDateString(today, -29), toDate: today };
  const fromDate = search.get("fromDate");
  const toDate = search.get("toDate");
  const range = isDateString(fromDate) && isDateString(toDate) ? { fromDate, toDate } : defaultRange;
  const query = useAdminDashboard(range);
  const [lastData, setLastData] = useState<AdminDashboard>();
  if (query.data && !query.isPlaceholderData && query.data !== lastData) {
    setLastData(query.data);
  }
  const error = query.isError ? toApiError(query.error) : null;
  const data = error?.status === 403 || error?.status === 401 ? undefined : query.data ?? lastData;

  function applyRange(nextRange?: DashboardDateRange) {
    const params = new URLSearchParams(search.toString());
    if (nextRange) {
      params.set("fromDate", nextRange.fromDate);
      params.set("toDate", nextRange.toDate);
    } else {
      params.delete("fromDate");
      params.delete("toDate");
    }
    router.replace(params.size ? `${pathname}?${params}` : pathname, { scroll: false });
  }

  return (
    <div className="min-w-0 space-y-5 py-8">
      <h1 className="text-2xl font-bold text-on-surface">Tổng quan</h1>
      <DashboardFilters
        key={`${range.fromDate}:${range.toDate}`}
        range={range}
        defaultRange={defaultRange}
        isFetching={query.isFetching}
        onApply={applyRange}
        onRefresh={() => void query.refetch()}
      />
      {data && (
        <p className="text-sm text-on-surface-variant">
          Số liệu lúc <time dateTime={data.generatedAtUtc}>{formatVietnamDateTime(data.generatedAtUtc)}</time>
          {" · "}
          {formatVietnamShortDate(data.fromDate)} – {formatVietnamShortDate(data.toDate)}
        </p>
      )}
      {error?.status === 400 ? (
        <ApiErrorAlert error={error} />
      ) : error ? (
        <ErrorAlert
          title={data ? "Không thể làm mới số liệu" : "Không tải được số liệu"}
          message={error.message}
          onRetry={() => void query.refetch()}
        />
      ) : null}
      {!data && query.isPending && <LoadingSpinner label="Đang tải số liệu..." />}
      {data && (
        <>
          {!query.isPlaceholderData && !error && isRangeEmpty(data) && (
            <p role="status" className="rounded-2xl border border-slate-200 bg-surface-container-low p-4 text-sm">
              Không có dữ liệu trong khoảng thời gian này.
            </p>
          )}
          {query.isPlaceholderData && <span role="status" className="sr-only">Đang tải khoảng ngày mới...</span>}
          <div
            aria-busy={query.isFetching}
            className={query.isPlaceholderData ? "space-y-5 opacity-70" : "space-y-5"}
          >
            <DashboardMetrics data={data} />
          </div>
        </>
      )}
    </div>
  );
}

interface DashboardFiltersProps {
  range: DashboardDateRange;
  defaultRange: DashboardDateRange;
  isFetching: boolean;
  onApply: (range?: DashboardDateRange) => void;
  onRefresh: () => void;
}

function DashboardFilters({ range, defaultRange, isFetching, onApply, onRefresh }: DashboardFiltersProps) {
  const { register, handleSubmit, setError, reset, formState: { errors } } =
    useForm<DashboardDateRange>({ defaultValues: range });

  function apply(values: DashboardDateRange) {
    const { fromDate, toDate } = values;
    const options = { shouldFocus: true };
    if (!fromDate || !toDate) {
      return setError(!fromDate ? "fromDate" : "toDate", {
        message: "Cần chọn cả ngày bắt đầu và ngày kết thúc.",
      }, options);
    }
    if (fromDate > toDate) {
      return setError("fromDate", { message: "Ngày bắt đầu không được sau ngày kết thúc." }, options);
    }
    if (toDate > defaultRange.toDate) {
      return setError("toDate", { message: "Ngày kết thúc không được sau hôm nay." }, options);
    }
    if ((Date.parse(toDate) - Date.parse(fromDate)) / DAY_MS + 1 > MAX_RANGE_DAYS) {
      return setError("fromDate", { message: "Khoảng thời gian tối đa 366 ngày." }, options);
    }
    onApply(values);
  }

  return (
    <form
      aria-label="Khoảng ngày thống kê"
      noValidate
      onSubmit={handleSubmit(apply)}
      className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4 sm:flex-row sm:flex-wrap sm:items-start"
    >
      <div className="min-w-0 sm:w-44">
        <Input
          label="Từ ngày"
          type="date"
          required
          max={defaultRange.toDate}
          className="min-w-0"
          error={errors.fromDate?.message}
          {...register("fromDate")}
        />
      </div>
      <div className="min-w-0 sm:w-44">
        <Input
          label="Đến ngày"
          type="date"
          required
          max={defaultRange.toDate}
          className="min-w-0"
          error={errors.toDate?.message}
          {...register("toDate")}
        />
      </div>
      <div className="flex flex-wrap gap-2 sm:mt-6">
        <Button type="submit" className="min-h-11">Xem</Button>
        <Button
          type="button"
          variant="outline"
          className="min-h-11"
          onClick={() => {
            reset(defaultRange);
            onApply();
          }}
        >
          30 ngày gần nhất
        </Button>
        <Button type="button" variant="outline" className="min-h-11" disabled={isFetching} onClick={onRefresh}>
          Làm mới
        </Button>
      </div>
    </form>
  );
}
