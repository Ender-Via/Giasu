"use client";

import { useEffect, useState } from "react";
import { SessionSummaryBar } from "@/components/SessionSummaryBar";
import {
  ApiErrorAlert, Badge, Button, ConfirmDialog, EmptyState, ErrorAlert, LoadingSpinner,
  NoticeBanner, Pagination, Select, Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components";
import { useAuth } from "@/context/AuthContext";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import { useNotice } from "@/lib/use-notice";
import {
  RESCHEDULE_STATUS_LABELS,
  RESCHEDULE_STATUS_TONES,
  SESSION_STATUSES,
  SESSION_STATUS_LABELS,
  SESSION_STATUS_TONES,
  UNDERSTANDING_LEVEL_LABELS,
  type ClassSessionItem, type RescheduleRequestItem, type SessionStatus,
} from "@/types/class-session";
import type { RoadmapDetail } from "@/types/learning-roadmap";
import {
  fetchLatestScheduledSession,
  SESSION_PAGE_SIZE,
  useClassSessions,
  useSessionAction,
  type SessionAction,
} from "../_lib/class-sessions";
import { SECOND_RESCHEDULE_WARNING, SessionActionDialog } from "./SessionActionDialog";

type Confirmation = {
  action: SessionAction;
  title: string;
  message: string;
  confirmText: string;
  danger?: boolean;
};
type Dialog =
  | { kind: "form"; action: "dispute" | "propose"; session: ClassSessionItem }
  | { kind: "confirm"; confirmation: Confirmation };

const statusOptions = SESSION_STATUSES.map((value) => ({
  value,
  label: SESSION_STATUS_LABELS[value],
}));

const TWO_HOURS_MS = 2 * 60 * 60 * 1000;

function canRequestReschedule(session: ClassSessionItem, now: number) {
  return session.status === "Scheduled" &&
    Date.parse(session.scheduledStartAtUtc) - now >= TWO_HOURS_MS &&
    !session.rescheduleRequests.some((request) => request.status === "Pending");
}

function timeRange(start: string, end: string) {
  return `${formatVietnamDateTime(start)} – ${formatVietnamDateTime(end)}`;
}

function LessonNotes({ session }: { session: ClassSessionItem }) {
  const level = session.understandingLevel;
  return (
    <div className="space-y-1 whitespace-pre-wrap break-words">
      <p><strong>Nội dung đã dạy:</strong> {session.taughtContent ?? "—"}</p>
      <p><strong>Bài tập:</strong> {session.homework ?? "—"}</p>
      <p>
        <strong>Tiếp thu:</strong>{" "}
        {level === null ? "—" : `${level}/5 · ${UNDERSTANDING_LEVEL_LABELS[level]}`}
      </p>
      {session.tutorNote && <p><strong>Nhận xét:</strong> {session.tutorNote}</p>}
      {session.disputeReason && <p><strong>Lý do khiếu nại:</strong> {session.disputeReason}</p>}
    </div>
  );
}

function RescheduleHistory({ session, userId }: { session: ClassSessionItem; userId?: string }) {
  if (!session.rescheduleRequests.length) return <p>Chưa có đề nghị đổi lịch.</p>;

  return (
    <ul className="space-y-2">
      {session.rescheduleRequests.map((request) => (
        <li key={request.id} className="space-y-1 break-words">
          <p className="font-semibold">
            {request.requestedBy === userId ? "Phụ huynh" : "Gia sư"}{" "}
            <Badge tone={RESCHEDULE_STATUS_TONES[request.status]}>
              {RESCHEDULE_STATUS_LABELS[request.status]}
            </Badge>
          </p>
          <p>{timeRange(request.proposedStartAtUtc, request.proposedEndAtUtc)}</p>
          <p className="whitespace-pre-wrap">{request.reason}</p>
        </li>
      ))}
    </ul>
  );
}

function SessionActions({
  session, canPropose, disabled, open, respond,
}: {
  session: ClassSessionItem;
  canPropose: boolean;
  disabled: boolean;
  open: (kind: "confirm" | "dispute" | "propose") => void;
  respond: (kind: "accept" | "reject", request: RescheduleRequestItem) => void;
}) {
  const request = session.rescheduleRequests.find((item) => item.status === "Pending" && item.canRespond);

  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label="Thao tác buổi học">
      {session.canConfirm && (
        <Button
          size="sm"
          className="min-h-11"
          disabled={disabled}
          onClick={() => open("confirm")}
        >
          {session.status === "Disputed" ? "Xác nhận lại" : "Xác nhận"}
        </Button>
      )}
      {session.canDispute && (
        <Button
          size="sm"
          className="min-h-11"
          variant="outline"
          disabled={disabled}
          onClick={() => open("dispute")}
        >
          Khiếu nại
        </Button>
      )}
      {canPropose && (
        <Button
          size="sm"
          className="min-h-11"
          variant="outline"
          disabled={disabled}
          onClick={() => open("propose")}
        >
          Đề nghị đổi lịch
        </Button>
      )}
      {request && (
        <>
          <Button
            size="sm"
            className="min-h-11"
            disabled={disabled}
            onClick={() => respond("accept", request)}
          >
            Chấp nhận
          </Button>
          <Button
            size="sm"
            className="min-h-11"
            variant="outline"
            disabled={disabled}
            onClick={() => respond("reject", request)}
          >
            Từ chối
          </Button>
        </>
      )}
    </div>
  );
}

