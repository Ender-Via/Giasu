"use client";

import { useState } from "react";
import { Badge, Button, NoticeBanner, Pagination, Table, TableBody, TableCell, TableEmpty, TableError, TableHead, TableHeader, TableLoading, TableRow } from "@/components";
import { Icons } from "@/components/Icons";
import { formatMoney } from "@/lib/format";
import { VIETNAM_TIME_ZONE } from "@/lib/datetime";
import { EDUCATION_LEVEL_LABELS } from "@/types/catalog";
import type { AdminTutorReviewStatus } from "@/types/admin-review";
import { useAdminTutorProfiles } from "../_lib/admin-tutor-profiles-api";
import TutorProfileReviewModal from "./TutorProfileReviewModal";

const PAGE_SIZE = 20;
const TABS = [
  { status: "PendingReview", label: "Chờ duyệt", empty: "Chưa có hồ sơ nào chờ duyệt." },
  { status: "Approved", label: "Đã duyệt", empty: "Chưa có hồ sơ nào được duyệt." },
  { status: "Rejected", label: "Bị từ chối", empty: "Chưa có hồ sơ nào bị từ chối." },
] as const;
function dateTime(value: string | null) {
  return value ? new Intl.DateTimeFormat("vi-VN", { timeZone: VIETNAM_TIME_ZONE, dateStyle: "short", timeStyle: "short" }).format(new Date(value)) : "—";
}

export default function AdminTutorProfilesScreen() {
  const [status, setStatus] = useState<AdminTutorReviewStatus>("PendingReview");
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ message: string; role: "status" | "alert" } | null>(null);
  const query = useAdminTutorProfiles({ status, page, pageSize: PAGE_SIZE });
  const data = query.data;
  const columns = status === "PendingReview" ? 5 : 6;
  function changeTab(next: AdminTutorReviewStatus) { setStatus(next); setPage(1); setSelectedId(null); setNotice(null); }

  return <main className="space-y-6">
    <header><h1 className="text-2xl font-bold text-on-surface">Duyệt hồ sơ gia sư</h1><p className="mt-1 text-sm text-on-surface-variant">Đối chiếu hồ sơ và minh chứng trước khi gia sư được ứng tuyển.</p></header>
    {notice && <NoticeBanner message={notice.message} role={notice.role} onClose={() => setNotice(null)} />}
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex flex-wrap gap-2" role="group" aria-label="Lọc hồ sơ theo trạng thái">
        {TABS.map((tab) => <button key={tab.status} type="button" aria-pressed={status === tab.status} onClick={() => changeTab(tab.status)} className={`min-h-11 rounded-full px-4 py-2 text-sm font-semibold ${status === tab.status ? "bg-primary text-on-primary" : "bg-surface-container-low text-on-surface-variant hover:bg-slate-200"}`}>{tab.label}{tab.status === "PendingReview" && data ? <span className="ml-2 rounded-full bg-on-primary/20 px-2 py-0.5 text-xs">{data.totalCount}</span> : null}</button>)}
      </div>
      <Button variant="outline" icon={<Icons.Refresh />} isLoading={query.isFetching} onClick={() => void query.refetch()}>Làm mới</Button>
    </div>
    <Table><TableHeader><TableRow><TableHead>Gia sư</TableHead><TableHead>Hồ sơ</TableHead><TableHead>Khu vực / Học phí</TableHead><TableHead>Gửi duyệt</TableHead>{status !== "PendingReview" && <TableHead>Người xử lý</TableHead>}<TableHead className="text-right">Thao tác</TableHead></TableRow></TableHeader>
      <TableBody>
        {query.isLoading && <TableLoading colSpan={columns} />}
        {query.isError && <TableError colSpan={columns} message="Không thể tải danh sách hồ sơ gia sư." onRetry={() => void query.refetch()} />}
        {!query.isLoading && !query.isError && data?.items.length === 0 && <TableEmpty colSpan={columns} title="Không có hồ sơ" message={TABS.find((tab) => tab.status === status)?.empty} />}
        {!query.isLoading && !query.isError && data?.items.map((item) => <TableRow key={item.id}>
          <TableCell><div className="font-semibold">{item.tutor.fullName}</div><div className="mt-1 text-xs text-on-surface-variant">{item.tutor.email}</div>{item.tutor.verificationStatus === "Verified" && <Badge tone="positive" size="sm" className="mt-2">Đã xác thực sinh viên</Badge>}</TableCell>
          <TableCell><div className="font-semibold">{item.title}</div><div className="mt-1 text-xs text-on-surface-variant">{item.subjects.map((subject) => subject.name).join(", ")} · {EDUCATION_LEVEL_LABELS[item.educationLevel]}</div></TableCell>
          <TableCell><div>{item.teachingMode === "Online" ? "Trực tuyến" : [item.province, ...item.teachingWards].filter(Boolean).join(" — ")}</div><div className="mt-1 text-xs text-on-surface-variant">{formatMoney(item.expectedFeePerSession)}/buổi</div></TableCell>
          <TableCell>{dateTime(item.submittedAtUtc)}</TableCell>
          {status !== "PendingReview" && <TableCell><div>{item.reviewedByName || "—"}</div><div className="mt-1 text-xs text-on-surface-variant">{dateTime(item.reviewedAtUtc)}</div></TableCell>}
          <TableCell className="text-right"><button type="button" onClick={() => setSelectedId(item.id)} className="min-h-11 rounded-full px-3 py-2 text-xs font-semibold text-primary hover:bg-primary/10">Xem chi tiết</button></TableCell>
        </TableRow>)}
      </TableBody>
    </Table>
    {data && data.totalCount > 0 && <Pagination currentPage={page} totalPages={Math.max(1, Math.ceil(data.totalCount / PAGE_SIZE))} totalItems={data.totalCount} pageSize={PAGE_SIZE} onPageChange={setPage} />}
    <TutorProfileReviewModal profileId={selectedId} onClose={() => setSelectedId(null)} onResult={(message, role) => setNotice({ message, role })} />
  </main>;
}
