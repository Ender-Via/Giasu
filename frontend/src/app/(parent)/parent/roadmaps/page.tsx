"use client";
import Link from "next/link";
import { useState } from "react";
import {
  Avatar,
  Badge,
  Button,
  EmptyState,
  ErrorAlert,
  LoadingSpinner,
  Pagination,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime, formatVietnamShortDate } from "@/lib/datetime";
import { formatMoney } from "@/lib/format";
import { useRoadmaps } from "./_lib/roadmaps";
import { ROADMAP_STATUS_LABELS, ROADMAP_STATUS_TONES, type RoadmapStatus } from "@/types/learning-roadmap";
const tabs: {
  value: RoadmapStatus | "";
  label: string;
}[] = [
  { value: "", label: "Tất cả" },
  { value: "PendingParent", label: "Chờ duyệt" },
  { value: "Active", label: "Đang học" },
  { value: "Draft", label: "Nháp" },
  { value: "Ended", label: "Đã kết thúc" },
];
export default function RoadmapsPage() {
  const [status, setStatus] = useState<RoadmapStatus | "">("");
  const [page, setPage] = useState(1);
  const query = useRoadmaps(status, page);
  const data = query.data;
  const pending =
    data?.items.filter((x) => x.status === "PendingParent").length ?? 0;
  return (
    <div className="space-y-5 py-8">
      <h1 className="text-2xl font-bold">Lộ trình và buổi học</h1>
      <p>
        Xem lộ trình gia sư đề xuất, theo dõi buổi học và tiến độ của từng học
        sinh.
      </p>
      {pending > 0 && status !== "PendingParent" && (
        <button
          type="button"
          className="min-h-11 rounded-xl bg-amber-100 p-3 text-amber-800"
          onClick={() => {
            setStatus("PendingParent");
            setPage(1);
          }}
        >
          Có {pending} lộ trình đang chờ bạn xem và duyệt trên trang này.
        </button>
      )}
      <div
        className="flex flex-wrap gap-2"
        role="group"
        aria-label="Lọc theo trạng thái"
      >
        {tabs.map((t) => (
          <Button
            key={t.value}
            className="min-h-11"
            variant={status === t.value ? "primary" : "outline"}
            aria-pressed={status === t.value}
            onClick={() => {
              setStatus(t.value);
              setPage(1);
            }}
          >
            {t.label}
          </Button>
        ))}
      </div>
      {query.isError && (
        <ErrorAlert
          message={toApiError(query.error).message}
          onRetry={() => void query.refetch()}
        />
      )}
      {!data && !query.isError && <LoadingSpinner />}
      {data && data.items.length === 0 && (
        <>
          <EmptyState
            title={
              page > 1
                ? "Không có lộ trình nào trên trang này."
                : status
                  ? "Không có lộ trình nào ở trạng thái này."
                  : "Chưa có lộ trình học nào."
            }
            message={
              status || page > 1
                ? ""
                : "Sau khi bạn nhận gia sư chính thức, gia sư sẽ tạo lộ trình gửi bạn duyệt tại đây."
            }
          />
          {!status && page === 1 && (
            <Link
              className="block text-center text-primary underline"
              href="/parent/jobs"
            >
              Xem tin tìm gia sư
            </Link>
          )}
        </>
      )}
      {data && (
        <div className="space-y-3">
          {data.items.map((item) => (
            <Link
              key={item.id}
              href={"/parent/roadmaps/" + item.id}
              className="block rounded-2xl border border-slate-200 bg-white p-4 hover:border-primary focus-visible:outline-2"
            >
              <div className="flex flex-wrap justify-between gap-2">
                <Badge
                  tone={ROADMAP_STATUS_TONES[item.status]}
                >
                  {ROADMAP_STATUS_LABELS[item.status]}
                </Badge>
                <span className="text-sm">
                  Cập nhật {formatVietnamDateTime(item.updatedAtUtc)}
                </span>
              </div>
              <p className="mt-3 font-semibold">
                {item.subjectName} · Học sinh {item.studentName} (Lớp{" "}
                {item.studentGradeLevel})
              </p>
              <div className="mt-2 flex items-center gap-3">
                <Avatar name={item.counterpart.fullName} url={item.counterpart.avatarUrl} />
                <p className="min-w-0">
                  Gia sư: {item.counterpart.fullName} · Bắt đầu{" "}
                  {formatVietnamShortDate(item.startDate)} ·{" "}
                  {formatMoney(item.feePerSession)}/buổi
                </p>
              </div>
              <span className="mt-3 inline-flex min-h-11 items-center text-primary underline">
                {item.status === "PendingParent"
                  ? "Xem và duyệt lộ trình"
                  : "Xem chi tiết"}
              </span>
            </Link>
          ))}
        </div>
      )}
      {data && page > 1 && data.items.length === 0 && (
        <Button className="min-h-11" variant="outline" onClick={() => setPage(page - 1)}>
          Về trang trước
        </Button>
      )}
      {data && data.totalCount > 20 && (
        <Pagination
          currentPage={page}
          totalPages={Math.ceil(data.totalCount / 20)}
          totalItems={data.totalCount}
          pageSize={20}
          onPageChange={setPage}
        />
      )}
    </div>
  );
}
