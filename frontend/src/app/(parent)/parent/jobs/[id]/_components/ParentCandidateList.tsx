"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import {
  Avatar, Badge, Button, EmptyState, ErrorAlert, LoadingSpinner, Pagination, Table,
  TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import { formatMoney } from "@/lib/format";
import { EDUCATION_LEVEL_LABELS, TEACHING_MODE_LABELS } from "@/types/catalog";

import {
  CANDIDATE_PAGE_SIZE, UUID_PATTERN, useHiredCandidate, useParentCandidates, type CandidateGroup, type CandidateItem,
} from "../../../_lib/parent-candidates-api";
import { ACTION_LINK, REQUEST_STATUS, requestHeading } from "../../../_lib/parent-request-display";
import { useParentRequest } from "../../../_lib/parent-requests-api";
import { CandidateStatus, CandidateVerification } from "../../../candidates/_components/CandidateBadges";

const GROUPS: { id: CandidateGroup; label: string }[] = [
  { id: "all", label: "Tất cả" },
  { id: "waiting", label: "Đang xét" },
  { id: "trial", label: "Mời dạy thử" },
  { id: "closed", label: "Đã kết thúc" },
];

const BACK_LINK = "inline-flex min-h-11 items-center text-sm font-semibold text-primary hover:underline";

function profileHref(candidate: CandidateItem) {
  return "/parent/candidates/" + candidate.id;
}

function candidateArea(candidate: CandidateItem) {
  const { teachingMode, teachingWards, province } = candidate.profile;
  return teachingMode === "Online" ? "Trực tuyến" : [province, ...teachingWards].filter(Boolean).join(" — ") || "—";
}

function CandidateName({ candidate }: { candidate: CandidateItem }) {
  return (
    <div className="flex items-center gap-3">
      <Avatar name={candidate.tutor.fullName} url={candidate.tutor.avatarUrl} />
      <div className="min-w-0">
        <p className="mb-1 break-words font-semibold text-on-surface">{candidate.tutor.fullName}</p>
        <CandidateVerification verifiedLabel="Đã xác thực" verified={candidate.tutor.verificationStatus === "Verified"} />
      </div>
    </div>
  );
}

function CandidateProfileSummary({ candidate }: { candidate: CandidateItem }) {
  return (
    <>
      <p className="break-words font-semibold text-on-surface">{candidate.profile.title}</p>
      <p className="break-words text-xs text-on-surface-variant">
        {candidate.profile.subjectNames.join(", ")} · {EDUCATION_LEVEL_LABELS[candidate.profile.educationLevel]}
      </p>
    </>
  );
}

function CandidateStatusSummary({ candidate }: { candidate: CandidateItem }) {
  return (
    <div className="space-y-1">
      <CandidateStatus status={candidate.status} />
      <p className="text-xs text-on-surface-variant">Gửi {formatVietnamDateTime(candidate.createdAtUtc)}</p>
      {candidate.status === "TrialInvited" && candidate.trialScheduledAtUtc && (
        <p className="text-xs text-on-surface-variant">
          Dạy thử {formatVietnamDateTime(candidate.trialScheduledAtUtc)}
        </p>
      )}
    </div>
  );
}

