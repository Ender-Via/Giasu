"use client";
import { useState } from "react";
import {
  Badge,
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorAlert,
  Input,
  LoadingSpinner,
  Modal,
  Select,
  Textarea,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { formatVietnamDateTime } from "@/lib/datetime";
import {
  VIOLATION_CATEGORY_LABELS,
  VIOLATION_REPORT_STATUS_LABELS,
  VIOLATION_REPORT_STATUS_TONES,
} from "@/types/violation-report";
import {
  useAdminReport,
  useAdminReportAction,
  useAdminReportMessages,
  type Action,
  type Sanction,
} from "../_lib/admin-violations-api";
const sanctions: Record<Sanction, string> = {
  None: "Không chế tài",
  Warning: "Cảnh cáo",
  FeatureLock: "Khóa tính năng",
  PermanentBan: "Khóa vĩnh viễn",
};
type Mode = "request-evidence" | "dismiss" | "resolve";
export function ReportDetailModal({
  id,
  onClose,
  onResult,
}: {
  id: string;
  onClose: () => void;
  onResult: (message: string, role: "status" | "alert") => void;
}) {
  const report = useAdminReport(id);
  const messages = useAdminReportMessages(id);
  const mutation = useAdminReportAction(id);
  const [mode, setMode] = useState<Mode | null>(null);
  const [value, setValue] = useState("");
  const [chosen, setChosen] = useState<Sanction | null>(null);
  const [days, setDays] = useState("");
  const [error, setError] = useState("");
  const [confirm, setConfirm] = useState<Action | null>(null);
  const [images, setImages] = useState<Record<string, number>>({});
  const item = report.data;
  const sanction = chosen ?? item?.suggestedSanction ?? "None";
  function begin(next: Mode) {
    setValue("");
    setError("");
    setDays("");
    setChosen(null);
    setMode(next);
  }
  function prepare() {
    const cleaned = value.trim();
    if (cleaned.length < 1 || cleaned.length > 500) {
      setError(
        mode === "request-evidence"
          ? "Lời nhắn yêu cầu bổ sung từ 1 đến 500 ký tự"
          : mode === "dismiss"
            ? "Lý do bác bỏ từ 1 đến 500 ký tự"
            : "Kết luận xử lý từ 1 đến 500 ký tự",
      );
      return;
    }
    if (
      mode === "resolve" &&
      sanction === "FeatureLock" &&
      (!/^\d+$/.test(days) || Number(days) < 30 || Number(days) > 90)
    ) {
      setError("Số ngày khóa tính năng từ 30 đến 90 ngày");
      return;
    }
    setError("");
    if (mode === "request-evidence")
      setConfirm({ kind: mode, message: cleaned });
    else if (mode === "dismiss") setConfirm({ kind: mode, reason: cleaned });
    else if (mode === "resolve")
      setConfirm({
        kind: mode,
        resolution: cleaned,
        sanctionType: sanction,
        ...(sanction === "FeatureLock" ? { lockDays: Number(days) } : {}),
      });
  }
  async function execute() {
    if (!confirm) return;
    try {
      await mutation.mutateAsync(confirm);
      onResult(
        confirm.kind === "request-evidence"
          ? "Đã gửi yêu cầu bổ sung minh chứng."
          : confirm.kind === "dismiss"
            ? "Đã bác bỏ báo cáo."
            : "Đã kết luận vi phạm.",
        "status",
      );
    } catch (e) {
      const api = toApiError(e);
      setConfirm(null);
      if (api.status === 409 || api.status === 404)
        onResult(api.message, "alert");
      else setError(api.errors?.join(" ") || api.message);
    }
  }
  return (
    <>
      <Modal
        isOpen
        onClose={() => {
          if (!mutation.isPending && !confirm) onClose();
        }}
        title="Chi tiết báo cáo vi phạm"
        size="xl"
        className="max-h-[calc(100dvh-2rem)] overflow-y-auto"
        closeOnEscape={!mutation.isPending && !confirm}
        closeOnBackdropClick={!mutation.isPending && !confirm}
        showCloseButton={!mutation.isPending && !confirm}
      >
        {report.isError && (
          <ErrorAlert
            message={toApiError(report.error).message}
            onRetry={() => void report.refetch()}
          />
        )}
        {!item && !report.isError && <LoadingSpinner />}
        {item && (
          <div className="space-y-4">
            <div>
              <Badge tone={VIOLATION_REPORT_STATUS_TONES[item.status]}>
                {VIOLATION_REPORT_STATUS_LABELS[item.status]}
              </Badge>{" "}
              · {VIOLATION_CATEGORY_LABELS[item.category]} · Gửi{" "}
              {formatVietnamDateTime(item.createdAtUtc)}
            </div>
            {[
              { name: "Người báo cáo", party: item.reporter },
              { name: "Bị báo cáo", party: item.reportedUser },
            ].map(({ name, party }) => (
              <p key={name}>
                <strong>{name}:</strong> {party.fullName} ({party.role === "Tutor" ? "Gia sư" : party.role === "Parent" ? "Phụ huynh" : party.role}) ·{" "}
                {party.email} · {party.phone || "—"}
              </p>
            ))}
            <p>
              <strong>Phiếu ứng tuyển:</strong> {item.application.subjectName} ·{" "}
              {item.application.requestTitle || "—"} · {item.application.status}
            </p>
            <p className="whitespace-pre-wrap break-words">
              <strong>Mô tả:</strong> {item.description}
            </p>
            <section>
              <h3 className="font-bold">
                Minh chứng ({item.evidences.length})
              </h3>
              <div className="grid gap-3 sm:grid-cols-2">
                {item.evidences.map((file) => (
                  <div className="rounded-xl border p-3" key={file.id}>
                    {!file.url || images[file.id] === 2 ? (
                      <p>{file.fileName} (không tải được)</p>
                    ) : /\.pdf$/i.test(file.fileName) ? (
                      <a
                        className="inline-flex min-h-11 items-center text-primary underline"
                        href={file.url}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Mở {file.fileName}
                      </a>
                    ) : (
                      <>
                        {/* eslint-disable-next-line @next/next/no-img-element -- URL minh chứng ký động */}
                        <img
                          src={file.url}
                          alt={file.fileName}
                          className="max-h-64 w-full object-contain"
                          onError={() => {
                            if (!images[file.id]) {
                              setImages((s) => ({ ...s, [file.id]: 1 }));
                              void report.refetch();
                            } else setImages((s) => ({ ...s, [file.id]: 2 }));
                          }}
                        />
                        <p>{file.fileName}</p>
                      </>
                    )}
                  </div>
                ))}
              </div>
            </section>
            {item.evidenceRequest && (
              <p className="whitespace-pre-wrap">
                <strong>Yêu cầu bổ sung:</strong> {item.evidenceRequest}
              </p>
            )}
            {item.supplementNote && (
              <p className="whitespace-pre-wrap">
                <strong>Ghi chú bổ sung:</strong> {item.supplementNote}
              </p>
            )}
            {item.resolution && (
              <p className="whitespace-pre-wrap">
                <strong>Kết luận:</strong> {item.resolution} ·{" "}
                {item.handledByName || "—"}
              </p>
            )}
            <section>
              <h3 className="font-bold">Lịch sử người bị báo cáo</h3>
              <p>
                {item.history.resolvedCountLast6Months} vi phạm đã xử lý trong
                180 ngày gần nhất.
              </p>
              <h4 className="font-semibold">Các báo cáo khác</h4>
              {item.history.otherReports.length === 0 ? (
                <p>Không có báo cáo khác.</p>
              ) : (
                <ul>
                  {item.history.otherReports.map((row) => (
                    <li key={row.id}>
                      {VIOLATION_CATEGORY_LABELS[row.category]} ·{" "}
                      {VIOLATION_REPORT_STATUS_LABELS[row.status]} ·{" "}
                      {formatVietnamDateTime(row.createdAtUtc)}{" "}
                      {row.resolution && `· ${row.resolution}`}
                    </li>
                  ))}
                </ul>
              )}
              <h4 className="font-semibold">Chế tài đã áp</h4>
              {item.history.sanctions.length === 0 ? (
                <p>Chưa có chế tài.</p>
              ) : (
                <ul>
                  {item.history.sanctions.map((row) => (
                    <li key={row.id}>
                      {sanctions[row.type]} · {row.reason} · {row.createdByName}{" "}
                      · {formatVietnamDateTime(row.createdAtUtc)}{" "}
                      {row.lockedUntilUtc &&
                        `· Đến ${formatVietnamDateTime(row.lockedUntilUtc)}`}
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <section>
              <h3 className="font-bold">Tin nhắn hội thoại của phiếu</h3>
              {messages.isError && (
                <ErrorAlert
                  message={toApiError(messages.error).message}
                  onRetry={() => void messages.refetch()}
                />
              )}{" "}
              {messages.isLoading && <LoadingSpinner />}
              {messages.hasNextPage && (
                <Button
                  className="min-h-11"
                  variant="outline"
                  isLoading={messages.isFetchingNextPage}
                  onClick={() => void messages.fetchNextPage()}
                >
                  Xem tin cũ hơn
                </Button>
              )}
              {messages.data?.pages.every(
                (page) => page.items.length === 0,
              ) && (
                <EmptyState title="Chưa có tin nhắn nào trong hội thoại của phiếu ứng tuyển này." />
              )}
              <ul>
                {messages.data?.pages
                  .slice()
                  .reverse()
                  .flatMap((page) => page.items)
                  .map((m) => (
                    <li className="border-b py-2" key={m.id}>
                      <strong>{m.senderName}</strong> ·{" "}
                      {formatVietnamDateTime(m.sentAtUtc)}
                      <p className="whitespace-pre-wrap break-words">
                        {m.content}
                      </p>
                    </li>
                  ))}
              </ul>
            </section>
            {item.status === "Submitted" && (
              <section className="space-y-3">
                <h3 className="font-bold">Xử lý báo cáo</h3>
                <div className="flex flex-wrap gap-2">
                  <Button
                    className="min-h-11"
                    variant="outline"
                    onClick={() => begin("request-evidence")}
                  >
                    Yêu cầu bổ sung
                  </Button>
                  <Button
                    className="min-h-11"
                    variant="outline"
                    onClick={() => begin("dismiss")}
                  >
                    Bác bỏ
                  </Button>
                  <Button className="min-h-11" onClick={() => begin("resolve")}>
                    Kết luận vi phạm &amp; chế tài
                  </Button>
                </div>
                {mode && (
                  <>
                    <Textarea
                      autoFocus
                      label={
                        mode === "request-evidence"
                          ? "Lời nhắn yêu cầu bổ sung"
                          : mode === "dismiss"
                            ? "Lý do bác bỏ"
                            : "Kết luận xử lý"
                      }
                      value={value}
                      onChange={(e) => setValue(e.target.value)}
                      maxLength={500}
                      showCount
                      currentValue={value}
                      disabled={mutation.isPending}
                    />
                    {mode === "resolve" && (
                      <>
                        <Select
                          label="Chế tài"
                          value={sanction}
                          onChange={(e) =>
                            setChosen(e.target.value as Sanction)
                          }
                          options={[
                            {
                              value: item.suggestedSanction,
                              label: `Theo bậc D23 — vi phạm lần ${item.history.resolvedCountLast6Months + 1}: ${sanctions[item.suggestedSanction]}`,
                            },
                            ...(item.suggestedSanction !== "PermanentBan"
                              ? [
                                  {
                                    value: "PermanentBan",
                                    label:
                                      "Khóa vĩnh viễn — vi phạm nghiêm trọng",
                                  },
                                ]
                              : []),
                          ]}
                        />
                        {sanction === "FeatureLock" && (
                          <Input
                            label="Số ngày khóa"
                            type="number"
                            min={30}
                            max={90}
                            step={1}
                            value={days}
                            onChange={(e) => setDays(e.target.value)}
                          />
                        )}
                      </>
                    )}
                    {error && <ErrorAlert message={error} />}
                    <Button
                      className="min-h-11"
                      onClick={prepare}
                      disabled={mutation.isPending}
                    >
                      {mode === "resolve"
                        ? "Xác nhận kết luận"
                        : mode === "dismiss"
                          ? "Tiếp tục bác bỏ"
                          : "Tiếp tục yêu cầu bổ sung"}
                    </Button>
                  </>
                )}
              </section>
            )}
          </div>
        )}
      </Modal>
      {confirm && item && (
        <ConfirmDialog
          isOpen
          title="Xác nhận xử lý"
          message={
            confirm.kind === "request-evidence"
              ? "Gửi yêu cầu bổ sung minh chứng cho người báo cáo?"
              : confirm.kind === "dismiss"
                ? "Bác bỏ báo cáo này? Chỉ người báo cáo nhận thông báo kết quả."
                : `Kết luận đối với ${item.reportedUser.fullName}: ${sanctions[confirm.sanctionType]}${confirm.sanctionType === "FeatureLock" ? ` trong ${confirm.lockDays} ngày` : confirm.sanctionType === "PermanentBan" ? "; tài khoản sẽ bị khóa đăng nhập vĩnh viễn" : ""}?`
          }
          variant={
            confirm.kind === "resolve" &&
            (confirm.sanctionType === "FeatureLock" ||
              confirm.sanctionType === "PermanentBan")
              ? "danger"
              : "primary"
          }
          confirmText="Xác nhận"
          isLoading={mutation.isPending}
          onClose={() => setConfirm(null)}
          onConfirm={execute}
        />
      )}
    </>
  );
}
