"use client";

import Link from "next/link";
import { useState } from "react";

import {
  Badge, Button, ConfirmDialog, EmptyState, ErrorAlert, LoadingSpinner,
  NoticeBanner, Pagination, Select,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import { formatMoney } from "@/lib/format";
import { TEACHING_MODE_LABELS } from "@/types/catalog";

import { ACTION_LINK, PRIMARY_LINK, REQUEST_STATUS, requestHeading } from "../../_lib/parent-request-display";
import {
  type ParentRequest, type RequestStatus, useCloseParentRequest,
  useParentRequests, useParentStudents,
} from "../../_lib/parent-requests-api";

const PAGE_SIZE = 20;
const STATUSES = Object.keys(REQUEST_STATUS) as RequestStatus[];

function RequestCard({ request, onClose }: { request: ParentRequest; onClose: () => void }) {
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
      {request.status === "Rejected" && request.rejectReason && (
        <p className="whitespace-pre-wrap break-words rounded-2xl bg-error-container/40 p-3 text-sm text-on-error-container">
          Lý do từ chối: {request.rejectReason}
        </p>
      )}
      {request.status === "Recruiting" && request.openApplicationCount > 0 && (
        <p className="text-sm text-on-surface-variant">{request.openApplicationCount} ứng viên đang chờ</p>
      )}
      {canEdit && (
        <div className="flex flex-wrap gap-2">
          <Link className={ACTION_LINK} href={"/parent/jobs/" + request.id + "/edit"}>
            {request.status === "Rejected" ? "Sửa và gửi lại" : "Sửa"}
          </Link>
          {request.status === "Recruiting" && (
            <Button variant="danger" className="min-h-11" onClick={onClose}>Đóng tin</Button>
          )}
        </div>
      )}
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
  const [notice, setNotice] = useState<{ message: string; role: "status" | "alert" } | null>(
    initialMessage ? { message: initialMessage, role: "status" } : null,
  );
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
  const result = requests.data;
  const totalPages = Math.max(1, Math.ceil((result?.totalCount ?? 0) / PAGE_SIZE));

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
                <RequestCard key={request.id} request={request} onClose={() => setSelectedRequest(request)} />
              )) : !status && !studentId && page === 1 ? (
                <div className="space-y-3 text-center">
                  <EmptyState title="Bạn chưa đăng tin nào." message="Đăng tin để tìm gia sư phù hợp với học sinh." />
                  <Link className={ACTION_LINK} href="/parent/jobs/new">Đăng tin</Link>
                </div>
              ) : (
                <EmptyState title="Không có tin nào ở bộ lọc này." message="Chọn trạng thái hoặc học sinh khác để xem tin." />
              )}
              {result.totalCount > 0 && (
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