function CandidateResults({ candidates }: { candidates: CandidateItem[] }) {
  const router = useRouter();
  return (
    <>
      <ul className="space-y-3 xl:hidden">
        {candidates.map((candidate) => (
          <li key={candidate.id}>
            <Link
              href={profileHref(candidate)}
              prefetch={false}
              className="block space-y-3 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4 shadow-sm hover:bg-surface-container-low focus-visible:outline-2 focus-visible:outline-primary"
              aria-label={"Xem hồ sơ " + candidate.tutor.fullName}
            >
              <div><CandidateName candidate={candidate} /></div>
              <div><CandidateProfileSummary candidate={candidate} /></div>
              <dl className="grid gap-2 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-on-surface-variant">Khu vực</dt>
                  <dd>{candidateArea(candidate)}</dd>
                </div>
                <div>
                  <dt className="text-on-surface-variant">Học phí mong muốn</dt>
                  <dd>{formatMoney(candidate.profile.expectedFeePerSession)}/buổi</dd>
                </div>
              </dl>
              <CandidateStatusSummary candidate={candidate} />
              <span className="inline-flex min-h-11 items-center text-sm font-semibold text-primary">Xem hồ sơ →</span>
            </Link>
          </li>
        ))}
      </ul>

      <Table containerClassName="hidden xl:block">
        <TableHeader>
          <TableRow>
            <TableHead scope="col">Gia sư</TableHead>
            <TableHead scope="col">Hồ sơ</TableHead>
            <TableHead scope="col">Khu vực</TableHead>
            <TableHead scope="col">Học phí</TableHead>
            <TableHead scope="col">Trạng thái</TableHead>
            <TableHead scope="col">Thao tác</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {candidates.map((candidate) => (
            <TableRow
              key={candidate.id}
              className="cursor-pointer focus-within:bg-surface-container-low"
              onClick={(event) => {
                if (event.target instanceof Element && event.target.closest("a")) return;
                router.push(profileHref(candidate));
              }}
            >
              <TableCell><CandidateName candidate={candidate} /></TableCell>
              <TableCell><CandidateProfileSummary candidate={candidate} /></TableCell>
              <TableCell className="break-words">{candidateArea(candidate)}</TableCell>
              <TableCell>{formatMoney(candidate.profile.expectedFeePerSession)}/buổi</TableCell>
              <TableCell><CandidateStatusSummary candidate={candidate} /></TableCell>
              <TableCell>
                <Link
                  href={profileHref(candidate)}
                  prefetch={false}
                  aria-label={"Xem hồ sơ " + candidate.tutor.fullName}
                  className="inline-flex min-h-11 items-center whitespace-nowrap font-semibold text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary"
                >
                  Xem hồ sơ
                </Link>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </>
  );
}

export function ParentCandidateList({ requestId }: { requestId: string }) {
  const [group, setGroup] = useState<CandidateGroup>("all");
  const [page, setPage] = useState(1);
  const validId = UUID_PATTERN.test(requestId);
  const requestQuery = useParentRequest(validId ? requestId : undefined);
  const candidatesQuery = useParentCandidates(requestId, page, validId, group);
  const allCandidates = useParentCandidates(requestId, 1, validId && group !== "all");
  const request = requestQuery.data;
  const candidates = candidatesQuery.data;
  const lastPage = candidates
    ? Math.max(1, Math.ceil(candidates.totalCount / CANDIDATE_PAGE_SIZE))
    : page;
  if (!candidatesQuery.isPlaceholderData && page > lastPage) {
    setPage(lastPage);
  }
  const isHired = request?.status === "Hired";
  const winner = useHiredCandidate(requestId, isHired);
  const missing = !validId || (requestQuery.isError && toApiError(requestQuery.error).status === 404)
    || (candidatesQuery.isError && toApiError(candidatesQuery.error).status === 404);
  const visible = candidates?.items ?? [];
  const allCount = group === "all" ? candidates?.totalCount : allCandidates.data?.totalCount;
  const winnerName = winner.data?.tutor.fullName;
  const area = request?.teachingMode === "Online" ? null : [request?.province, request?.ward].filter(Boolean).join(" — ");

  return (
    <div className="space-y-5 py-8">
      <Link href="/parent/jobs" className={BACK_LINK}>← Tin tìm gia sư</Link>
      <h1 className="text-2xl font-bold text-on-surface">Ứng viên của tin</h1>
      {missing ? (
        <div className="space-y-3 text-center">
          <EmptyState title="Không tìm thấy tin." message="Tin không còn tồn tại hoặc không thuộc tài khoản của bạn." />
          <Link href="/parent/jobs" className={ACTION_LINK}>Về danh sách tin</Link>
        </div>
      ) : !request ? (
        requestQuery.isError
          ? <ErrorAlert message={toApiError(requestQuery.error).message} onRetry={() => void requestQuery.refetch()} />
          : <LoadingSpinner label="Đang tải tin tìm gia sư..." />
      ) : (
        <>
          <section className="space-y-2 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <h2 className="break-words font-semibold text-on-surface">
                {requestHeading(request)} — {request.studentName} (Lớp {request.studentGradeLevel})
              </h2>
              <Badge tone={REQUEST_STATUS[request.status].tone}>{REQUEST_STATUS[request.status].label}</Badge>
            </div>
            <p className="text-sm text-on-surface-variant">
              {TEACHING_MODE_LABELS[request.teachingMode]}{area && " · " + area}
              {" · "}{formatMoney(request.minFee)} – {formatMoney(request.maxFee)}/buổi
            </p>
          </section>

          {requestQuery.isError && (
            <ErrorAlert title="Không thể làm mới thông tin tin" message={toApiError(requestQuery.error).message} onRetry={() => void requestQuery.refetch()} />
          )}
          {isHired && (
            <p role="status" className="rounded-2xl border border-primary/20 bg-primary-fixed/30 p-4 text-sm font-semibold text-on-surface">
              {winnerName ? "Bạn đã nhận gia sư " + winnerName + " cho tin này." : "Bạn đã nhận gia sư cho tin này."}
            </p>
          )}
          {request.status === "Closed" && (
            <p role="status" className="rounded-2xl bg-surface-container-low p-4 text-sm text-on-surface-variant">Tin đã đóng.</p>
          )}

          <div role="group" aria-label="Lọc ứng viên" className="flex flex-wrap gap-2">
            {GROUPS.map((item) => (
              <Button key={item.id} className="min-h-11" variant={group === item.id ? "primary" : "outline"}
                aria-pressed={group === item.id} onClick={() => { setGroup(item.id); setPage(1); }}
              >
                {item.label}{item.id === "all" && allCount !== undefined ? " " + allCount : ""}
              </Button>
            ))}
          </div>
          {!candidates ? (
            candidatesQuery.isError
              ? <ErrorAlert message={toApiError(candidatesQuery.error).message} onRetry={() => void candidatesQuery.refetch()} />
              : <LoadingSpinner label="Đang tải ứng viên..." />
          ) : (
            <div className="space-y-4" aria-busy={candidatesQuery.isFetching}>
              {candidatesQuery.isError && (
                <ErrorAlert title="Không thể làm mới danh sách ứng viên" message={toApiError(candidatesQuery.error).message} onRetry={() => void candidatesQuery.refetch()} />
              )}
              {candidates.totalCount === 0 && group === "all" ? (
                <EmptyState
                  title="Chưa có gia sư nào ứng tuyển tin này."
                  message={request.status === "Recruiting"
                    ? "Tin đang hiển thị với gia sư, bạn sẽ nhận thông báo khi có ứng viên."
                    : "Danh sách ứng viên của tin đang trống."}
                />
              ) : visible.length > 0 ? (
                <CandidateResults candidates={visible} />
              ) : (
                <EmptyState title="Không có ứng viên nào ở nhóm này." message="Chọn nhóm khác để xem ứng viên." />
              )}
              {candidates.totalCount > CANDIDATE_PAGE_SIZE && (
                <Pagination
                  currentPage={candidates.page}
                  totalPages={Math.ceil(candidates.totalCount / CANDIDATE_PAGE_SIZE)}
                  totalItems={candidates.totalCount}
                  pageSize={CANDIDATE_PAGE_SIZE}
                  onPageChange={(nextPage) => { if (!candidatesQuery.isPlaceholderData) setPage(nextPage); }}
                />
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
