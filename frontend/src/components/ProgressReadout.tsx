import type { ReactNode } from "react";
import { formatVietnamDateTime, formatVietnamShortDate } from "@/lib/datetime";
import { formatPercent, formatScore } from "@/lib/format";
import type {
  AssessmentItem,
  AssessmentList,
  ProgressReportItem,
  ScheduleStatus,
} from "@/types/progress";
import { Badge } from "./Badge";
import { Button } from "./Button";
import { Icons } from "./Icons";

export function ScheduleStatusBand({
  status,
  children,
}: {
  status: ScheduleStatus;
  children?: ReactNode;
}) {
  if (!status.isBehindSchedule) {
    return (
      <div
        role="status"
        className="rounded-2xl border border-primary/20 bg-primary-fixed/50 p-4 flex items-center gap-3 text-sm text-primary"
      >
        <span className="shrink-0" aria-hidden="true">
          <Icons.Check />
        </span>
        <p className="font-semibold">Đúng tiến độ</p>
      </div>
    );
  }
  const weeks = status.overdueWeeks.map((week) => `Tuần ${week}`).join(", ");
  return (
    <div
      role="note"
      className="rounded-2xl border border-amber-200 bg-amber-100/60 p-4 flex items-start gap-3 text-sm text-amber-900"
    >
      <span className="text-amber-700 shrink-0 mt-0.5" aria-hidden="true">
        <Icons.Alert />
      </span>
      <p className="min-w-0 flex-1">
        <span className="font-semibold">Cảnh báo lệch tiến độ: </span>
        {weeks} đã quá hạn từ 2 tuần trở lên mà chưa đánh dấu hoàn thành (chậm {status.lagWeeks} tuần).
        {children && <> {children}</>}
      </p>
    </div>
  );
}

export function SummaryRow({ summary }: { summary: AssessmentList["summary"] }) {
  const stats = [
    { label: "Số bài kiểm tra", value: String(summary.count) },
    { label: "Điểm trung bình", value: formatScore(summary.averageScore) },
    { label: "Điểm gần nhất", value: formatScore(summary.latestScore) },
    { label: "Mục tiêu gần nhất", value: formatScore(summary.latestTargetScore) },
  ];
  return (
    <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {stats.map((stat) => (
        <div key={stat.label} className="rounded-2xl border border-slate-200 bg-surface-container-lowest p-4">
          <dt className="text-xs font-semibold text-on-surface-variant">{stat.label}</dt>
          <dd className="mt-1 text-xl font-bold text-on-surface">{stat.value}</dd>
        </div>
      ))}
    </dl>
  );
}

// Biểu đồ cột HTML/Tailwind thuần (D03): cột là điểm, vạch ngang là điểm mục tiêu, thang 0–10
export function ScoreChart({ items }: { items: AssessmentItem[] }) {
  return (
    <figure className="rounded-2xl border border-slate-200 bg-surface-container-lowest p-4">
      <figcaption className="mb-3 flex flex-wrap items-center gap-4 text-xs text-on-surface-variant">
        <span className="font-semibold text-on-surface">Biểu đồ điểm (thang 10)</span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-sm bg-primary" aria-hidden="true" /> Điểm
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-0.5 w-4 bg-amber-600" aria-hidden="true" /> Mục tiêu
        </span>
      </figcaption>
      <div className="overflow-x-auto">
        <ol className="flex h-48 min-w-max items-end gap-3 border-b border-slate-300 px-1">
          {items.map((item) => (
            <li
              key={item.id}
              className="relative flex h-full w-12 flex-col justify-end"
              aria-label={`${item.title}, ${formatVietnamShortDate(item.testDate)}: ${formatScore(item.score)} điểm${
                item.targetScore !== null ? `, mục tiêu ${formatScore(item.targetScore)}` : ""
              }`}
            >
              <span className="mb-1 text-center text-xs font-semibold text-on-surface" aria-hidden="true">
                {formatScore(item.score)}
              </span>
              <span
                className="block w-full rounded-t-md bg-primary"
                style={{ height: `${(item.score / 10) * 85}%` }}
                aria-hidden="true"
              />
              {item.targetScore !== null ? (
                <span
                  className="absolute -left-1 -right-1 h-0.5 bg-amber-600"
                  style={{ bottom: `${(item.targetScore / 10) * 85}%` }}
                  aria-hidden="true"
                />
              ) : null}
            </li>
          ))}
        </ol>
        <ol className="flex min-w-max gap-3 px-1 pt-1" aria-hidden="true">
          {items.map((item) => (
            <li key={item.id} className="w-12 text-center text-[11px] text-on-surface-variant">
              {formatVietnamShortDate(item.testDate).slice(0, 5)}
            </li>
          ))}
        </ol>
      </div>
    </figure>
  );
}


