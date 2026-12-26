"use client";

import { useState } from "react";
import { SessionSummaryBar } from "@/components/SessionSummaryBar";
import {
  ApiErrorAlert,
  Badge,
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorAlert,
  LoadingSpinner,
  Pagination,
  Select,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components";
import { useAuth } from "@/context/AuthContext";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime, formatVietnamTime } from "@/lib/datetime";
import {
  RESCHEDULE_STATUS_LABELS,
  RESCHEDULE_STATUS_TONES,
  SESSION_STATUSES,
  SESSION_STATUS_LABELS,
  SESSION_STATUS_TONES,
  UNDERSTANDING_LEVEL_LABELS,
  type ClassSessionItem,
  type RescheduleOutcome,
  type RescheduleRequestItem,
  type SessionStatus,
} from "@/types/class-session";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import {
  SESSIONS_PAGE_SIZE,
  canProposeReschedule,
  parseSessionStatus,
} from "../_lib/class-session-rules";
import {
  useCancelSession,
  useClassSessions,
  useGenerateSessions,
  useRespondReschedule,
} from "../_lib/class-sessions-api";
import { RecordSessionModal } from "./RecordSessionModal";
import { RescheduleModal } from "./RescheduleModal";
import { ScheduleSessionModal } from "./ScheduleSessionModal";

const STATUS_OPTIONS = SESSION_STATUSES.map((status) => ({
  value: status,
  label: SESSION_STATUS_LABELS[status],
}));

type RecordTarget = { session: ClassSessionItem | null } | null;
type RespondTarget = { request: RescheduleRequestItem; accept: boolean } | null;

interface SessionsTabProps {
  roadmap: RoadmapDetail;
  onSuccess: (message: string) => void;
}

