"use client";

import Link from "next/link";
import { Badge, Button, Icons, OverflowMenu } from "@/components";
import { getMessageButtonLabel } from "@/lib/conversations-api";
import { formatVietnamDateTime } from "@/lib/datetime";
import { EDUCATION_LEVEL_LABELS } from "@/types/catalog";
import {
  TUTOR_APPLICATION_STATUS_LABELS,
  TUTOR_APPLICATION_STATUS_TONES,
  type ApplicationListItem,
} from "@/types/tutor-application";
import { formatFeeRange, formatJobArea } from "../../jobs/_lib/tutor-job-rules";
import {
  canViewJobFromApplication,
  canWithdrawApplication,
} from "../_lib/tutor-application-rules";

interface ApplicationCardProps {
  application: ApplicationListItem;
  isMessaging: boolean;
  onViewDetail: (application: ApplicationListItem) => void;
  onWithdraw: (application: ApplicationListItem) => void;
  onStartMessage: (application: ApplicationListItem) => void;
}

// SCR-TUT-06 [3] — Thẻ một phiếu ứng tuyển của gia sư (FR-09, FR-10)
export function ApplicationCard({
  application,
  isMessaging,
  onViewDetail,
  onWithdraw,
  onStartMessage,
}: ApplicationCardProps) {
  const { request } = application;
  const requestLabel = `${request.subjectName} · ${EDUCATION_LEVEL_LABELS[request.educationLevel]} · Học sinh lớp ${request.studentGradeLevel}`;
  const showWithdraw = canWithdrawApplication(application.status);
  const showViewJob = canViewJobFromApplication(application.status, application.requestAvailable);
  const messageLabel = getMessageButtonLabel(application.status, application.conversationId);

  return (
    <article className="rounded-2xl border border-slate-200/90 bg-surface-container-lowest p-4 shadow-sm space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={TUTOR_APPLICATION_STATUS_TONES[application.status]}>
            {TUTOR_APPLICATION_STATUS_LABELS[application.status]}
          </Badge>
          {!application.requestAvailable ? (
            <Badge tone="neutral">Tin không còn tuyển</Badge>
          ) : null}
        </div>
        <span className="text-xs text-on-surface-variant">
          Cập nhật {formatVietnamDateTime(application.updatedAtUtc)}
        </span>
      </div>

      <div className="space-y-1">
        <h2 className="text-base font-bold text-on-surface break-words">
          {request.title?.trim() || requestLabel}
        </h2>
        <p className="text-sm text-on-surface-variant break-words">
          {request.title?.trim() ? `${requestLabel} — ` : ""}
          {formatJobArea(request)} · {formatFeeRange(request.minFee, request.maxFee)}
        </p>
        <p className="text-sm text-on-surface-variant break-words">
          Hồ sơ: <span className="font-medium text-on-surface">{application.profileTitle}</span> ·
          Gửi {formatVietnamDateTime(application.createdAtUtc)}
        </p>
      </div>

      {/* Lịch và ghi chú dạy thử (FR-12) */}
      {application.status === "TrialInvited" &&
      (application.trialScheduledAtUtc || application.trialNote) ? (
        <div className="rounded-2xl border border-amber-200 bg-amber-100/60 p-3 flex items-start gap-2.5 text-sm text-amber-900">
          <span className="shrink-0 mt-0.5 text-amber-700" aria-hidden="true">
            <Icons.Clock />
          </span>
          <p className="min-w-0 flex-1 whitespace-pre-wrap break-words">
            {application.trialScheduledAtUtc ? (
              <span className="font-semibold">
                Dạy thử {formatVietnamDateTime(application.trialScheduledAtUtc)}
              </span>
            ) : (
              <span className="font-semibold">Thông tin dạy thử</span>
            )}
            {application.trialNote ? ` — ${application.trialNote}` : ""}
          </p>
        </div>
      ) : null}

      {/* Lý do từ chối / không nhận từ phụ huynh khi có (FR-11, FR-12) */}
      {(application.status === "Rejected" || application.status === "NotHired") &&
      application.decisionReason ? (
        <div className="rounded-2xl border border-error/30 bg-error-container/40 p-3 flex items-start gap-2.5 text-sm text-on-error-container">
          <span className="text-error shrink-0 mt-0.5" aria-hidden="true">
            <Icons.Alert />
          </span>
          <p className="min-w-0 flex-1 whitespace-pre-wrap break-words">
            <span className="font-semibold">Phụ huynh ghi: </span>
            {application.decisionReason}
          </p>
        </div>
      ) : null}

      <div
        role="group"
        aria-label={`Thao tác với phiếu ứng tuyển ${request.subjectName}`}
        className="flex flex-wrap items-center gap-2 pt-1"
      >
        {messageLabel ? (
          application.conversationId ? (
            <Link
              href={`/tutor/chat?c=${application.conversationId}`}
              className="inline-flex min-h-11 sm:min-h-0 items-center justify-center rounded-full bg-primary px-4 py-2 text-sm font-semibold text-on-primary shadow-sm hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              {messageLabel}
            </Link>
          ) : (
            <Button
              variant="primary"
              isLoading={isMessaging}
              onClick={() => onStartMessage(application)}
              className="min-h-11 sm:min-h-0"
            >
              {messageLabel}
            </Button>
          )
        ) : null}

        {showViewJob ? (
          <Link
            href={`/tutor/jobs/${application.requestId}`}
            className="inline-flex min-h-11 sm:min-h-0 items-center justify-center rounded-full border border-slate-300 bg-surface-container-lowest px-4 py-2 text-sm font-semibold text-on-surface hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            Xem tin
          </Link>
        ) : null}

        <Button
          variant="outline"
          onClick={() => onViewDetail(application)}
          className="min-h-11 sm:min-h-0"
        >
          Chi tiết phiếu
        </Button>

        {/* Phiếu Hired chưa có lộ trình: sang SCR-TUT-07 mở sẵn hộp thoại tạo (hành vi 5, BR-11) */}
        {application.status === "Hired" && application.roadmapId === null ? (
          <Link
            href={`/tutor/roadmaps?applicationId=${application.id}`}
            className="inline-flex min-h-11 sm:min-h-0 items-center justify-center rounded-full border border-slate-300 bg-surface-container-lowest px-4 py-2 text-sm font-semibold text-on-surface hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            Tạo lộ trình
          </Link>
        ) : null}

        {showWithdraw ? (
          <Button
            variant="outline"
            onClick={() => onWithdraw(application)}
            className="min-h-11 sm:min-h-0"
          >
            Rút phiếu
          </Button>
        ) : null}

        {/* Menu phụ: Báo cáo vi phạm có ở mọi phiếu (SCR-TUT-06 hành vi 1, SCR-COM-04) */}
        <OverflowMenu
          className="relative ml-auto"
          summaryClassName="list-none inline-flex h-11 w-11 sm:h-9 sm:w-9 items-center justify-center rounded-full text-lg font-bold text-on-surface-variant hover:bg-surface-container-low cursor-pointer [&::-webkit-details-marker]:hidden"
        >
          <Link
            href={`/tutor/reports/new?applicationId=${application.id}`}
            className="flex min-h-11 items-center rounded-xl px-3 text-sm font-medium text-error hover:bg-surface-container-low"
          >
            Báo cáo vi phạm
          </Link>
        </OverflowMenu>
      </div>
    </article>
  );
}