export function ParentSessionsTab({ roadmap }: { roadmap: RoadmapDetail }) {
  const { user } = useAuth();
  const [status, setStatus] = useState<SessionStatus | "">("");
  const [page, setPage] = useState(1);
  const [now, setNow] = useState(Date.now);
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const [checkingSession, setCheckingSession] = useState(false);
  const [submitError, setSubmitError] = useState<unknown>(null);
  const { notice, showSuccess, showError, clear } = useNotice();
  const query = useClassSessions(roadmap.id, status, page);
  const mutation = useSessionAction(roadmap.id);

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer);
  }, []);

  function openDialog(next: Dialog) {
    setSubmitError(null);
    setDialog(next);
  }

  function openAction(kind: "confirm" | "dispute" | "propose", session: ClassSessionItem) {
    if (kind !== "confirm") {
      openDialog({ kind: "form", action: kind, session });
      return;
    }
    openDialog({
      kind: "confirm",
      confirmation: {
        action: { kind, id: session.id },
        title: "Xác nhận buổi học",
        message: `Xác nhận buổi học ngày ${formatVietnamDateTime(session.scheduledStartAtUtc)} đã diễn ra? Buổi đã hoàn thành sẽ được tính vào kỳ học phí tháng.`,
        confirmText: "Xác nhận",
      },
    });
  }

  function respond(kind: "accept" | "reject", request: RescheduleRequestItem) {
    openDialog({
      kind: "confirm",
      confirmation: {
        action: { kind, id: request.id },
        title: kind === "accept" ? "Chấp nhận đổi lịch" : "Từ chối đổi lịch",
        message: kind === "accept"
          ? `Chấp nhận đổi buổi học sang ${timeRange(request.proposedStartAtUtc, request.proposedEndAtUtc)}?`
          : "Từ chối đề nghị đổi lịch, giữ nguyên giờ cũ?",
        confirmText: kind === "accept" ? "Chấp nhận" : "Từ chối",
      },
    });
  }

  function closeDialog() {
    setDialog(null);
    setSubmitError(null);
  }

  async function execute(action: SessionAction) {
    setSubmitError(null);
    clear();
    try {
      const message = await mutation.mutateAsync(action);
      closeDialog();
      showSuccess(message);
    } catch (error) {
      const apiError = toApiError(error);
      if (apiError.status === 404 || apiError.status === 409) {
        closeDialog();
        showError(apiError.message);
      } else {
        setSubmitError(error);
      }
    }
  }

  async function submitForm(action: SessionAction) {
    if (action.kind !== "propose") {
      await execute(action);
      return;
    }

    setSubmitError(null);
    setCheckingSession(true);
    try {
      const latest = await fetchLatestScheduledSession(roadmap.id, action.id);
      if (!latest || !canRequestReschedule(latest, Date.now())) {
        closeDialog();
        showError("Buổi học không còn đổi lịch được. Vui lòng kiểm tra lịch mới nhất.");
        void query.refetch();
        return;
      }
      if (latest.myRescheduleCount === 0) {
        await execute(action);
        return;
      }

      openDialog({
        kind: "confirm",
        confirmation: {
          action,
          title: "Xác nhận hủy buổi học",
          message: SECOND_RESCHEDULE_WARNING,
          confirmText: "Xác nhận hủy buổi học",
          danger: true,
        },
      });
    } catch (error) {
      const apiError = toApiError(error);
      if (apiError.status === 404 || apiError.status === 409) {
        closeDialog();
        showError(apiError.message);
        void query.refetch();
      } else {
        setSubmitError(error);
      }
    } finally {
      setCheckingSession(false);
    }
  }

  function rowActions(session: ClassSessionItem) {
    const canPropose = roadmap.status === "Active" && canRequestReschedule(session, now);

    return (
      <SessionActions
        session={session}
        canPropose={canPropose}
        disabled={query.isPlaceholderData || checkingSession || mutation.isPending}
        open={(kind) => openAction(kind, session)}
        respond={respond}
      />
    );
  }

  const data = query.data;
  const totalPages = data && Math.ceil(data.totalCount / SESSION_PAGE_SIZE);
  const listError = query.isError ? toApiError(query.error) : null;
  const inaccessible = listError?.status === 404 || listError?.status === 403;
  const items = inaccessible ? [] : data?.items;

  return (
    <section className="space-y-4" aria-label="Buổi học và xác nhận">
      {!inaccessible && data?.summary && <SessionSummaryBar summary={data.summary} />}
      {notice && <NoticeBanner {...notice} onClose={clear} />}
      <p className="rounded-xl bg-primary/5 p-4 text-sm">
        Phụ huynh có 48 giờ để xác nhận hoặc khiếu nại, tính từ thời điểm muộn hơn giữa giờ kết thúc
        và giờ gia sư ghi nhận buổi học. Sau đó, hệ thống tự xác nhận buổi vẫn còn chờ.
      </p>
      <div className="w-full sm:w-64">
        <Select
          label="Trạng thái buổi học"
          value={status}
          options={[{ value: "", label: "Tất cả" }, ...statusOptions]}
          onChange={(event) => {
            setStatus(event.target.value as SessionStatus | "");
            setPage(1);
          }}
        />
      </div>
      {listError && <ErrorAlert message={listError.message} onRetry={() => void query.refetch()} />}
      {query.isPending && <LoadingSpinner label="Đang tải buổi học…" />}
      {!inaccessible && items?.length === 0 && (
        <>
          <EmptyState title={page > 1
            ? "Không có buổi học trên trang này."
            : status ? "Không có buổi học ở trạng thái này." : "Chưa có buổi học nào được ghi nhận."}
          />
          {page > 1 && (
            <Button className="min-h-11" variant="outline" onClick={() => setPage(page - 1)}>
              Về trang trước
            </Button>
          )}
        </>
      )}
      {!!items?.length && (
        <div aria-busy={query.isFetching}>
          <ul className="space-y-3 xl:hidden">
            {items.map((session) => (
              <li key={session.id} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4">
                <p className="font-semibold">{timeRange(session.scheduledStartAtUtc, session.scheduledEndAtUtc)}</p>
                <Badge tone={SESSION_STATUS_TONES[session.status]}>{SESSION_STATUS_LABELS[session.status]}</Badge>
                <LessonNotes session={session} />
                <div>
                  <p className="font-semibold">Đổi lịch</p>
                  <RescheduleHistory session={session} userId={user?.userId} />
                </div>
                {rowActions(session)}
              </li>
            ))}
          </ul>
          <div className="hidden xl:block">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Thời gian</TableHead>
                  <TableHead>Trạng thái</TableHead>
                  <TableHead>Nội dung buổi học</TableHead>
                  <TableHead>Đổi lịch</TableHead>
                  <TableHead>Thao tác</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {items.map((session) => (
                  <TableRow key={session.id}>
                    <TableCell>{timeRange(session.scheduledStartAtUtc, session.scheduledEndAtUtc)}</TableCell>
                    <TableCell>
                      <Badge tone={SESSION_STATUS_TONES[session.status]}>{SESSION_STATUS_LABELS[session.status]}</Badge>
                    </TableCell>
                    <TableCell className="max-w-xs"><LessonNotes session={session} /></TableCell>
                    <TableCell className="max-w-xs"><RescheduleHistory session={session} userId={user?.userId} /></TableCell>
                    <TableCell>{rowActions(session)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </div>
      )}
      {!inaccessible && data && totalPages && totalPages > 1 ? (
        <Pagination
          currentPage={page}
          pageSize={SESSION_PAGE_SIZE}
          totalItems={data.totalCount}
          totalPages={totalPages}
          onPageChange={setPage}
        />
      ) : null}
      {dialog?.kind === "form" && (
        <SessionActionDialog
          kind={dialog.action}
          sessionId={dialog.session.id}
          secondRequest={dialog.action === "propose" && dialog.session.myRescheduleCount >= 1}
          roadmap={roadmap}
          error={submitError}
          pending={checkingSession || mutation.isPending}
          onClose={closeDialog}
          onSubmit={submitForm}
        />
      )}
      {dialog?.kind === "confirm" && (
        <ConfirmDialog
          isOpen
          title={dialog.confirmation.title}
          message={(
            <>
              <ApiErrorAlert error={submitError} className="mb-3" />
              <p>{dialog.confirmation.message}</p>
            </>
          )}
          confirmText={dialog.confirmation.confirmText}
          variant={dialog.confirmation.danger ? "danger" : "primary"}
          isLoading={mutation.isPending}
          onClose={closeDialog}
          onConfirm={() => execute(dialog.confirmation.action)}
        />
      )}
    </section>
  );
}