// SCR-TUT-08 [5] — Tab "Buổi học & Đổi lịch" (FR-18, FR-19 phần hủy buổi khiếu nại, FR-20)
export function SessionsTab({ roadmap, onSuccess }: SessionsTabProps) {
  const [status, setStatus] = useState<SessionStatus | "">("");
  const [page, setPage] = useState(1);
  const [recordTarget, setRecordTarget] = useState<RecordTarget>(null);
  const [isScheduleOpen, setIsScheduleOpen] = useState(false);
  const [rescheduleTarget, setRescheduleTarget] = useState<ClassSessionItem | null>(null);
  const [respondTarget, setRespondTarget] = useState<RespondTarget>(null);
  const [cancelTarget, setCancelTarget] = useState<ClassSessionItem | null>(null);

  const isActive = roadmap.status === "Active";
  const params = { ...(status ? { status } : {}), page, pageSize: SESSIONS_PAGE_SIZE };
  const { data, isPending, isError, isFetching, error, refetch } = useClassSessions(roadmap.id, params);
  const generateMutation = useGenerateSessions(roadmap.id);
  const respondMutation = useRespondReschedule();
  const cancelMutation = useCancelSession();

  const totalPages = data ? Math.max(1, Math.ceil(data.totalCount / SESSIONS_PAGE_SIZE)) : 1;
  const currentPage = Math.min(page, totalPages);
  // Trang đang xem vượt số trang (vừa lọc hay dữ liệu ít đi) thì chuyển về trang cuối
  if (data && currentPage !== page) setPage(currentPage);

  function generate() {
    generateMutation.mutate(undefined, {
      onSuccess: (result) => {
        const count = result?.createdCount ?? 0;
        onSuccess(
          count > 0
            ? `Đã tạo thêm ${count} buổi học theo lịch.`
            : "Không có buổi học mới: các khung giờ trong 4 tuần tới đã có lịch."
        );
      },
    });
  }

  function handleRescheduleDone(outcome: RescheduleOutcome | null) {
    setRescheduleTarget(null);
    onSuccess(
      outcome?.outcome === "SessionCancelled"
        ? "Buổi học đã chuyển sang Đã hủy. Hãy trao đổi với phụ huynh để sắp xếp lại."
        : "Đã gửi đề nghị đổi lịch cho phụ huynh."
    );
  }

  function confirmRespond() {
    if (!respondTarget) return;
    const { request, accept } = respondTarget;
    respondMutation.mutate(
      { requestId: request.id, accept },
      {
        onSuccess: () => {
          setRespondTarget(null);
          onSuccess(accept ? "Đã chấp nhận đổi lịch buổi học." : "Đã từ chối đề nghị đổi lịch.");
        },
      }
    );
  }

  function confirmCancel() {
    if (!cancelTarget) return;
    cancelMutation.mutate(cancelTarget.id, {
      onSuccess: () => {
        setCancelTarget(null);
        onSuccess("Đã hủy buổi học đang khiếu nại.");
      },
    });
  }

  const handlers: SessionHandlers = {
    roadmap,
    onRecord: (session) => setRecordTarget({ session }),
    onReschedule: (session) => setRescheduleTarget(session),
    onRespond: (request, accept) => {
      respondMutation.reset();
      setRespondTarget({ request, accept });
    },
    onCancel: (session) => {
      cancelMutation.reset();
      setCancelTarget(session);
    },
  };

  const items = data?.items ?? [];

  return (
    <section className="space-y-4" aria-label="Buổi học và đổi lịch">
      {data?.summary && <SessionSummaryBar summary={data.summary} />}
      {!isActive ? (
        <div
          role="note"
          className="rounded-2xl border border-slate-200 bg-surface-container-low p-4 text-sm text-on-surface-variant"
        >
          Lộ trình cần được phụ huynh đồng ý trước khi lên lịch hoặc ghi nhận buổi học.
        </div>
      ) : null}

      <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
        <div className="w-full sm:max-w-xs">
          <Select
            label="Trạng thái"
            options={[{ value: "", label: "Tất cả" }, ...STATUS_OPTIONS]}
            value={status}
            onChange={(event) => {
              setStatus(parseSessionStatus(event.target.value));
              setPage(1);
            }}
          />
        </div>
        {isActive ? (
          <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
            <Button
              variant="outline"
              onClick={generate}
              isLoading={generateMutation.isPending}
              className="min-h-11 sm:min-h-0"
            >
              Sinh thêm 4 tuần lịch
            </Button>
            <Button variant="outline" onClick={() => setIsScheduleOpen(true)} className="min-h-11 sm:min-h-0">
              + Lên lịch buổi
            </Button>
            <Button
              variant="primary"
              onClick={() => setRecordTarget({ session: null })}
              className="min-h-11 sm:min-h-0"
            >
              + Ghi nhận buổi học
            </Button>
          </div>
        ) : null}
      </div>

      {generateMutation.isError ? <ApiErrorAlert error={generateMutation.error} /> : null}

      {isPending ? (
        <LoadingSpinner label="Đang tải buổi học..." />
      ) : !data ? (
        <ErrorAlert
          title="Không tải được buổi học"
          message={toApiError(error).message}
          onRetry={() => void refetch()}
        />
      ) : (
        <>
          {isError && !isFetching ? (
            <ErrorAlert
              title="Không làm mới được buổi học"
              message={toApiError(error).message}
              onRetry={() => void refetch()}
            />
          ) : null}
          {items.length === 0 ? (
            <EmptyState
              title="Chưa có buổi học nào."
              message={
                status
                  ? "Không có buổi học nào ở trạng thái này."
                  : isActive
                    ? "Bấm \"Sinh thêm 4 tuần lịch\" hoặc \"+ Lên lịch buổi\" để tạo lịch học."
                    : "Buổi học sẽ được tạo khi phụ huynh đồng ý lộ trình."
              }
            />
          ) : (
            <>
              {/* Bảng trên màn rộng */}
              <div className="hidden xl:block">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Thời gian</TableHead>
                      <TableHead>Trạng thái</TableHead>
                      <TableHead>Nội dung dạy</TableHead>
                      <TableHead>Tiếp thu</TableHead>
                      <TableHead>Đổi lịch</TableHead>
                      <TableHead className="text-right">Thao tác</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {items.map((session) => (
                      <TableRow key={session.id}>
                        <TableCell className="align-top whitespace-nowrap">
                          <SessionTime session={session} />
                        </TableCell>
                        <TableCell className="align-top">
                          <SessionStatusBadge status={session.status} />
                        </TableCell>
                        <TableCell className="align-top max-w-xs">
                          <SessionContent session={session} />
                        </TableCell>
                        <TableCell className="align-top whitespace-nowrap">
                          <UnderstandingText level={session.understandingLevel} />
                        </TableCell>
                        <TableCell className="align-top max-w-xs">
                          <RescheduleRequests session={session} handlers={handlers} />
                        </TableCell>
                        <TableCell className="align-top">
                          <SessionActions session={session} handlers={handlers} />
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>

              {/* Thẻ trên màn hẹp */}
              <ul className="space-y-3 xl:hidden">
                {items.map((session) => (
                  <li
                    key={session.id}
                    className="rounded-2xl border border-slate-200/90 bg-surface-container-lowest p-4 shadow-sm space-y-3"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <SessionTime session={session} />
                      <SessionStatusBadge status={session.status} />
                    </div>
                    <SessionContent session={session} />
                    {session.understandingLevel !== null ? (
                      <p className="text-sm text-on-surface-variant">
                        Tiếp thu: <UnderstandingText level={session.understandingLevel} />
                      </p>
                    ) : null}
                    <RescheduleRequests session={session} handlers={handlers} />
                    <SessionActions session={session} handlers={handlers} />
                  </li>
                ))}
              </ul>
            </>
          )}
          {totalPages > 1 ? (
            <Pagination
              currentPage={currentPage}
              totalPages={totalPages}
              totalItems={data.totalCount}
              pageSize={SESSIONS_PAGE_SIZE}
              onPageChange={setPage}
            />
          ) : null}
        </>
      )}

      <RecordSessionModal
        isOpen={recordTarget !== null}
        roadmap={roadmap}
        session={recordTarget?.session ?? null}
        onClose={() => setRecordTarget(null)}
        onRecorded={() => {
          setRecordTarget(null);
          onSuccess("Đã ghi nhận buổi học và gửi phụ huynh xác nhận.");
        }}
      />
      <ScheduleSessionModal
        isOpen={isScheduleOpen}
        roadmap={roadmap}
        onClose={() => setIsScheduleOpen(false)}
        onScheduled={() => {
          setIsScheduleOpen(false);
          onSuccess("Đã lên lịch buổi học.");
        }}
      />
      <RescheduleModal
        roadmap={roadmap}
        session={rescheduleTarget}
        onClose={() => setRescheduleTarget(null)}
        onDone={handleRescheduleDone}
      />

      <ConfirmDialog
        isOpen={respondTarget !== null}
        onClose={() => setRespondTarget(null)}
        onConfirm={confirmRespond}
        isLoading={respondMutation.isPending}
        variant={respondTarget?.accept === false ? "warning" : "primary"}
        title={respondTarget?.accept === false ? "Từ chối đổi lịch?" : "Chấp nhận đổi lịch?"}
        confirmText={respondTarget?.accept === false ? "Từ chối" : "Chấp nhận"}
        message={
          <div className="space-y-3 text-left">
            <p>
              {respondTarget?.accept === false
                ? "Từ chối đề nghị đổi lịch, giữ nguyên giờ cũ?"
                : respondTarget
                  ? `Chấp nhận đổi buổi học sang ${formatRange(
                      respondTarget.request.proposedStartAtUtc,
                      respondTarget.request.proposedEndAtUtc
                    )}?`
                  : ""}
            </p>
            {respondMutation.isError ? <ApiErrorAlert error={respondMutation.error} /> : null}
          </div>
        }
      />
      <ConfirmDialog
        isOpen={cancelTarget !== null}
        onClose={() => setCancelTarget(null)}
        onConfirm={confirmCancel}
        isLoading={cancelMutation.isPending}
        variant="danger"
        title="Hủy buổi học?"
        confirmText="Hủy buổi học"
        cancelText="Quay lại"
        message={
          <div className="space-y-3 text-left">
            <p>Hủy buổi học đang khiếu nại này? Buổi đã hủy sẽ không tính vào học phí.</p>
            {cancelMutation.isError ? <ApiErrorAlert error={cancelMutation.error} /> : null}
          </div>
        }
      />
    </section>
  );
}

// ── Các phần của một buổi học, dùng chung cho bảng và thẻ ─────────────────────────────────────

interface SessionHandlers {
  roadmap: RoadmapDetail;
  onRecord: (session: ClassSessionItem) => void;
  onReschedule: (session: ClassSessionItem) => void;
  onRespond: (request: RescheduleRequestItem, accept: boolean) => void;
  onCancel: (session: ClassSessionItem) => void;
}

function formatRange(startUtc: string, endUtc: string): string {
  return `${formatVietnamDateTime(startUtc)} – ${formatVietnamTime(endUtc)}`;
}

function SessionTime({ session }: { session: ClassSessionItem }) {
  return (
    <p className="text-sm font-semibold text-on-surface">
      {formatRange(session.scheduledStartAtUtc, session.scheduledEndAtUtc)}
    </p>
  );
}

function SessionStatusBadge({ status }: { status: SessionStatus }) {
  return <Badge tone={SESSION_STATUS_TONES[status]}>{SESSION_STATUS_LABELS[status]}</Badge>;
}

function UnderstandingText({ level }: { level: number | null }) {
  if (level === null) return <span className="text-on-surface-variant">—</span>;
  return (
    <span>
      {level}/5 · {UNDERSTANDING_LEVEL_LABELS[level] ?? ""}
    </span>
  );
}

function SessionContent({ session }: { session: ClassSessionItem }) {
  if (!session.taughtContent && !session.disputeReason) {
    return <p className="text-sm text-on-surface-variant">Chưa ghi nhận</p>;
  }
  return (
    <div className="space-y-1 text-sm">
      {session.taughtContent ? (
        <p className="whitespace-pre-wrap break-words line-clamp-4">{session.taughtContent}</p>
      ) : null}
      {session.homework ? (
        <p className="whitespace-pre-wrap break-words text-on-surface-variant">
          <span className="font-semibold">Bài tập: </span>
          {session.homework}
        </p>
      ) : null}
      {session.tutorNote ? (
        <p className="whitespace-pre-wrap break-words text-on-surface-variant">
          <span className="font-semibold">Nhận xét: </span>
          {session.tutorNote}
        </p>
      ) : null}
      {session.disputeReason ? (
        <p className="whitespace-pre-wrap break-words text-error">
          <span className="font-semibold">Lý do khiếu nại: </span>
          {session.disputeReason}
        </p>
      ) : null}
    </div>
  );
}

function RescheduleRequests({ session, handlers }: { session: ClassSessionItem; handlers: SessionHandlers }) {
  const { user } = useAuth();
  if (session.rescheduleRequests.length === 0) {
    return <span className="hidden xl:inline text-sm text-on-surface-variant">—</span>;
  }
  return (
    <ul className="space-y-2">
      {session.rescheduleRequests.map((request) => (
        <li key={request.id} className="rounded-xl bg-surface-container-low p-3 text-sm space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold">
              {request.requestedBy === user?.userId ? "Bạn đề nghị" : "Phụ huynh đề nghị"}
            </span>
            <Badge size="sm" tone={RESCHEDULE_STATUS_TONES[request.status]}>
              {RESCHEDULE_STATUS_LABELS[request.status]}
            </Badge>
          </div>
          <p>Sang {formatRange(request.proposedStartAtUtc, request.proposedEndAtUtc)}</p>
          <p className="whitespace-pre-wrap break-words text-on-surface-variant">Lý do: {request.reason}</p>
          {request.canRespond ? (
            <div className="flex flex-wrap gap-2 pt-1">
              <Button size="sm" variant="primary" onClick={() => handlers.onRespond(request, true)} className="min-h-11 sm:min-h-0">
                Chấp nhận
              </Button>
              <Button size="sm" variant="outline" onClick={() => handlers.onRespond(request, false)} className="min-h-11 sm:min-h-0">
                Từ chối
              </Button>
            </div>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

function SessionActions({ session, handlers }: { session: ClassSessionItem; handlers: SessionHandlers }) {
  const canReschedule = canProposeReschedule(session, handlers.roadmap);
  if (!session.canRecord && !session.canCancel && !canReschedule) return null;
  return (
    <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap xl:justify-end">
      {session.canRecord ? (
        <Button size="sm" variant="primary" onClick={() => handlers.onRecord(session)} className="min-h-11 sm:min-h-0">
          Ghi nhận
        </Button>
      ) : null}
      {canReschedule ? (
        <Button size="sm" variant="outline" onClick={() => handlers.onReschedule(session)} className="min-h-11 sm:min-h-0">
          Đổi lịch
        </Button>
      ) : null}
      {session.canCancel ? (
        <Button size="sm" variant="danger" onClick={() => handlers.onCancel(session)} className="min-h-11 sm:min-h-0">
          Hủy buổi
        </Button>
      ) : null}
    </div>
  );
}
