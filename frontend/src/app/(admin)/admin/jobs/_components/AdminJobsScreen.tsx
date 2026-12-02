"use client";

import { useState } from "react";
import { Button, NoticeBanner, Pagination, Table, TableBody, TableCell, TableEmpty, TableError, TableHead, TableHeader, TableLoading, TableRow } from "@/components";
import { Icons } from "@/components/Icons";
import { formatMoney } from "@/lib/format";
import { VIETNAM_TIME_ZONE } from "@/lib/datetime";
import type { AdminJobReviewStatus } from "@/types/admin-review";
import { useAdminJobs } from "../_lib/admin-jobs-api";
import JobReviewModal from "./JobReviewModal";

const PAGE_SIZE = 20;
const TABS = [
  { status: "PendingReview", label: "Chờ duyệt", empty: "Chưa có tin nào chờ duyệt." },
  { status: "Recruiting", label: "Đang tuyển", empty: "Chưa có tin nào đang tuyển." },
  { status: "Rejected", label: "Bị từ chối", empty: "Chưa có tin nào bị từ chối." },
  { status: "Hired", label: "Đã tuyển", empty: "Chưa có tin nào đã tuyển." },
  { status: "Closed", label: "Đã đóng", empty: "Chưa có tin nào đã đóng." },
] as const;
function dateTime(value: string | null) {
  return value ? new Intl.DateTimeFormat("vi-VN", { timeZone: VIETNAM_TIME_ZONE, dateStyle: "short", timeStyle: "short" }).format(new Date(value)) : "—";
}

export default function AdminJobsScreen() {
  const [status, setStatus] = useState<AdminJobReviewStatus>("PendingReview");
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ message: string; role: "status" | "alert" } | null>(null);
  const query = useAdminJobs({ status, page, pageSize: PAGE_SIZE });
  const data = query.data;
  const columns = status === "PendingReview" ? 6 : status === "Recruiting" ? 8 : 7;
  function changeTab(next: AdminJobReviewStatus) { setStatus(next); setPage(1); setSelectedId(null); setNotice(null); }

  return <main className="space-y-6">
    <header><h1 className="text-2xl font-bold text-on-surface">Duyệt tin tìm gia sư</h1><p className="mt-1 text-sm text-on-surface-variant">Kiểm tra nội dung tin trước khi hiển thị với gia sư.</p></header>
    <div role="note" className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">Từ chối tin có yêu cầu đặt cọc, phí giữ chỗ, phí nhận lớp, học phí bất thường hoặc nội dung không phù hợp. Lý do từ chối được gửi cho phụ huynh.</div>
    {notice && <NoticeBanner message={notice.message} role={notice.role} onClose={() => setNotice(null)} />}
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex flex-wrap gap-2" role="group" aria-label="Lọc tin theo trạng thái">
        {TABS.map((tab) => <button key={tab.status} type="button" aria-pressed={status === tab.status} onClick={() => changeTab(tab.status)} className={`min-h-11 rounded-full px-4 py-2 text-sm font-semibold ${status === tab.status ? "bg-primary text-on-primary" : "bg-surface-container-low text-on-surface-variant hover:bg-slate-200"}`}>{tab.label}{tab.status === "PendingReview" && data ? <span className="ml-2 rounded-full bg-on-primary/20 px-2 py-0.5 text-xs">{data.totalCount}</span> : null}</button>)}
      </div>
      <Button variant="outline" icon={<Icons.Refresh />} isLoading={query.isFetching} onClick={() => void query.refetch()}>Làm mới</Button>
    </div>
    <Table><TableHeader><TableRow><TableHead>Tin</TableHead><TableHead>Phụ huynh</TableHead><TableHead>Khu vực</TableHead><TableHead>Học phí</TableHead><TableHead>Gửi duyệt</TableHead>{status !== "PendingReview" && <TableHead>Người xử lý</TableHead>}{status === "Recruiting" && <TableHead>Hiển thị đến</TableHead>}<TableHead className="text-right">Thao tác</TableHead></TableRow></TableHeader>
      <TableBody>
        {query.isLoading && <TableLoading colSpan={columns} />}
        {query.isError && <TableError colSpan={columns} message="Không thể tải danh sách tin." onRetry={() => void query.refetch()} />}
        {!query.isLoading && !query.isError && data?.items.length === 0 && <TableEmpty colSpan={columns} title="Không có tin" message={TABS.find((tab) => tab.status === status)?.empty} />}
        {!query.isLoading && !query.isError && data?.items.map((item) => <TableRow key={item.id}>
          <TableCell><div className="font-semibold">{item.subjectName} · {item.educationLevel === "UpperSecondary" ? "THPT" : item.educationLevel}</div><div className="mt-1 text-xs text-on-surface-variant">{item.title || `Học sinh lớp ${item.studentGradeLevel}`}</div></TableCell>
          <TableCell>{item.parent.fullName}</TableCell><TableCell>{item.teachingMode === "Online" ? "Trực tuyến" : [item.province, item.ward].filter(Boolean).join(" — ")}</TableCell>
          <TableCell><div className="whitespace-nowrap">{formatMoney(item.minFee)} – {formatMoney(item.maxFee)}</div><div className="mt-1 text-xs text-on-surface-variant">{item.sessionsPerWeek} buổi/tuần</div></TableCell>
          <TableCell>{dateTime(item.submittedAtUtc)}</TableCell>
          {status !== "PendingReview" && <TableCell><div>{item.reviewedByName || "—"}</div><div className="mt-1 text-xs text-on-surface-variant">{dateTime(item.reviewedAtUtc)}</div></TableCell>}
          {status === "Recruiting" && <TableCell>{dateTime(item.expiresAtUtc)}</TableCell>}
          <TableCell className="text-right"><button type="button" onClick={() => setSelectedId(item.id)} className="min-h-11 rounded-full px-3 py-2 text-xs font-semibold text-primary hover:bg-primary/10">Xem chi tiết</button></TableCell>
        </TableRow>)}
      </TableBody>
    </Table>
    {data && data.totalCount > 0 && <Pagination currentPage={page} totalPages={Math.max(1, Math.ceil(data.totalCount / PAGE_SIZE))} totalItems={data.totalCount} pageSize={PAGE_SIZE} onPageChange={setPage} />}
    <JobReviewModal requestId={selectedId} onClose={() => setSelectedId(null)} onResult={(message, role) => setNotice({ message, role })} />
  </main>;
}
