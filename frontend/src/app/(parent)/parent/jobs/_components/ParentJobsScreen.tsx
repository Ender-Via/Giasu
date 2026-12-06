"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import {
  Badge, Button, ConfirmDialog, EmptyState, ErrorAlert, Icons, LoadingSpinner,
  NoticeBanner, Pagination, Select,
} from "@/components";
import { useNotice } from "@/lib/use-notice";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateFromUtc, formatVietnamDateTime } from "@/lib/datetime";
import { formatMoney } from "@/lib/format";
import { TEACHING_MODE_LABELS } from "@/types/catalog";

import { ACTION_LINK, PRIMARY_LINK, REQUEST_STATUS, requestHeading } from "../../_lib/parent-request-display";
import {
  type ParentRequest, type RequestStatus, useCloseParentRequest,
  useExtendParentRequest, useParentRequests, useParentStudents,
} from "../../_lib/parent-requests-api";

const PAGE_SIZE = 20;
const STATUSES = Object.keys(REQUEST_STATUS) as RequestStatus[];

function RequestCard({ request, onClose, onExtend, isExtending, disableExtend }: {
  request: ParentRequest;
  onClose: () => void;
  onExtend: () => void;
  isExtending: boolean;
  disableExtend: boolean;
}) {
  const state = REQUEST_STATUS[request.status];
  const canEdit = request.status === "PendingReview"
    || request.status === "Rejected"
    || request.status === "Recruiting";
  const teachingArea = request.teachingMode === "Online"
    ? "Trực tuyến"
    : [request.ward, request.province].filter(Boolean).join(", ");
  const eventTime = request.status === "PendingReview" ? request.submittedAtUtc : request.reviewedAtUtc;

  return (
    <article className="space-y-3 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4 shadow-sm">
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 className="break-words font-semibold text-on-surface">{requestHeading(request)}</h2>
          <p className="break-words text-sm text-on-surface-variant">
            {request.studentName} · Lớp {request.studentGradeLevel}
          </p>
        </div>
        <Badge tone={state.tone}>{state.label}</Badge>
      </header>
      {request.title && <p className="break-words text-sm font-medium">{request.title}</p>}
      <dl className="grid gap-2 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-on-surface-variant">Hình thức dạy</dt>
          <dd>{TEACHING_MODE_LABELS[request.teachingMode]}</dd>
        </div>
        {request.teachingMode !== "Online" && (
          <div>
            <dt className="text-on-surface-variant">Khu vực</dt>
            <dd className="break-words">{teachingArea || "—"}</dd>
          </div>
        )}
        <div>
          <dt className="text-on-surface-variant">Lịch học</dt>
          <dd>{request.sessionsPerWeek} buổi/tuần</dd>
        </div>
        <div>
          <dt className="text-on-surface-variant">Học phí</dt>
          <dd>{formatMoney(request.minFee)} – {formatMoney(request.maxFee)}/buổi</dd>
        </div>
        {eventTime && (
          <div>
            <dt className="text-on-surface-variant">{request.status === "PendingReview" ? "Gửi lúc" : "Xử lý lúc"}</dt>
            <dd>{formatVietnamDateTime(eventTime)}</dd>
          </div>
        )}
        {request.status === "Recruiting" && request.expiresAtUtc && (
          <div>
            <dt className="text-on-surface-variant">Hạn tuyển</dt>
            <dd>{formatVietnamDateTime(request.expiresAtUtc)}</dd>
          </div>
        )}
      </dl>
      {request.canExtend && request.expiresAtUtc && (
        <p className="text-sm font-semibold text-amber-800">
          Đã quá hạn từ {formatVietnamDateFromUtc(request.expiresAtUtc)}
        </p>
      )}
      {request.status === "Rejected" && request.rejectReason && (
        <p className="whitespace-pre-wrap break-words rounded-2xl bg-error-container/40 p-3 text-sm text-on-error-container">
          Lý do từ chối: {request.rejectReason}
        </p>
      )}
      {request.status === "Recruiting" && request.openApplicationCount > 0 && (
        <p className="text-sm text-on-surface-variant">{request.openApplicationCount} ứng viên đang chờ</p>
      )}
      {canEdit || request.status === "Hired" ? (
        <div className="flex flex-wrap gap-2">
          {(request.status === "Recruiting" || request.status === "Hired") && (
            <Link className={ACTION_LINK} href={"/parent/jobs/" + request.id}>
              Xem ứng viên
            </Link>
          )}
          {canEdit && (
            <Link className={ACTION_LINK} href={"/parent/jobs/" + request.id + "/edit"}>
              {request.status === "Rejected" ? "Sửa và gửi lại" : "Sửa"}
            </Link>
          )}
          {request.canExtend && (
            <Button
              className="min-h-11"
              onClick={onExtend}
              isLoading={isExtending}
              disabled={disableExtend}
              aria-label={"Gia hạn 30 ngày cho tin " + requestHeading(request) + " của " + request.studentName}
            >
              {isExtending ? "Đang gia hạn..." : "Gia hạn 30 ngày"}
            </Button>
          )}
          {request.status === "Recruiting" && (
            <Button variant="danger" className="min-h-11" onClick={onClose}>Đóng tin</Button>
          )}
        </div>
      ) : null}
    </article>
  );
}

