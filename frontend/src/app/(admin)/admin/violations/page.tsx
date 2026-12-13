"use client";
import { Suspense, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { ReputationFlagsScreen } from "./_components/ReputationFlagsScreen";
import { useReputationFlags } from "./_lib/reputation-flags-api";
import {
  Badge,
  Button,
  EmptyState,
  ErrorAlert,
  LoadingSpinner,
  NoticeBanner,
  Pagination,
  Select,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import { useNotice } from "@/lib/use-notice";
import {
  VIOLATION_CATEGORY_LABELS,
  VIOLATION_REPORT_STATUS_LABELS,
  VIOLATION_REPORT_STATUS_TONES,
  type AdminReportItem,
  type ViolationCategory,
  type ViolationReportStatus,
} from "@/types/violation-report";
import {
  useAdminReports,
} from "./_lib/admin-violations-api";
import { ReportDetailModal } from "./_components/ReportDetailModal";
const statuses: ViolationReportStatus[] = [
  "Submitted",
  "NeedMoreEvidence",
  "Resolved",
  "Dismissed",
];
const empty: Record<ViolationReportStatus, string> = {
  Submitted: "Chưa có báo cáo vi phạm nào đang chờ xử lý.",
  NeedMoreEvidence: "Chưa có báo cáo nào đang chờ bổ sung.",
  Resolved: "Chưa có báo cáo nào đã xử lý.",
  Dismissed: "Chưa có báo cáo nào bị bác bỏ.",
};
function Label({ item }: { item: AdminReportItem }) {
  return (
    <Badge tone={VIOLATION_REPORT_STATUS_TONES[item.status]}>
      {VIOLATION_REPORT_STATUS_LABELS[item.status]}
    </Badge>
  );
}
export default function ViolationsPage() {
  return (
    <Suspense fallback={<LoadingSpinner />}>
      <ViolationsContent />
    </Suspense>
  );
}

function ViolationsContent() {
  const router = useRouter();
  const pathname = usePathname();
  const search = useSearchParams();
  const view = search.get("view") === "flags" ? "flags" : "reports";
  const flagCount = useReputationFlags("Open", 1, 1);
  const openCount = flagCount.data?.totalCount;

  function selectView(nextView: "reports" | "flags") {
    const params = new URLSearchParams(search.toString());
    params.set("view", nextView);
    router.replace(pathname + "?" + params.toString(), { scroll: false });
  }

  return (
    <div className="space-y-5 py-8">
      <h1 className="text-2xl font-bold">Báo cáo vi phạm</h1>
      <div role="group" aria-label="Nhóm quản trị vi phạm" className="flex flex-wrap gap-2">
        <Button
          type="button"
          className="min-h-11"
          variant={view === "reports" ? "primary" : "outline"}
          aria-pressed={view === "reports"}
          onClick={() => selectView("reports")}
        >
          Báo cáo vi phạm
        </Button>
        <Button
          type="button"
          className="min-h-11"
          variant={view === "flags" ? "primary" : "outline"}
          aria-pressed={view === "flags"}
          onClick={() => selectView("flags")}
        >
          Cờ cảnh báo uy tín {openCount ? "(" + openCount + ")" : ""}
        </Button>
      </div>
      {view === "flags" ? (
        <ReputationFlagsScreen
          openCount={openCount}
          refreshCount={() => void flagCount.refetch()}
        />
      ) : <ViolationReports />}
    </div>
  );
}

function ViolationReports() {
  const [status, setStatus] = useState<ViolationReportStatus>("Submitted");
  const [category, setCategory] = useState<ViolationCategory | "">("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<string | null>(null);
  const { notice, setNotice } = useNotice();
  const query = useAdminReports(status, category, page);
  const data = query.data;
  return (
    <div className="space-y-5">
      <p className="rounded-xl bg-amber-100 p-4 text-amber-800">
        Bậc chế tài D23: Lần 1 ghi nhận · Lần 2 cảnh cáo · Từ lần 3 khóa tính
        năng 30–90 ngày · Vi phạm nghiêm trọng có thể khóa vĩnh viễn.
      </p>
      {notice && <NoticeBanner {...notice} onClose={() => setNotice(null)} />}
      <div
        className="flex flex-wrap items-end gap-2"
        role="group"
        aria-label="Lọc báo cáo"
      >
        {statuses.map((value) => (
          <Button
            key={value}
            className="min-h-11"
            variant={value === status ? "primary" : "outline"}
            aria-pressed={value === status}
            onClick={() => {
              setStatus(value);
              setPage(1);
            }}
          >
            {VIOLATION_REPORT_STATUS_LABELS[value]}
            {value === status && data ? ` (${data.totalCount})` : ""}
          </Button>
        ))}
        <div className="w-full sm:w-56">
          <Select
            label="Loại vi phạm"
            value={category}
            options={[
              { value: "", label: "Tất cả" },
              ...Object.entries(VIOLATION_CATEGORY_LABELS).map(
                ([value, label]) => ({ value, label }),
              ),
            ]}
            onChange={(e) => {
              setCategory(e.target.value as ViolationCategory | "");
              setPage(1);
            }}
          />
        </div>
        <Button
          className="min-h-11"
          variant="outline"
          isLoading={query.isFetching}
          onClick={() => void query.refetch()}
        >
          Làm mới
        </Button>
      </div>
      {query.isError && (
        <ErrorAlert
          message={toApiError(query.error).message}
          onRetry={() => void query.refetch()}
        />
      )}
      {!data && !query.isError && <LoadingSpinner />}
      {data?.items.length === 0 && (
        <>
          <EmptyState
            title={
              page > 1 ? "Không có báo cáo trên trang này." : empty[status]
            }
          />
          {page > 1 && (
            <Button className="min-h-11" variant="outline" onClick={() => setPage(page - 1)}>Về trang trước</Button>
          )}
        </>
      )}
      {data && data.items.length > 0 && (
        <>
          <div className="space-y-3 xl:hidden">
            {data.items.map((item) => (
              <article
                key={item.id}
                className="space-y-2 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4"
              >
                <Label item={item} />
                <p className="font-semibold">
                  {VIOLATION_CATEGORY_LABELS[item.category]}
                </p>
                <p>Người báo: {item.reporterName}</p>
                <p>Bị báo cáo: {item.reportedUserName}</p>
                <p>Gửi lúc: {formatVietnamDateTime(item.createdAtUtc)}</p>
                {item.resolvedAtUtc && (
                  <p>Xử lý lúc: {formatVietnamDateTime(item.resolvedAtUtc)}</p>
                )}
                <Button
                  className="min-h-11"
                  variant="outline"
                  onClick={() => setSelected(item.id)}
                >
                  Xem chi tiết
                </Button>
              </article>
            ))}
          </div>
          <div className="hidden xl:block">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Loại vi phạm</TableHead>
                  <TableHead>Người báo</TableHead>
                  <TableHead>Bị báo cáo</TableHead>
                  <TableHead>Gửi lúc</TableHead>
                  <TableHead>Trạng thái</TableHead>
                  <TableHead>Thao tác</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.items.map((item) => (
                  <TableRow key={item.id}>
                    <TableCell>
                      {VIOLATION_CATEGORY_LABELS[item.category]}
                    </TableCell>
                    <TableCell>{item.reporterName}</TableCell>
                    <TableCell>{item.reportedUserName}</TableCell>
                    <TableCell>
                      {formatVietnamDateTime(item.createdAtUtc)}
                      {item.resolvedAtUtc && (
                        <p>
                          Xử lý: {formatVietnamDateTime(item.resolvedAtUtc)}
                        </p>
                      )}
                    </TableCell>
                    <TableCell>
                      <Label item={item} />
                    </TableCell>
                    <TableCell>
                      <Button
                        className="min-h-11"
                        variant="outline"
                        onClick={() => setSelected(item.id)}
                      >
                        Xem
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </>
      )}
      {data && data.totalCount > 20 && (
        <Pagination
          currentPage={page}
          totalPages={Math.ceil(data.totalCount / 20)}
          totalItems={data.totalCount}
          pageSize={20}
          onPageChange={setPage}
        />
      )}
      {selected && (
        <ReportDetailModal
          key={selected}
          id={selected}
          onClose={() => setSelected(null)}
          onResult={(message, role) => {
            setSelected(null);
            setNotice({ message, role });
          }}
        />
      )}
    </div>
  );
}
