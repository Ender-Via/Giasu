"use client";

import { useState } from "react";

import {
  Badge,
  Button,
  NoticeBanner,
  Pagination,
  Table,
  TableBody,
  TableCell,
  TableEmpty,
  TableError,
  TableHead,
  TableHeader,
  TableLoading,
  TableRow,
} from "@/components";
import { Icons } from "@/components/Icons";
import { formatVietnamDateTime } from "@/lib/datetime";
import { formatMoney } from "@/lib/format";
import { EDUCATION_LEVEL_LABELS } from "@/types/catalog";
import type { AdminTutorReviewStatus } from "@/types/admin-review";

import { useAdminTutorProfiles } from "../_lib/admin-tutor-profiles-api";
import TutorProfileReviewModal from "./TutorProfileReviewModal";

const PAGE_SIZE = 20;

const TABS = [
  {
    status: "PendingReview",
    label: "Chờ duyệt",
    empty: "Chưa có hồ sơ nào chờ duyệt.",
  },
  {
    status: "Approved",
    label: "Đã duyệt",
    empty: "Chưa có hồ sơ nào được duyệt.",
  },
  {
    status: "Rejected",
    label: "Bị từ chối",
    empty: "Chưa có hồ sơ nào bị từ chối.",
  },
] as const;

export default function AdminTutorProfilesScreen() {
  const [status, setStatus] =
    useState<AdminTutorReviewStatus>("PendingReview");
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [notice, setNotice] = useState<{
    message: string;
    role: "status" | "alert";
  } | null>(null);

  const query = useAdminTutorProfiles({
    status,
    page,
    pageSize: PAGE_SIZE,
  });

  const data = query.data;
  const columns = status === "PendingReview" ? 5 : 6;
  const hasData = Boolean(data);
  const showInitialError = query.isError && !hasData;

  function changeTab(nextStatus: AdminTutorReviewStatus) {
    setStatus(nextStatus);
    setPage(1);
    setSelectedId(null);
    setNotice(null);
  }

  return (
    <div className="py-8 space-y-6">
      <header>
        <h1 className="text-2xl font-bold text-on-surface">
          Duyệt hồ sơ gia sư
        </h1>
        <p className="mt-1 text-sm text-on-surface-variant">
          Đối chiếu hồ sơ và minh chứng trước khi gia sư được ứng tuyển.
        </p>
      </header>

      {notice && (
        <NoticeBanner
          message={notice.message}
          role={notice.role}
          onClose={() => setNotice(null)}
        />
      )}

      {query.isError && hasData && (
        <NoticeBanner
          message="Không thể làm mới danh sách. Dữ liệu đang hiển thị là lần tải trước."
          role="alert"
          onClose={() => void query.refetch()}
        />
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          className="flex flex-wrap gap-2"
          role="group"
          aria-label="Lọc hồ sơ theo trạng thái"
        >
          {TABS.map((tab) => (
            <button
              key={tab.status}
              type="button"
              aria-pressed={status === tab.status}
              onClick={() => changeTab(tab.status)}
              className={`min-h-11 rounded-full px-4 py-2 text-sm font-semibold ${
                status === tab.status
                  ? "bg-primary text-on-primary"
                  : "bg-surface-container-low text-on-surface-variant hover:bg-slate-200"
              }`}
            >
              {tab.label}
              {tab.status === "PendingReview" && data ? (
                <span className="ml-2 rounded-full bg-on-primary/20 px-2 py-0.5 text-xs">
                  {data.totalCount}
                </span>
              ) : null}
            </button>
          ))}
        </div>

        <Button
          variant="outline"
          icon={<Icons.Refresh />}
          isLoading={query.isFetching}
          onClick={() => void query.refetch()}
        >
          Làm mới
        </Button>
      </div>

      {showInitialError ? (
        <TableError
          colSpan={columns}
          message="Không thể tải danh sách hồ sơ gia sư."
          onRetry={() => void query.refetch()}
        />
      ) : query.isLoading && !hasData ? (
        <Table>
          <TableBody>
            <TableLoading colSpan={columns} />
          </TableBody>
        </Table>
      ) : !query.isError && data?.items.length === 0 ? (
        <Table>
          <TableBody>
            <TableEmpty
              colSpan={columns}
              title="Không có hồ sơ"
              message={TABS.find((tab) => tab.status === status)?.empty}
            />
          </TableBody>
        </Table>
      ) : data ? (
        <>
          <div className="space-y-3 xl:hidden">
            {data.items.map((item) => (
              <article
                key={item.id}
                className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h2 className="font-semibold text-on-surface">
                      {item.tutor.fullName}
                    </h2>
                    <p className="break-all text-sm text-on-surface-variant">
                      {item.tutor.email}
                    </p>
                  </div>
                  {item.tutor.verificationStatus === "Verified" && (
                    <Badge tone="positive" size="sm">
                      Đã xác thực sinh viên
                    </Badge>
                  )}
                </div>

                <div>
                  <p className="font-semibold">{item.title}</p>
                  <p className="mt-1 text-sm text-on-surface-variant">
                    {item.subjects.map((subject) => subject.name).join(", ")} ·{" "}
                    {EDUCATION_LEVEL_LABELS[item.educationLevel]}
                  </p>
                </div>

                <dl className="grid gap-2 text-sm sm:grid-cols-2">
                  <div>
                    <dt className="text-on-surface-variant">Khu vực</dt>
                    <dd>
                      {item.teachingMode === "Online"
                        ? "Trực tuyến"
                        : [item.province, ...item.teachingWards]
                            .filter(Boolean)
                            .join(" — ")}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-on-surface-variant">Học phí</dt>
                    <dd>{formatMoney(item.expectedFeePerSession)}/buổi</dd>
                  </div>
                  <div>
                    <dt className="text-on-surface-variant">Gửi duyệt</dt>
                    <dd>
                      {item.submittedAtUtc
                        ? formatVietnamDateTime(item.submittedAtUtc)
                        : "—"}
                    </dd>
                  </div>
                  {status !== "PendingReview" && (
                    <div>
                      <dt className="text-on-surface-variant">Người xử lý</dt>
                      <dd>{item.reviewedByName || "—"}</dd>
                      <dd className="text-xs text-on-surface-variant">
                        {item.reviewedAtUtc
                          ? formatVietnamDateTime(item.reviewedAtUtc)
                          : "—"}
                      </dd>
                    </div>
                  )}
                </dl>

                <button
                  type="button"
                  onClick={() => setSelectedId(item.id)}
                  className="min-h-11 w-full rounded-full px-4 py-2 text-sm font-semibold text-primary hover:bg-primary/10"
                >
                  Xem chi tiết
                </button>
              </article>
            ))}
          </div>

          <div className="hidden overflow-x-auto xl:block">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Gia sư</TableHead>
                  <TableHead>Hồ sơ</TableHead>
                  <TableHead>Khu vực / Học phí</TableHead>
                  <TableHead>Gửi duyệt</TableHead>
                  {status !== "PendingReview" && (
                    <TableHead>Người xử lý</TableHead>
                  )}
                  <TableHead className="text-right">Thao tác</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.items.map((item) => (
                  <TableRow key={item.id}>
                    <TableCell>
                      <div className="font-semibold">
                        {item.tutor.fullName}
                      </div>
                      <div className="mt-1 text-xs text-on-surface-variant">
                        {item.tutor.email}
                      </div>
                      {item.tutor.verificationStatus === "Verified" && (
                        <Badge
                          tone="positive"
                          size="sm"
                          className="mt-2"
                        >
                          Đã xác thực sinh viên
                        </Badge>
                      )}
                    </TableCell>
                    <TableCell>
                      <div className="font-semibold">{item.title}</div>
                      <div className="mt-1 text-xs text-on-surface-variant">
                        {item.subjects.map((subject) => subject.name).join(", ")}{" "}
                        · {EDUCATION_LEVEL_LABELS[item.educationLevel]}
                      </div>
                    </TableCell>
                    <TableCell>
                      <div>
                        {item.teachingMode === "Online"
                          ? "Trực tuyến"
                          : [item.province, ...item.teachingWards]
                              .filter(Boolean)
                              .join(" — ")}
                      </div>
                      <div className="mt-1 text-xs text-on-surface-variant">
                        {formatMoney(item.expectedFeePerSession)}/buổi
                      </div>
                    </TableCell>
                    <TableCell>
                      {item.submittedAtUtc
                        ? formatVietnamDateTime(item.submittedAtUtc)
                        : "—"}
                    </TableCell>
                    {status !== "PendingReview" && (
                      <TableCell>
                        <div>{item.reviewedByName || "—"}</div>
                        <div className="mt-1 text-xs text-on-surface-variant">
                          {item.reviewedAtUtc
                            ? formatVietnamDateTime(item.reviewedAtUtc)
                            : "—"}
                        </div>
                      </TableCell>
                    )}
                    <TableCell className="text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedId(item.id)}
                        className="min-h-11 rounded-full px-3 py-2 text-xs font-semibold text-primary hover:bg-primary/10"
                      >
                        Xem chi tiết
                      </button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>

          {data.totalCount > 0 && (
            <Pagination
              currentPage={page}
              totalPages={Math.max(1, Math.ceil(data.totalCount / PAGE_SIZE))}
              totalItems={data.totalCount}
              pageSize={PAGE_SIZE}
              onPageChange={setPage}
            />
          )}
        </>
      ) : null}

      <TutorProfileReviewModal
        profileId={selectedId}
        onClose={() => setSelectedId(null)}
        onResult={(message, role) => setNotice({ message, role })}
      />
    </div>
  );
}