export function ParentJobsScreen({
  initialStatus, initialMessage,
}: {
  initialStatus: RequestStatus | "";
  initialMessage?: string;
}) {
  const [status, setStatus] = useState(initialStatus);
  const [selectedStudentId, setSelectedStudentId] = useState("");
  const [page, setPage] = useState(1);
  const [selectedRequest, setSelectedRequest] = useState<ParentRequest | null>(null);
  const { notice, setNotice } = useNotice(
    initialMessage ? { message: initialMessage, role: "status" } : null,
  );
  useEffect(() => {
    if (!initialMessage) return;
    const url = new URL(window.location.href);
    if (url.searchParams.has("result")) {
      url.searchParams.delete("result");
      // Giữ bộ lọc, hash và state của Next; không remount làm mất banner vừa hiện.
      window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
    }
  }, [initialMessage]);

  const students = useParentStudents();
  const studentId = students.data?.some((student) => student.id === selectedStudentId) ? selectedStudentId : "";
  const hasStudents = Boolean(students.data?.length);
  const requests = useParentRequests({
    status: status || undefined,
    studentId: studentId || undefined,
    page,
    pageSize: PAGE_SIZE,
  }, hasStudents);
  const closeRequest = useCloseParentRequest();
  const extendRequest = useExtendParentRequest();
  const result = requests.data;
  const expiredCount = result?.items.filter((request) => request.canExtend).length ?? 0;
  const totalPages = Math.max(1, Math.ceil((result?.totalCount ?? 0) / PAGE_SIZE));

  async function extend(request: ParentRequest) {
    if (!request.canExtend || extendRequest.isPending || requests.isPlaceholderData) return;
    setNotice(null);
    try {
      const updated = await extendRequest.mutateAsync(request.id);
      setNotice({
        message: "Đã gia hạn tin đến " + formatVietnamDateFromUtc(updated.expiresAtUtc) + ".",
        role: "status",
      });
    } catch (error) {
      setNotice({ message: toApiError(error).message, role: "alert" });
    }
  }

  async function confirmClose() {
    if (!selectedRequest) return;
    try {
      await closeRequest.mutateAsync(selectedRequest.id);
      setSelectedRequest(null);
      if (status === "Recruiting" && page > 1 && result?.items.length === 1) setPage(page - 1);
      setNotice({ message: "Đã đóng tin.", role: "status" });
    } catch (error) {
      const apiError = toApiError(error);
      setSelectedRequest(null);
      setNotice({ message: apiError.message, role: "alert" });
      if (apiError.status === 409 || apiError.status === 404) void requests.refetch();
    }
  }

  return (
    <div className="space-y-6 py-8">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-on-surface">Tin tìm gia sư</h1>
          <p className="mt-1 text-sm text-on-surface-variant">Đăng và quản lý tin tìm gia sư cho học sinh của bạn.</p>
        </div>
        {hasStudents && <Link className={PRIMARY_LINK} href="/parent/jobs/new">+ Đăng tin</Link>}
      </header>
      {notice && <NoticeBanner {...notice} onClose={() => setNotice(null)} />}
      {students.isError && students.data && (
        <ErrorAlert title="Không thể làm mới" message="Đang hiển thị danh sách học sinh từ lần tải trước." onRetry={() => void students.refetch()} />
      )}
      {students.data === undefined ? (
        students.isError ? (
          <ErrorAlert message={toApiError(students.error).message} onRetry={() => void students.refetch()} />
        ) : <LoadingSpinner label="Đang tải học sinh..." />
      ) : !hasStudents ? (
        <div className="space-y-3 text-center">
          <EmptyState title="Bạn cần thêm học sinh trước khi đăng tin." message="Chọn học sinh cần tìm gia sư khi đăng tin." />
          <Link className={ACTION_LINK} href="/parent/students">Thêm học sinh</Link>
        </div>
      ) : (
        <>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Lọc tin theo trạng thái">
            {(["", ...STATUSES] as const).map((tab) => (
              <Button
                key={tab || "all"}
                className="min-h-11"
                variant={status === tab ? "primary" : "outline"}
                aria-pressed={status === tab}
                onClick={() => { setStatus(tab); setPage(1); }}
              >
                {tab ? REQUEST_STATUS[tab].label : "Tất cả"}
              </Button>
            ))}
          </div>
          {students.data.length >= 2 && (
            <div className="max-w-sm">
              <Select
                label="Học sinh"
                value={studentId}
                onChange={(event) => { setSelectedStudentId(event.target.value); setPage(1); }}
                options={[
                  { value: "", label: "Tất cả học sinh" },
                  ...students.data.map((student) => ({ value: student.id, label: student.fullName })),
                ]}
              />
            </div>
          )}
          {expiredCount > 0 && (status === "Recruiting" ? (
            <div
              className="flex min-h-11 w-full items-center gap-3 rounded-2xl border border-amber-200 bg-amber-100 px-4 py-3 text-left text-sm font-semibold text-amber-800"
            >
              <span className="shrink-0" aria-hidden="true"><Icons.Alert /></span>
              <span>{expiredCount} tin đã quá hạn. Bạn có thể gia hạn hoặc sửa tiêu chí.</span>

            </div>
          ) : (
            <button
              type="button"
              className="flex min-h-11 w-full items-center gap-3 rounded-2xl border border-amber-200 bg-amber-100 px-4 py-3 text-left text-sm font-semibold text-amber-800 hover:bg-amber-200 focus-visible:outline-2 focus-visible:outline-amber-700"
              onClick={() => {
                setStatus("Recruiting");
                setPage(1);
              }}
            >
              <span className="shrink-0" aria-hidden="true"><Icons.Alert /></span>
              <span>{expiredCount} tin đã quá hạn. Bạn có thể gia hạn hoặc sửa tiêu chí.</span>
              <span className="ml-auto shrink-0" aria-hidden="true">→</span>
            </button>
          )          )}
          {requests.isError && result && (
            <ErrorAlert title="Không thể làm mới" message="Đang hiển thị danh sách tin từ lần tải trước." onRetry={() => void requests.refetch()} />
          )}
          {result === undefined ? (
            requests.isError ? (
              <ErrorAlert message={toApiError(requests.error).message} onRetry={() => void requests.refetch()} />
            ) : <LoadingSpinner label="Đang tải tin tìm gia sư..." />
          ) : (
            <div aria-busy={requests.isFetching} className="space-y-3">
              {result.items.length ? result.items.map((request) => (
                <RequestCard
                  key={request.id}
                  request={request}
                  onClose={() => setSelectedRequest(request)}
                  onExtend={() => void extend(request)}
                  isExtending={extendRequest.isPending && extendRequest.variables === request.id}
                  disableExtend={extendRequest.isPending || requests.isPlaceholderData}
                />
              )) : !status && !studentId && page === 1 ? (
                <div className="space-y-3 text-center">
                  <EmptyState title="Bạn chưa đăng tin nào." message="Đăng tin để tìm gia sư phù hợp với học sinh." />
                  <Link className={ACTION_LINK} href="/parent/jobs/new">Đăng tin</Link>
                </div>
              ) : (
                <EmptyState title="Không có tin nào ở trạng thái này." message="Chọn trạng thái hoặc học sinh khác để xem tin." />
              )}
              {totalPages > 1 && (
                <Pagination
                  currentPage={result.page}
                  totalPages={totalPages}
                  totalItems={result.totalCount}
                  pageSize={PAGE_SIZE}
                  onPageChange={(nextPage) => { if (!requests.isPlaceholderData) setPage(nextPage); }}
                />
              )}
            </div>
          )}
        </>
      )}
      {selectedRequest && (
        <ConfirmDialog
          isOpen
          variant="danger"
          title={"Đóng tin " + requestHeading(selectedRequest) + " cho " + selectedRequest.studentName + "?"}
          message="Tin ngừng nhận ứng tuyển, các ứng viên đang chờ sẽ được báo không được nhận. Tin đã đóng không mở lại được."
          confirmText="Đóng tin"
          onClose={() => setSelectedRequest(null)}
          onConfirm={confirmClose}
          isLoading={closeRequest.isPending}
        />
      )}
    </div>
  );
}
