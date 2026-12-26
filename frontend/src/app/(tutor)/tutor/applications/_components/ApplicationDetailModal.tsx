"use client";

import { Badge, Button, ErrorAlert, LoadingSpinner, Modal } from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import { EDUCATION_LEVEL_LABELS } from "@/types/catalog";
import {
  TUTOR_APPLICATION_STATUS_LABELS,
  TUTOR_APPLICATION_STATUS_TONES,
} from "@/types/tutor-application";
import { formatFeeRange, formatJobArea } from "../../jobs/_lib/tutor-job-rules";
import { useApplicationDetail } from "../_lib/tutor-applications-api";

interface ApplicationDetailModalProps {
  applicationId: string | null;
  onClose: () => void;
}

// SCR-TUT-06 [3] — Xem chi tiết phiếu ứng tuyển qua GET /api/tutor-applications/{id}
export function ApplicationDetailModal({
  applicationId,
  onClose,
}: ApplicationDetailModalProps) {
  const { data, isPending, isError, isFetching, error, refetch } = useApplicationDetail(applicationId);

  return (
    <Modal
      isOpen={applicationId !== null}
      onClose={onClose}
      title="Chi tiết phiếu ứng tuyển"
      size="lg"
    >
      {isPending ? (
        <LoadingSpinner label="Đang tải chi tiết phiếu..." />
      ) : !data ? (
        <div className="space-y-4">
          <ErrorAlert
            title="Không tải được chi tiết phiếu"
            message={toApiError(error).message}
            onRetry={() => void refetch()}
          />
          <div className="flex justify-end">
            <Button variant="outline" onClick={onClose} className="min-h-11 sm:min-h-0">
              Đóng
            </Button>
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          {/* Lần tải lại lỗi: giữ chi tiết cũ, cảnh báo phía trên (§4.2) */}
          {isError && !isFetching ? (
            <ErrorAlert
              title="Không làm mới được chi tiết phiếu"
              message={toApiError(error).message}
              onRetry={() => void refetch()}
            />
          ) : null}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Badge tone={TUTOR_APPLICATION_STATUS_TONES[data.status]}>
              {TUTOR_APPLICATION_STATUS_LABELS[data.status]}
            </Badge>
            <span className="text-xs text-on-surface-variant">
              Gửi {formatVietnamDateTime(data.createdAtUtc)}
            </span>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-surface-container-low/60 p-3.5 space-y-1 text-sm">
            <p className="font-bold text-on-surface break-words">
              {data.request.title?.trim() ||
                `${data.request.subjectName} · ${EDUCATION_LEVEL_LABELS[data.request.educationLevel]} · Học sinh lớp ${data.request.studentGradeLevel}`}
            </p>
            <p className="text-on-surface-variant">
              {data.request.subjectName} · {EDUCATION_LEVEL_LABELS[data.request.educationLevel]} ·
              Học sinh lớp {data.request.studentGradeLevel}
            </p>
            <p className="text-on-surface-variant">
              {formatJobArea(data.request)} · {data.request.sessionsPerWeek} buổi/tuần ·{" "}
              {formatFeeRange(data.request.minFee, data.request.maxFee)}
            </p>
            <p className="text-on-surface-variant">
              Hồ sơ ứng tuyển:{" "}
              <span className="font-semibold text-on-surface">{data.profileTitle}</span>
            </p>
          </div>

          <div className="space-y-1.5">
            <h4 className="text-sm font-semibold text-on-surface">Lời giới thiệu đã gửi</h4>
            <p className="rounded-2xl border border-slate-200 bg-surface-container-lowest p-3.5 text-sm text-on-surface whitespace-pre-wrap break-words leading-relaxed">
              {data.introduction}
            </p>
          </div>

          {data.status === "TrialInvited" && (data.trialScheduledAtUtc || data.trialNote) ? (
            <div className="space-y-1">
              <h4 className="text-sm font-semibold text-on-surface">Thông tin dạy thử</h4>
              <p className="rounded-2xl border border-amber-200 bg-amber-100/60 p-3 text-sm text-amber-900 whitespace-pre-wrap break-words">
                {data.trialScheduledAtUtc
                  ? `Thời gian: ${formatVietnamDateTime(data.trialScheduledAtUtc)}`
                  : ""}
                {data.trialScheduledAtUtc && data.trialNote ? "\n" : ""}
                {data.trialNote ?? ""}
              </p>
            </div>
          ) : null}

          {(data.status === "Rejected" || data.status === "NotHired") && data.decisionReason ? (
            <div className="space-y-1">
              <h4 className="text-sm font-semibold text-on-surface">Phản hồi từ phụ huynh</h4>
              <p className="rounded-2xl border border-error/30 bg-error-container/40 p-3 text-sm text-on-error-container whitespace-pre-wrap break-words">
                {data.decisionReason}
              </p>
            </div>
          ) : null}

          <div className="flex justify-end pt-1">
            <Button variant="outline" onClick={onClose} className="min-h-11 sm:min-h-0">
              Đóng
            </Button>
          </div>
        </div>
      )}
    </Modal>
  );
}
