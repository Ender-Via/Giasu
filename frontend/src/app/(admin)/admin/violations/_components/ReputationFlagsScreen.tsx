"use client";

import { useState } from "react";
import {
  Button, EmptyState, ErrorAlert, LoadingSpinner, NoticeBanner, Pagination,
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import { formatScore } from "@/lib/format";
import { useNotice } from "@/lib/use-notice";
import {
  REPUTATION_FLAG_KIND_LABELS,
  type ReputationFlagItem,
  type ReputationFlagStatus,
} from "@/types/reputation-flag";
import { FLAG_PAGE_SIZE, useReputationFlags } from "../_lib/reputation-flags-api";
import { ReputationFlagModal } from "./ReputationFlagModal";
import { ReportDetailModal } from "./ReportDetailModal";

const FLAG_TABS = [
  { status: "Open", label: "Chưa xử lý" },
  { status: "Handled", label: "Đã xử lý" },
] as const;

type Selection = { kind: "flag"; item: ReputationFlagItem } | { kind: "report"; id: string };

export function ReputationFlagsScreen({
  openCount,
  refreshCount,
}: {
  openCount?: number;
  refreshCount: () => void;
}) {
  const [status, setStatus] = useState<ReputationFlagStatus>("Open");
  const [page, setPage] = useState(1);
  const [selection, setSelection] = useState<Selection | null>(null);
  const { notice, setNotice } = useNotice();
  const query = useReputationFlags(status, page);
  const data = query.data;
  const totalPages = Math.max(1, Math.ceil((data?.totalCount ?? 0) / FLAG_PAGE_SIZE));

  if (data && !query.isPlaceholderData && page > totalPages) {
    setPage(totalPages);
  }

  function showResult(message: string, role: "status" | "alert") {
    setSelection(null);
    setNotice({ message, role });
  }

  function refresh() {
    void query.refetch();
    refreshCount();
  }

  function openFlag(item: ReputationFlagItem) {
    setSelection({ kind: "flag", item });
  }

  return (
    <section className="space-y-4" aria-label="Danh sách cờ cảnh báo uy tín">
      <p role="note" className="rounded-2xl border border-slate-200 bg-surface-container-low p-4 text-sm text-secondary">
        Cờ cảnh báo không tự khóa tài khoản. Muốn áp chế tài, hãy kết luận qua báo cáo vi phạm.
      </p>
      {notice && <NoticeBanner {...notice} onClose={() => setNotice(null)} />}
      <div role="group" aria-label="Trạng thái cờ" className="flex flex-wrap gap-2">
        {FLAG_TABS.map(({ status: value, label }) => (
          <Button
            key={value}
            type="button"
            variant={status === value ? "primary" : "outline"}
            aria-pressed={status === value}
            className="min-h-11"
            onClick={() => {
              setStatus(value);
              setPage(1);
            }}
          >
            {label}{value === "Open" && openCount !== undefined ? ` (${openCount})` : ""}
          </Button>
        ))}
        <Button
          type="button"
          variant="outline"
          className="min-h-11"
          isLoading={query.isFetching}
          onClick={refresh}
        >
          Làm mới
        </Button>
      </div>

      {query.isError && (
        <ErrorAlert
          title={data ? "Không thể làm mới danh sách cờ" : "Không tải được danh sách cờ"}
          message={toApiError(query.error).message}
          onRetry={refresh}
        />
      )}
      {query.isPending && <LoadingSpinner label="Đang tải cờ cảnh báo..." />}
      {data && data.items.length === 0 && (
        <EmptyState title={status === "Open"
          ? "Không có cờ cảnh báo nào đang chờ xem xét."
          : "Chưa có cờ cảnh báo nào đã xử lý."}
        />
      )}
      {data && data.items.length > 0 && (
        <div aria-busy={query.isFetching}>
          <FlagCards items={data.items} onOpen={openFlag} />
          <FlagTable items={data.items} handled={status === "Handled"} onOpen={openFlag} />
        </div>
      )}
      {data && totalPages > 1 && (
        <Pagination
          currentPage={data.page}
          totalPages={totalPages}
          totalItems={data.totalCount}
          pageSize={FLAG_PAGE_SIZE}
          onPageChange={setPage}
        />
      )}

      {selection?.kind === "flag" && (
        <ReputationFlagModal
          key={selection.item.id}
          item={selection.item}
          onClose={() => setSelection(null)}
          onResult={showResult}
          onOpenReport={(id) => setSelection({ kind: "report", id })}
        />
      )}
      {selection?.kind === "report" && (
        <ReportDetailModal
          key={selection.id}
          id={selection.id}
          onClose={() => setSelection(null)}
          onResult={showResult}
        />
      )}
    </section>
  );
}

interface FlagListProps {
  items: ReputationFlagItem[];
  onOpen: (item: ReputationFlagItem) => void;
}

function FlagCards({ items, onOpen }: FlagListProps) {
  return (
    <div className="space-y-3 xl:hidden">
      {items.map((item) => (
        <article key={item.id} className="space-y-2 rounded-2xl border border-slate-200 p-4 text-sm">
          <h3 className="break-words font-bold">{item.tutor.fullName}</h3>
          <p className="font-semibold">{REPUTATION_FLAG_KIND_LABELS[item.kind]}</p>
          <p className="whitespace-pre-wrap break-words">{item.reason}</p>
          <FlagReputation tutor={item.tutor} />
          <p>Tạo lúc {formatVietnamDateTime(item.createdAtUtc)}</p>
          {item.handledAtUtc && (
            <p>Xử lý bởi {item.handledByName ?? "—"} lúc {formatVietnamDateTime(item.handledAtUtc)}</p>
          )}
          <FlagOpenButton item={item} onOpen={onOpen} />
        </article>
      ))}
    </div>
  );
}

function FlagTable({ items, handled, onOpen }: FlagListProps & { handled: boolean }) {
  return (
    <div className="hidden xl:block">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Gia sư</TableHead>
            <TableHead>Loại</TableHead>
            <TableHead>Lý do</TableHead>
            <TableHead>Uy tín</TableHead>
            <TableHead>Tạo lúc</TableHead>
            {handled && <TableHead>Đã xử lý</TableHead>}
            <TableHead>Thao tác</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {items.map((item) => (
            <TableRow key={item.id}>
              <TableCell className="break-words">{item.tutor.fullName}</TableCell>
              <TableCell>{REPUTATION_FLAG_KIND_LABELS[item.kind]}</TableCell>
              <TableCell className="max-w-xs whitespace-pre-wrap break-words">{item.reason}</TableCell>
              <TableCell><FlagReputation tutor={item.tutor} /></TableCell>
              <TableCell>{formatVietnamDateTime(item.createdAtUtc)}</TableCell>
              {handled && (
                <TableCell>
                  <span>{item.handledByName ?? "—"}</span>
                  {item.handledAtUtc && <p>{formatVietnamDateTime(item.handledAtUtc)}</p>}
                </TableCell>
              )}
              <TableCell><FlagOpenButton item={item} onOpen={onOpen} /></TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

function FlagOpenButton({ item, onOpen }: { item: ReputationFlagItem; onOpen: FlagListProps["onOpen"] }) {
  return (
    <Button
      type="button"
      variant="outline"
      className="min-h-11"
      aria-label={`Xem cờ của ${item.tutor.fullName}`}
      onClick={() => onOpen(item)}
    >
      Xem
    </Button>
  );
}

function FlagReputation({ tutor }: { tutor: ReputationFlagItem["tutor"] }) {
  return (
    <p>
      Uy tín {tutor.reputationScore === null ? "Chưa có" : `${formatScore(tutor.reputationScore)}/100`}
      {" · "}{tutor.oneStarCount}/{tutor.reviewCount} 1 sao
    </p>
  );
}
