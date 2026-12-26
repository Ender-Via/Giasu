"use client";
import Link from "next/link";
import { useParams, useSearchParams, useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import {
  ApiErrorAlert,
  Avatar,
  Badge,
  Button,
  ConfirmDialog,
  EmptyState,
  EndRoadmapButton,
  ErrorAlert,
  LoadingSpinner,
  Modal,
  NoticeBanner,
  ReputationLine,
  RoadmapReviews,
  Textarea,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamShortDate } from "@/lib/datetime";
import { DAY_OF_WEEK_LABELS, ROADMAP_STATUS_LABELS, ROADMAP_STATUS_TONES, type RoadmapDetail } from "@/types/learning-roadmap";
import { formatMoney } from "@/lib/format";
import { useNotice } from "@/lib/use-notice";
import {
  EDUCATION_LEVEL_LABELS,
  TEACHING_MODE_LABELS,
} from "@/types/catalog";
import {
  isRoadmapId,
  useDecision,
  useRoadmap,
} from "../_lib/roadmaps";
import { ParentProgressTab } from "../_components/ParentProgressTab";
import { ParentSessionsTab } from "../_components/ParentSessionsTab";

const date = (s: string | null) => (s ? formatVietnamShortDate(s) : "—");
export default function RoadmapDetailPage() {
  const router = useRouter();
  const search = useSearchParams();
  const requestedTab = search.get("tab");
  const tab =
    requestedTab === "sessions" || requestedTab === "progress"
      ? requestedTab
      : "plan";
  const { id } = useParams<{
    id: string;
  }>();
  const valid = isRoadmapId(id);
  const query = useRoadmap(id);
  const mutation = useDecision(id);
  const { notice, setNotice } = useNotice();
  const [dialog, setDialog] = useState<"approve" | "feedback" | null>(null);
  const [error, setError] = useState<unknown>(null);
  const data = query.data;
  async function decide(value?: string) {
    setError(null);
    try {
      await mutation.mutateAsync({ feedback: value });
      setDialog(null);
      setNotice({
        role: "status",
        message:
          value === undefined
            ? "Đã duyệt lộ trình. Hai bên có thể bắt đầu theo dõi buổi học."
            : "Đã gửi yêu cầu chỉnh sửa cho gia sư.",
      });
    } catch (e) {
      const api = toApiError(e);
      if (api.status === 409 || api.status === 404) {
        setDialog(null);
        setNotice({ role: "alert", message: api.message });
        void query.refetch();
      } else setError(e);
    }
  }
  const missing =
    !valid || (query.isError && toApiError(query.error).status === 404);
  return (
    <div className="space-y-5 py-8">
      <Link
        className="inline-flex min-h-11 items-center text-primary underline"
        href="/parent/roadmaps"
      >
        ← Lộ trình và buổi học
      </Link>
      {notice && <NoticeBanner {...notice} onClose={() => setNotice(null)} />}
      {missing ? (
        <div className="space-y-4 text-center">
          <EmptyState
            title="Không tìm thấy lộ trình."
            message="Lộ trình không tồn tại hoặc không thuộc tài khoản của bạn."
          />
          <Link
            className="inline-flex min-h-11 items-center text-primary underline"
            href="/parent/roadmaps"
          >
            Về danh sách lộ trình
          </Link>
        </div>
      ) : !data ? (
        query.isError ? (
          <ErrorAlert
            message={toApiError(query.error).message}
            onRetry={() => void query.refetch()}
          />
        ) : (
          <LoadingSpinner />
        )
      ) : (
        <>
          {query.isError && (
            <ErrorAlert
              message={toApiError(query.error).message}
              onRetry={() => void query.refetch()}
            />
          )}
          <RoadmapHeader data={data} />
          {data.status === "Active" && (
            <div className="flex justify-end">
              <EndRoadmapButton
                roadmapId={data.id}
                studentName={data.relation.studentName}
                onSuccess={(message) => setNotice({ role: "status", message })}
                onError={(message) => setNotice({ role: "alert", message })}
              />
            </div>
          )}
          {data.status === "Draft" && (
            <p className="rounded-xl bg-slate-100 p-4">
              Gia sư đang soạn lộ trình, bạn sẽ nhận thông báo khi gia sư gửi
              duyệt.
            </p>
          )}
          <ReviewBanner
            data={data}
            onFeedback={() => {
              setError(null);
              setDialog("feedback");
            }}
            onApprove={() => {
              setError(null);
              setDialog("approve");
            }}
          />
          {/* [7] Đánh giá hai chiều (S10-06), chỉ hiện khi Active hoặc Ended */}
          <RoadmapReviews
            roadmapId={data.id}
            applicationId={data.applicationId}
            status={data.status}
            counterpartLabel="gia sư"
            reportPath="/parent/reports/new"
            onSuccess={(message) => setNotice({ role: "status", message })}
          />
          <div
            className="flex flex-wrap gap-2"
            role="group"
            aria-label="Nội dung lộ trình"
          >
            {(
              [
                { value: "plan", label: "Lộ trình & Kế hoạch" },
                { value: "sessions", label: "Buổi học & Xác nhận" },
                { value: "progress", label: "Điểm số & Tiến độ" },
              ] as const
            ).map((item) => (
              <Button
                key={item.value}
                className="min-h-11"
                variant={tab === item.value ? "primary" : "outline"}
                aria-pressed={tab === item.value}
                onClick={() => {
                  const params = new URLSearchParams(search.toString());
                  params.set("tab", item.value);
                  router.replace(`?${params.toString()}`, { scroll: false });
                }}
              >
                {item.label}
              </Button>
            ))}
          </div>
          {tab === "sessions" && (
            data.status === "Draft" ? (
              <EmptyState title="Chưa có buổi học nào được ghi nhận." />
            ) : <ParentSessionsTab key={data.id} roadmap={data} />
          )}
          {tab === "progress" && <ParentProgressTab key={data.id} roadmap={data} />}
          {tab === "plan" && <PlanSection data={data} />}
          <DecisionDialogs key={dialog ?? "none"}
            data={data}
            dialog={dialog}
            error={error}
            pending={mutation.isPending}
            onClose={() => { setDialog(null); setError(null); }}
            onDecide={decide}
          />
        </>
      )}
    </div>
  );
}

function RoadmapHeader({ data }: { data: RoadmapDetail }) {
  return (
    <header>
      <h1 className="text-2xl font-bold">
        {data.relation.subjectName} · Học sinh {data.relation.studentName} (Lớp{" "}
        {data.relation.studentGradeLevel})
      </h1>
      <div className="mt-2">
        <Badge
          tone={ROADMAP_STATUS_TONES[data.status]}
        >
          {ROADMAP_STATUS_LABELS[data.status]}
        </Badge>
      </div>
      <div className="mt-2 flex items-center gap-3">
        <Avatar
          name={data.relation.counterpart.fullName}
          url={data.relation.counterpart.avatarUrl}
        />
        <p className="min-w-0">
            Gia sư: {data.relation.counterpart.fullName} ·{" "}
            <a
              className="text-primary underline"
              href={"tel:" + data.relation.counterpart.phone}
            >
              {data.relation.counterpart.phone}
            </a>{" "}
            · {formatMoney(data.feePerSession)}/buổi · Bắt đầu{" "}
            {date(data.startDate)}
        </p>
      </div>
      <ReputationLine
        className="mt-1"
        label="Uy tín gia sư"
        reputation={data.relation.counterpart.reputation}
      />
    </header>
  );
}
function ReviewBanner({
  data,
  onFeedback,
  onApprove,
}: {
  data: RoadmapDetail;
  onFeedback: () => void;
  onApprove: () => void;
}) {
  return (
    data.status === "PendingParent" && (
      <div className="flex flex-wrap items-center gap-2 rounded-xl bg-amber-100 p-4 text-amber-800">
        <span className="mr-auto">Lộ trình đang chờ bạn duyệt.</span>
        <Button
          className="min-h-11"
          variant="outline"
          onClick={() => {
            onFeedback();
          }}
        >
          Yêu cầu sửa
        </Button>
        <Button
          className="min-h-11"
          onClick={() => {
            onApprove();
          }}
        >
          Đồng ý lộ trình
        </Button>
      </div>
    )
  );
}
function PlanSection({ data }: { data: RoadmapDetail }) {
  return (
    <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
      <h2 className="text-xl font-bold">Lộ trình &amp; Kế hoạch</h2>
      <dl className="grid gap-3 sm:grid-cols-2">
        <div>
          <dt>Mục tiêu</dt>
          <dd className="whitespace-pre-wrap">{data.goal}</dd>
        </div>
        <div>
          <dt>Cấp học</dt>
          <dd>
            {EDUCATION_LEVEL_LABELS[
              data.relation.educationLevel
            ] ?? data.relation.educationLevel}
          </dd>
        </div>
        <div>
          <dt>Hình thức</dt>
          <dd>
            {TEACHING_MODE_LABELS[data.relation.teachingMode] ??
              data.relation.teachingMode}
          </dd>
        </div>
        <div>
          <dt>Khu vực</dt>
          <dd>
            {[data.relation.address, data.relation.ward, data.relation.province]
              .filter(Boolean)
              .join(", ") || "Trực tuyến"}
          </dd>
        </div>
        <div>
          <dt>Ngày bắt đầu – kết thúc</dt>
          <dd>
            {date(data.startDate)} – {date(data.endDate)}
          </dd>
        </div>
        <div>
          <dt>Học phí</dt>
          <dd>{formatMoney(data.feePerSession)}/buổi</dd>
        </div>
        <div>
          <dt>Số buổi mỗi tuần</dt>
          <dd>{data.relation.sessionsPerWeek}</dd>
        </div>
        <div>
          <dt>Lịch học</dt>
          <dd>
            {data.scheduleSlots.map((slot, i) => (
              <p key={i}>
                {DAY_OF_WEEK_LABELS[slot.dayOfWeek] ?? "Không xác định"}{" "}
                · {slot.startTime} – {slot.endTime}
              </p>
            ))}
          </dd>
        </div>
        <div>
          <dt>Ghi chú lịch</dt>
          <dd className="whitespace-pre-wrap">{data.scheduleNote || "—"}</dd>
        </div>
        <div>
          <dt>Yêu cầu</dt>
          <dd className="whitespace-pre-wrap">{data.relation.requirements}</dd>
        </div>
        {data.parentFeedback && (
          <div>
            <dt>Góp ý của phụ huynh</dt>
            <dd className="whitespace-pre-wrap">{data.parentFeedback}</dd>
          </div>
        )}
      </dl>
      <h3 className="text-lg font-semibold">Kế hoạch theo tuần</h3>
      <ol className="space-y-3">
        {[...data.planItems]
          .sort((a, b) => a.weekNumber - b.weekNumber)
          .map((item) => (
            <li key={item.id} className="rounded-xl bg-slate-50 p-3">
              <strong>Tuần {item.weekNumber}</strong> · {item.plannedSessions}{" "}
              buổi · {item.isDone ? "Đã dạy xong" : "Chưa hoàn thành"}
              <p className="whitespace-pre-wrap">{item.plannedContent}</p>
            </li>
          ))}
      </ol>
    </section>
  );
}
function DecisionDialogs({
  data,
  dialog,
  error,
  pending,
  onClose,
  onDecide,
}: {
  data: RoadmapDetail;
  dialog: "approve" | "feedback" | null;
  error: unknown;
  pending: boolean;
  onClose: () => void;
  onDecide: (value?: string) => Promise<void>;
}) {
  const { register, handleSubmit, reset, formState: { errors } } = useForm<{ feedback: string }>({ defaultValues: { feedback: "" } });
  const close = () => { reset(); onClose(); };
  return (
    <>
      <ConfirmDialog
        isOpen={dialog === "approve"}
        title="Đồng ý lộ trình?"
        message={
          <>
            {error && (
              <span role="alert">
                {toApiError(error).message}
                <br />
              </span>
            )}
            Đồng ý lộ trình học môn {data.relation.subjectName} với gia sư{" "}
            {data.relation.counterpart.fullName}? Lộ trình sẽ bắt đầu hoạt động
            và lên lịch buổi học.
          </>
        }
        confirmText="Đồng ý"
        isLoading={pending}
        onClose={close}
        onConfirm={() => onDecide()}
      />
      <Modal
        isOpen={dialog === "feedback"}
        title="Yêu cầu sửa lộ trình"
        onClose={() => {
          if (!pending) close();
        }}
        closeOnEscape={!pending}
        closeOnBackdropClick={!pending}
        showCloseButton={!pending}
      >
        <form
          noValidate
          className="space-y-4"
          onSubmit={handleSubmit(({ feedback }) => void onDecide(feedback.trim()))}
        >
          <ApiErrorAlert error={error} />
          <Textarea
            autoFocus
            label="Góp ý"
            required
            maxLength={1000}
            showCount
            disabled={pending}
            {...register("feedback", { validate: (value) => (value.trim().length >= 1 && value.trim().length <= 1000) || "Góp ý từ 1 đến 1000 ký tự" })}
            error={errors.feedback?.message}
          />
          <div className="flex justify-end gap-2">
            <Button
              className="min-h-11"
              variant="outline"
              disabled={pending}
              onClick={close}
            >
              Hủy
            </Button>
            <Button className="min-h-11" type="submit" isLoading={pending}>
              Gửi yêu cầu
            </Button>
          </div>
        </form>
      </Modal>
    </>
  );
}
