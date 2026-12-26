import { formatScore } from "@/lib/format";
import type { SessionSummary } from "@/types/class-session";

export function SessionSummaryBar({ summary }: { summary: SessionSummary }) {
  const rows = [
    ["Đã lên lịch", summary.scheduled],
    ["Hoàn thành", summary.completed],
    ["Chờ xác nhận", summary.pendingConfirm],
    ["Khiếu nại", summary.disputed],
    ["Đã hủy", summary.cancelled],
    ["Tiếp thu TB", summary.averageUnderstanding === null ? "—" : `${formatScore(summary.averageUnderstanding)}/5`],
  ] as const;

  return (
    <section aria-label="Tóm tắt buổi học" className="rounded-2xl border border-slate-200 p-4">
      <h3 className="mb-3 text-sm font-semibold">Toàn bộ lộ trình · {summary.total} buổi</h3>
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
        {rows.map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm text-on-surface-variant">{label}</dt>
            <dd className="text-lg font-bold tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-2 text-xs text-on-surface-variant">
        Mức tiếp thu trung bình chỉ tính các buổi đã hoàn thành.
      </p>
    </section>
  );
}
