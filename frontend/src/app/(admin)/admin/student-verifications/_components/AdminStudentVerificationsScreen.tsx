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
import {
  VERIFICATION_STATUS_LABELS,
  VERIFICATION_STATUS_TONES,
  type AdminStudentVerificationListItem,
  type StudentVerificationStatus,
} from "@/types/student-verification";

import { useAdminStudentVerifications } from "../_lib/admin-student-verifications-api";
import StudentVerificationDetailModal from "./StudentVerificationDetailModal";

const PAGE_SIZE = 20;

const TABS: Array<{
  status: StudentVerificationStatus;
  label: string;
}> = [
  {
    status: "Pending",
    label: "Chờ duyệt",
  },
  {
    status: "Verified",
    label: "Đã xác thực",
  },
  {
    status: "Rejected",
    label: "Đã từ chối",
  },
];

const EMPTY_MESSAGES: Record<StudentVerificationStatus, string> = {
  Pending: "Chưa có yêu cầu nào chờ xác thực.",
  Verified: "Chưa có yêu cầu nào đã xác thực.",
  Rejected: "Chưa có yêu cầu nào bị từ chối.",
};

interface ScreenNotice {
  message: string;
  role: "status" | "alert";
}

export default function AdminStudentVerificationsScreen() {
  const [status, setStatus] =
    useState<StudentVerificationStatus>("Pending");
  const [page, setPage] = useState(1);
  const [selectedVerificationId, setSelectedVerificationId] =
    useState<string | null>(null);
  const [notice, setNotice] =
    useState<ScreenNotice | null>(null);

  const verificationQuery = useAdminStudentVerifications({
    status,
    page,
    pageSize: PAGE_SIZE,
  });

  const result = verificationQuery.data;
  const totalPages = Math.max(
    1,
    Math.ceil((result?.totalCount ?? 0) / PAGE_SIZE)
  );
  const columnCount = status === "Pending" ? 5 : 6;
  const hasData = Boolean(result);
  const showInitialError = verificationQuery.isError && !hasData;

  function handleTabChange(nextStatus: StudentVerificationStatus) {
    setStatus(nextStatus);
    setPage(1);
    setSelectedVerificationId(null);
    setNotice(null);
  }

  function handleSelectVerification(
    verification: AdminStudentVerificationListItem
  ) {
    setSelectedVerificationId(verification.id);
    setNotice(null);
  }

  return (
    <div className="py-8 space-y-6">
      <header>
        <h1 className="text-2xl font-bold text-on-surface">
          Xác thực sinh viên
        </h1>
        <p className="mt-1 text-sm text-on-surface-variant">
          Xem minh chứng và xử lý các yêu cầu xác thực của gia sư.
        </p>
      </header>

      {notice ? (
        <NoticeBanner
          message={notice.message}
          role={notice.role}
          onClose={() => setNotice(null)}
        />
      ) : null}

      {verificationQuery.isError && hasData ? (
        <NoticeBanner
          message="Không thể làm mới danh sách. Dữ liệu đang hiển thị là lần tải trước."
          role="alert"
          onClose={() => void verificationQuery.refetch()}
        />
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          className="flex flex-wrap gap-2"
          role="group"
          aria-label="Lọc yêu cầu theo trạng thái"
        >
          {TABS.map((tab) => {
            const isActive = tab.status === status;

            return (
              <button
                key={tab.status}
                type="button"
                aria-pressed={isActive}
                onClick={() => handleTabChange(tab.status)}
                className={`min-h-11 rounded-full px-4 py-2 text-sm font-semibold transition-colors ${
                  isActive
                    ? "bg-primary text-on-primary shadow-sm"
                    : "bg-surface-container-low text-on-surface-variant hover:bg-slate-200"
                }`}
              >
                {tab.label}
                {tab.status === "Pending" && result ? (
                  <span className="ml-2 rounded-full bg-on-primary/20 px-2 py-0.5 text-xs">
                    {result.totalCount}
                  </span>
                ) : null}
              </button>
            );
          })}
        </div>

        <Button
          variant="outline"
          icon={<Icons.Refresh />}
          isLoading={verificationQuery.isFetching}
          onClick={() => void verificationQuery.refetch()}
        >
          Làm mới
        </Button>
      </div>

      {showInitialError ? (
        <TableError
          colSpan={columnCount}
          message="Không thể tải danh sách xác thực sinh viên."
          onRetry={() => void verificationQuery.refetch()}
        />
      ) : verificationQuery.isLoading && !hasData ? (
        <Table>
          <TableBody>
            <TableLoading colSpan={columnCount} rowCount={5} />
          </TableBody>
        </Table>
      ) : !verificationQuery.isError && result?.items.length === 0 ? (
        <Table>
          <TableBody>
            <TableEmpty
              colSpan={columnCount}
              title="Không có yêu cầu"
              message={EMPTY_MESSAGES[status]}
            />
          </TableBody>
        </Table>
      ) : result ? (
        <>
          <div className="space-y-3 xl:hidden">
            {result.items.map((verification) => (
              <article
                key={verification.id}
                className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div>
                  <h2 className="font-semibold text-on-surface">
                    {verification.tutorName}
                  </h2>
                  <p className="break-all text-sm text-on-surface-variant">
                    {verification.tutorEmail}
                  </p>
                </div>

                <dl className="grid gap-2 text-sm sm:grid-cols-2">
                  <div>
                    <dt className="text-on-surface-variant">Trường</dt>
                    <dd>{verification.university}</dd>
                  </div>
                  <div>
                    <dt className="text-on-surface-variant">
                      Mã số sinh viên
                    </dt>
                    <dd>{verification.studentCode}</dd>
                  </div>
                  <div>
                    <dt className="text-on-surface-variant">Ngày gửi</dt>
                    <dd>
                      {verification.createdAtUtc
                        ? formatVietnamDateTime(verification.createdAtUtc)
                        : "—"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-on-surface-variant">Trạng thái</dt>
                    <dd className="mt-1">
                      <Badge
                        tone={VERIFICATION_STATUS_TONES[verification.status]}
                      >
                        {VERIFICATION_STATUS_LABELS[verification.status]}
                      </Badge>
                    </dd>
                  </div>
                  {status !== "Pending" ? (
                    <div>
                      <dt className="text-on-surface-variant">Người xử lý</dt>
                      <dd>{verification.reviewedByName || "—"}</dd>
                      <dd className="text-xs text-on-surface-variant">
                        {verification.reviewedAtUtc
                          ? formatVietnamDateTime(verification.reviewedAtUtc)
                          : "—"}
                      </dd>
                    </div>
                  ) : null}
                </dl>

                <button
                  type="button"
                  onClick={() => handleSelectVerification(verification)}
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
                  <TableHead>Trường và mã sinh viên</TableHead>
                  <TableHead>Ngày gửi</TableHead>
                  <TableHead>Trạng thái</TableHead>
                  {status !== "Pending" ? (
                    <TableHead>Người xử lý</TableHead>
                  ) : null}
                  <TableHead className="text-right">Thao tác</TableHead>
                </TableRow>
              </TableHeader>

              <TableBody>
                {result.items.map((verification) => (
                  <TableRow key={verification.id}>
                    <TableCell>
                      <div className="font-semibold">
                        {verification.tutorName}
                      </div>
                      <div className="mt-1 text-xs text-on-surface-variant">
                        {verification.tutorEmail}
                      </div>
                    </TableCell>

                    <TableCell>
                      <div>{verification.university}</div>
                      <div className="mt-1 text-xs text-on-surface-variant">
                        {verification.studentCode}
                      </div>
                    </TableCell>

                    <TableCell>
                      {verification.createdAtUtc
                        ? formatVietnamDateTime(verification.createdAtUtc)
                        : "—"}
                    </TableCell>

                    <TableCell>
                      <Badge
                        tone={VERIFICATION_STATUS_TONES[verification.status]}
                      >
                        {VERIFICATION_STATUS_LABELS[verification.status]}
                      </Badge>
                    </TableCell>

                    {status !== "Pending" ? (
                      <TableCell>
                        <div>{verification.reviewedByName || "—"}</div>
                        <div className="mt-1 text-xs text-on-surface-variant">
                          {verification.reviewedAtUtc
                            ? formatVietnamDateTime(verification.reviewedAtUtc)
                            : "—"}
                        </div>
                      </TableCell>
                    ) : null}

                    <TableCell className="text-right">
                      <button
                        type="button"
                        onClick={() => handleSelectVerification(verification)}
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

          {result.totalCount > 0 ? (
            <Pagination
              currentPage={page}
              totalPages={totalPages}
              totalItems={result.totalCount}
              pageSize={PAGE_SIZE}
              onPageChange={setPage}
            />
          ) : null}
        </>
      ) : null}

      <StudentVerificationDetailModal
        verificationId={selectedVerificationId}
        onClose={() => setSelectedVerificationId(null)}
        onResult={(message, role) => {
          setNotice({
            message,
            role,
          });
        }}
      />
    </div>
  );
}