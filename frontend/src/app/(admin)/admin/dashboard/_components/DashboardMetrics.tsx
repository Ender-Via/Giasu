import Link from "next/link";
import type { ReactNode } from "react";
import { formatMoney, formatPercent, formatScore } from "@/lib/format";
import type { AdminDashboard } from "@/types/admin-dashboard";
import { SANCTION_TYPE_LABELS } from "@/types/violation-report";

const QUEUE_ITEMS: ReadonlyArray<{
  key: keyof AdminDashboard["queue"];
  label: string;
  href: string;
}> = [
  { key: "pendingProfiles", label: "Hồ sơ chờ duyệt", href: "/admin/tutor-profiles" },
  { key: "pendingRequests", label: "Tin chờ duyệt", href: "/admin/jobs" },
  { key: "pendingVerifications", label: "Xác thực sinh viên", href: "/admin/student-verifications" },
  { key: "openViolationReports", label: "Báo cáo vi phạm", href: "/admin/violations" },
  { key: "openReputationFlags", label: "Cờ cảnh báo", href: "/admin/violations?view=flags" },
];

const FUNNEL_STAGES: ReadonlyArray<{
  key: keyof AdminDashboard["funnel"];
  label: string;
}> = [
  { key: "applications", label: "Phiếu ứng tuyển" },
  { key: "viewed", label: "Đã xem" },
  { key: "trialInvited", label: "Mời dạy thử" },
  { key: "hired", label: "Nhận dạy" },
];

const SANCTIONS = ["Warning", "FeatureLock", "PermanentBan"] as const;
const formatCount = new Intl.NumberFormat("vi-VN").format;

export function DashboardMetrics({ data }: { data: AdminDashboard }) {
  const { queue, requests, funnel, sessions, roadmaps, assessments, tuition, violations } = data;

  return (
    <>
      <section aria-labelledby="dashboard-queue">
        <h2 id="dashboard-queue" className="mb-3 text-lg font-bold">
          Việc cần xử lý <span className="text-sm font-normal text-on-surface-variant">(hiện tại)</span>
        </h2>
        <ul className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          {QUEUE_ITEMS.map(({ key, label, href }) => (
            <li
              key={key}
              className="min-w-0 space-y-2 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4"
            >
              <h3 className="text-sm font-semibold">{label}</h3>
              <p
                className={queue[key] > 0
                  ? "text-2xl font-bold tabular-nums text-amber-800"
                  : "text-2xl font-bold tabular-nums text-on-surface"}
              >
                {formatCount(queue[key])}
              </p>
              <Link
                href={href}
                className="inline-flex min-h-11 items-center text-sm font-semibold text-primary underline"
                aria-label={`Xem ${label.toLocaleLowerCase("vi-VN")}`}
              >
                Xem <span aria-hidden="true" className="ml-1">→</span>
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <div className="grid min-w-0 gap-4 lg:grid-cols-2">
        <MetricPanel id="dashboard-requests" title="Tin tìm gia sư">
          <Metrics rows={[
            ["Tạo mới", requests.created],
            ["Đã duyệt", requests.approved],
            ["Nhận gia sư", requests.hired],
            ["Đã đóng", requests.closed],
            ["Đang tuyển (hiện tại)", requests.recruitingNow],
          ]} />
        </MetricPanel>

        <MetricPanel id="dashboard-funnel" title="Phễu tuyển chọn">
          <ul className="space-y-3">
            {FUNNEL_STAGES.map(({ key, label }) => {
              const rate = funnel.applications > 0 ? funnel[key] / funnel.applications * 100 : null;
              return (
                <li key={key} className="space-y-1">
                  <div className="flex items-baseline justify-between gap-3 text-sm">
                    <span>{label}</span>
                    <span className="text-right tabular-nums">
                      <strong>{formatCount(funnel[key])}</strong>
                      {rate !== null && <span className="ml-2">{formatPercent(rate)}</span>}
                    </span>
                  </div>
                  {rate !== null && (
                    <div aria-hidden="true" className="h-2 overflow-hidden rounded-full bg-surface-container-low">
                      <div
                        className="h-full rounded-full bg-primary"
                        style={{ width: `${Math.min(100, rate)}%` }}
                      />
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        </MetricPanel>

        <MetricPanel id="dashboard-roadmaps" title="Lộ trình học">
          <Metrics rows={[
            ["Đang học (hiện tại)", roadmaps.activeNow],
            ["Đúng tiến độ (hiện tại)", roadmaps.onTrack],
            ["Lệch tiến độ (hiện tại)", roadmaps.behind],
            ["Bắt đầu trong khoảng", roadmaps.startedInRange],
            ["Kết thúc trong khoảng", roadmaps.endedInRange],
          ]} />
        </MetricPanel>

        <MetricPanel id="dashboard-sessions" title="Buổi học">
          <Metrics rows={[
            ["Tổng số buổi", sessions.total],
            ["Đã lên lịch", sessions.scheduled],
            ["Hoàn thành", sessions.completed],
            ["Chờ xác nhận", sessions.pendingConfirm],
            ["Khiếu nại", sessions.disputed],
            ["Đã hủy", sessions.cancelled],
            ["Tỷ lệ hoàn thành", sessions.completionPercent === null ? "—" : formatPercent(sessions.completionPercent)],
          ]} />
          <p className="text-xs text-on-surface-variant">
            Tính trên tất cả buổi có giờ bắt đầu trong khoảng đã chọn, kể cả buổi đã hủy.
          </p>
        </MetricPanel>

        <MetricPanel id="dashboard-assessments" title="Điểm kiểm tra">
          <Metrics rows={[
            ["Số bài", assessments.count],
            ["Điểm trung bình", formatScore(assessments.averageScore)],
          ]} />
        </MetricPanel>

        <MetricPanel id="dashboard-tuition" title="Học phí">
          <Metrics rows={[
            ["Số kỳ", tuition.invoiceCount],
            ["Tổng học phí", formatMoney(tuition.invoicedAmount)],
            ["Đã thanh toán", formatMoney(tuition.paidAmount)],
            ["Số kỳ quá hạn", tuition.overdueCount],
            ["Học phí quá hạn", formatMoney(tuition.overdueAmount)],
          ]} />
        </MetricPanel>

        <MetricPanel id="dashboard-violations" title="Vi phạm">
          <Metrics rows={[
            ["Báo cáo mới", violations.reportsCreated],
            ["Đã xử lý", violations.resolved],
            ["Bác bỏ", violations.dismissed],
          ]} />
          <h3 className="mt-4 border-t border-slate-200 pt-3 text-sm font-semibold">Chế tài</h3>
          <Metrics rows={SANCTIONS.map((kind) => [SANCTION_TYPE_LABELS[kind], violations.sanctions[kind]])} />
        </MetricPanel>
      </div>
    </>
  );
}

function MetricPanel({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section
      aria-labelledby={id}
      className="min-w-0 space-y-3 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4 sm:p-5"
    >
      <h2 id={id} className="text-lg font-bold">{title}</h2>
      {children}
    </section>
  );
}

function Metrics({ rows }: { rows: readonly (readonly [string, number | string])[] }) {
  return (
    <dl className="space-y-2 text-sm">
      {rows.map(([label, value]) => (
        <div key={label} className="flex items-baseline justify-between gap-3">
          <dt className="text-on-surface-variant">{label}</dt>
          <dd className="text-right font-semibold tabular-nums">
            {typeof value === "number" ? formatCount(value) : value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