export function AssessmentCards({
  items,
  onEdit,
}: {
  items: AssessmentItem[];
  onEdit?: (item: AssessmentItem) => void;
}) {
  return (
    <ul className="space-y-3 xl:hidden" aria-label="Danh sách bài kiểm tra">
      {items.map((item) => (
        <li key={item.id} className="space-y-2 rounded-2xl border border-slate-200 p-4">
          <div>
            <p className="break-words font-semibold">{item.title}</p>
            <time className="text-sm text-on-surface-variant" dateTime={item.testDate}>
              {formatVietnamShortDate(item.testDate)}
            </time>
          </div>
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <div>
              <dt className="text-on-surface-variant">Điểm</dt>
              <dd className="font-semibold">{formatScore(item.score)}</dd>
            </div>
            <div>
              <dt className="text-on-surface-variant">Mục tiêu</dt>
              <dd className="font-semibold">{formatScore(item.targetScore)}</dd>
            </div>
          </dl>
          {item.note && <p className="whitespace-pre-wrap break-words text-sm">{item.note}</p>}
          {onEdit ? (
            <Button variant="outline" size="sm" onClick={() => onEdit(item)} className="min-h-11 w-full sm:w-auto">
              Sửa
            </Button>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

export function AssessmentTable({
  items,
  onEdit,
}: {
  items: AssessmentItem[];
  onEdit?: (item: AssessmentItem) => void;
}) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-surface-container-lowest">
      <table className="w-full min-w-[640px] text-left text-sm">
        <thead className="bg-surface-container-low text-xs font-semibold text-on-surface-variant">
          <tr>
            <th scope="col" className="px-4 py-3">Ngày</th>
            <th scope="col" className="px-4 py-3">Bài kiểm tra</th>
            <th scope="col" className="px-4 py-3 text-right">Điểm</th>
            <th scope="col" className="px-4 py-3 text-right">Mục tiêu</th>
            <th scope="col" className="px-4 py-3">Nhận xét</th>
            {onEdit ? <th scope="col" className="px-4 py-3"><span className="sr-only">Thao tác</span></th> : null}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200">
          {items.map((item) => (
            <tr key={item.id}>
              <td className="whitespace-nowrap px-4 py-3">{formatVietnamShortDate(item.testDate)}</td>
              <td className="px-4 py-3 font-semibold text-on-surface break-words">{item.title}</td>
              <td className="px-4 py-3 text-right font-semibold">{formatScore(item.score)}</td>
              <td className="px-4 py-3 text-right">{formatScore(item.targetScore)}</td>
              <td className="px-4 py-3 text-on-surface-variant whitespace-pre-wrap break-words">{item.note ?? "—"}</td>
              {onEdit ? (
                <td className="px-4 py-3 text-right">
                  <Button variant="outline" size="sm" onClick={() => onEdit(item)} className="min-h-11 sm:min-h-0">
                    Sửa
                  </Button>
                </td>
              ) : null}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ReportCard({ report }: { report: ProgressReportItem }) {
  const summary = report.sessionSummary;
  return (
    <article className="space-y-3 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-bold text-on-surface">
          {formatVietnamShortDate(report.periodStart)} – {formatVietnamShortDate(report.periodEnd)}
        </h3>
        <div className="flex flex-wrap gap-2">
          {report.isBehindSchedule ? <Badge tone="warning">Lệch tiến độ</Badge> : null}
          <Badge tone={report.isAuto ? "neutral" : "info"}>{report.isAuto ? "Tự động" : "Gia sư tạo"}</Badge>
        </div>
      </div>
      <dl className="grid grid-cols-1 gap-2 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-on-surface-variant">Đã hoàn thành khi tạo báo cáo</dt>
          <dd className="font-semibold text-on-surface">{report.sessionsCompleted} buổi</dd>
        </div>
        <div>
          <dt className="text-on-surface-variant">Hoàn thành kế hoạch</dt>
          <dd className="font-semibold text-on-surface">{formatPercent(report.planCompletionPercent)}</dd>
        </div>
        <div>
          <dt className="text-on-surface-variant">Điểm trung bình</dt>
          <dd className="font-semibold text-on-surface">{formatScore(report.averageScore)}</dd>
        </div>
      </dl>
      <div className="rounded-xl border border-slate-200 px-3 py-2 text-sm">
        <p className="font-semibold">
          Buổi học trong kỳ tính đến nay · {summary.completed}/{summary.total} hoàn thành
          {summary.completionPercent !== null && ` (${formatPercent(summary.completionPercent)})`}
        </p>
        <p className="mt-1 text-on-surface-variant">
          Đã lên lịch {summary.scheduled} · Chờ xác nhận {summary.pendingConfirm} · Khiếu nại {summary.disputed} · Đã hủy {summary.cancelled}
        </p>
        <p className="mt-1">
          Tiếp thu trung bình (buổi hoàn thành) · {summary.averageUnderstanding === null ? "—" : `${formatScore(summary.averageUnderstanding)}/5`}
        </p>
      </div>
      {report.tutorComment ? (
        <p className="whitespace-pre-wrap break-words rounded-xl bg-surface-container-low px-3 py-2 text-sm text-on-surface">
          {report.tutorComment}
        </p>
      ) : null}
      <p className="text-xs text-on-surface-variant">Tạo lúc {formatVietnamDateTime(report.generatedAtUtc)}</p>
    </article>
  );
}
