"use client";

import { ErrorAlert, LoadingSpinner } from "@/components";
import { ROLE_VIETNAMESE_LABELS } from "@/components/DashboardLayout";
import { useAuth } from "@/context/AuthContext";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import { formatScore } from "@/lib/format";
import { useMyReputation } from "@/lib/reviews-api";
import type { MyReputationResponse } from "@/types/review";

function ReputationDetails({ data }: { data: MyReputationResponse }) {
  const hasReviews = data.reviewCount > 0;
  const score = hasReviews ? data.score : null;
  const emptyScoreLabel = hasReviews ? "Chưa có điểm" : "Chưa có đánh giá";
  const stats = [
    { label: "Sao trung bình", value: formatScore(hasReviews ? data.averageStars : null) },
    { label: "Số đánh giá", value: formatScore(data.reviewCount) },
    { label: "Buổi học hoàn thành", value: formatScore(data.completedSessions) },
    { label: "Buổi học đã hủy", value: formatScore(data.cancelledSessions) },
    { label: "Số lần bị xử lý vi phạm", value: formatScore(data.resolvedViolations) },
  ];

  return (
    <div className="space-y-4">
      <p className="text-2xl font-bold text-on-surface">
        {score === null ? emptyScoreLabel : (
          <>
            {formatScore(score)}
            <span className="text-base font-medium text-on-surface-variant">/100</span>
          </>
        )}
      </p>
      <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {stats.map(({ label, value }) => (
          <div key={label} className="rounded-xl bg-surface-container-low p-3">
            <dt className="text-sm text-on-surface-variant">{label}</dt>
            <dd className="mt-1 text-lg font-semibold text-on-surface">{value}</dd>
          </div>
        ))}
      </dl>
      {score !== null && data.calculatedAtUtc && (
        <p className="text-sm text-on-surface-variant">
          Cập nhật lúc{" "}
          <time dateTime={data.calculatedAtUtc}>{formatVietnamDateTime(data.calculatedAtUtc)}</time>
        </p>
      )}
    </div>
  );
}

export default function PersonalAccountScreen() {
  const { user } = useAuth();
  const reputation = useMyReputation(user?.userId);
  if (!user) return null;

  const error = reputation.isError ? toApiError(reputation.error) : null;
  const unavailable = error?.status === 401 || error?.status === 403 || error?.status === 404;
  const data = unavailable ? undefined : reputation.data;

  return (
    <div className="space-y-5 py-8">
      <h1 className="text-2xl font-bold text-on-surface">Tài khoản cá nhân</h1>
      <section
        className="space-y-3 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4 sm:p-5"
        aria-labelledby="account-information"
      >
        <h2 id="account-information" className="text-lg font-semibold text-on-surface">Thông tin tài khoản</h2>
        <dl className="grid gap-3 sm:grid-cols-2">
          <div>
            <dt className="text-sm text-on-surface-variant">Họ và tên</dt>
            <dd className="break-words font-semibold text-on-surface">{user.fullName}</dd>
          </div>
          <div>
            <dt className="text-sm text-on-surface-variant">Vai trò</dt>
            <dd className="font-semibold text-on-surface">{ROLE_VIETNAMESE_LABELS[user.role]}</dd>
          </div>
        </dl>
      </section>
      <section
        className="space-y-3 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4 sm:p-5"
        aria-labelledby="account-reputation"
      >
        <h2 id="account-reputation" className="text-lg font-semibold text-on-surface">Điểm uy tín</h2>
        {reputation.isPending && <LoadingSpinner label="Đang tải điểm uy tín..." />}
        {error && (
          <ErrorAlert
            title={data ? "Không thể làm mới điểm uy tín" : "Không tải được điểm uy tín"}
            message={error.message}
            onRetry={unavailable ? undefined : () => void reputation.refetch()}
          />
        )}
        {data && <ReputationDetails data={data} />}
      </section>
    </div>
  );
}
