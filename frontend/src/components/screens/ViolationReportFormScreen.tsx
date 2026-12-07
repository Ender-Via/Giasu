"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm, useWatch } from "react-hook-form";
import { useAuth } from "@/context/AuthContext";
import { toApiError } from "@/lib/axios";
import {
  DESCRIPTION_MAX_LENGTH,
  DESCRIPTION_MIN_LENGTH,
  MAX_VIOLATION_EVIDENCES,
  useCreateViolationReport,
  useReportTargetApplication,
} from "@/lib/violation-reports-api";
import { EDUCATION_LEVEL_LABELS } from "@/types/catalog";
import {
  VIOLATION_CATEGORY_LABELS,
  type ReportTargetApplication,
  type ViolationCategory,
} from "@/types/violation-report";
import { ApiErrorAlert } from "../ApiErrorAlert";
import { Button } from "../Button";
import { ConfirmDialog } from "../ConfirmDialog";
import { Textarea } from "../Form";
import { EmptyState, ErrorAlert, LoadingSpinner } from "../StateFeedback";
import { EvidenceFilePicker } from "./EvidenceFilePicker";

// pendingHref đặc biệt: người dùng bấm Back của trình duyệt
const BACK_NAVIGATION = "__back__";

type PendingHistoryNavigation = {
  type: "push" | "replace";
  href: string;
};

const CATEGORY_OPTIONS = Object.keys(VIOLATION_CATEGORY_LABELS) as ViolationCategory[];

interface ReportFormValues {
  category: ViolationCategory | "";
  description: string;
}

// Lặp đúng giới hạn và câu thông báo phía client của SCR-COM-04 hành vi 1 (BR-20)
const CATEGORY_VALIDATE = {
  required: (value: string) => value !== "" || "Vui lòng chọn loại vi phạm",
};
const DESCRIPTION_VALIDATE = {
  length: (value: string) => {
    const length = value.trim().length;
    return (
      (length >= DESCRIPTION_MIN_LENGTH && length <= DESCRIPTION_MAX_LENGTH) ||
      "Mô tả từ 20 đến 2000 ký tự"
    );
  },
};

// SCR-COM-04 — Gửi báo cáo vi phạm (FR-30, UC-10). page.tsx của Gia sư và Phụ huynh chỉ render
// component này. Không hiện chế tài áp cho bên kia (FR-30).
export default function ViolationReportFormScreen() {
  return (
    <Suspense fallback={<LoadingSpinner />}>
      <ViolationReportFormContent />
    </Suspense>
  );
}

// [0] Bên còn lại của phiếu. Gia sư không được biết họ tên phụ huynh (FR-07)
function describeTarget(target: ReportTargetApplication, isParent: boolean): string {
  const request = target.request;
  const level = EDUCATION_LEVEL_LABELS[request.educationLevel] ?? request.educationLevel;
  const summary = `${request.subjectName} · ${level}, lớp ${request.studentGradeLevel}`;
  if (isParent && target.tutor) return `${target.tutor.fullName} (Gia sư) — tin ${summary}`;
  return `Phụ huynh của tin ${summary}`;
}

function ViolationReportFormContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user } = useAuth();
  const isParent = user?.role === "Parent";
  const basePath = user ? `/${user.role.toLowerCase()}` : "";
  const reportsPath = `${basePath}/reports`;
  const applicationId = searchParams.get("applicationId")?.trim() || null;

  const target = useReportTargetApplication(applicationId);
  const createReport = useCreateViolationReport();

  const {
    register,
    handleSubmit,
    control,
    formState: { errors, isDirty },
  } = useForm<ReportFormValues>({ defaultValues: { category: "", description: "" } });
  const description = useWatch({ control, name: "description" }) ?? "";
  const [files, setFiles] = useState<File[]>([]);
  const [fileError, setFileError] = useState<string | null>(null);
  const [pendingValues, setPendingValues] = useState<ReportFormValues | null>(null);
  const [submitError, setSubmitError] = useState<unknown>(null);
  const [isLeaveConfirmOpen, setIsLeaveConfirmOpen] = useState(false);
  const [pendingHref, setPendingHref] = useState<string | null>(null);
  // Bản ghi lịch sử phụ (cùng URL) đẩy lên khi form có thay đổi, để nút Back của trình duyệt chỉ
  // bỏ bản ghi này thay vì rời form; khi đó mở hộp thoại xác nhận
  const guardEntryActiveRef = useRef(false);
  // Ghi nhận trước khi pushState bản ghi phụ xem tab này có trang trước để lùi về không
  const hadPriorHistoryRef = useRef<boolean | null>(null);
  const isLeavingRef = useRef(false);
  const pendingNavigateRef = useRef<PendingHistoryNavigation | null>(null);

  const hasChanges = isDirty || files.length > 0;
  const shouldWarnLeave = hasChanges && !createReport.isSuccess;

  useEffect(() => {
    if (hadPriorHistoryRef.current === null) {
      hadPriorHistoryRef.current = window.history.length > 1;
    }
  }, []);

  // Rời trang khi có thay đổi chưa lưu → hỏi lại khi đóng tab/tải lại hoặc bấm liên kết nội bộ
  // (Báo cáo đã gửi, menu DashboardLayout, chuông thông báo) (ui-screens.md §4.3)
  useEffect(() => {
    if (!shouldWarnLeave || isLeavingRef.current) return;
    if (hadPriorHistoryRef.current === null) {
      hadPriorHistoryRef.current = window.history.length > 1;
    }
    if (!guardEntryActiveRef.current) {
      // Chép state của Next.js để bấm Forward vào bản ghi này vẫn được router khôi phục bình thường
      window.history.pushState(window.history.state, "", window.location.href);
      guardEntryActiveRef.current = true;
    }
    function handleBeforeUnload(event: BeforeUnloadEvent) {
      event.preventDefault();
    }
    function handleClickCapture(event: MouseEvent) {
      if (
        event.defaultPrevented ||
        event.button !== 0 ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey
      ) {
        return;
      }
      const targetEl = event.target instanceof Element ? event.target : null;
      const anchor = targetEl?.closest("a[href]");
      if (
        !(anchor instanceof HTMLAnchorElement) ||
        (anchor.target && anchor.target !== "_self") ||
        anchor.hasAttribute("download")
      ) {
        return;
      }
      const targetUrl = new URL(anchor.href, window.location.href);
      if (targetUrl.origin !== window.location.origin) return;
      if (
        targetUrl.pathname + targetUrl.search ===
        window.location.pathname + window.location.search
      ) {
        return;
      }
      event.preventDefault();
      setPendingHref(targetUrl.pathname + targetUrl.search + targetUrl.hash);
      setIsLeaveConfirmOpen(true);
    }
    window.addEventListener("beforeunload", handleBeforeUnload);
    window.addEventListener("click", handleClickCapture, true);
    return () => {
      window.removeEventListener("beforeunload", handleBeforeUnload);
      window.removeEventListener("click", handleClickCapture, true);
    };
  }, [shouldWarnLeave]);

  // Luôn lắng nghe để con trỏ bản ghi phụ không lệch khi form trở lại trống rồi bấm Back
  // hoặc khi cần dọn bản ghi phụ trước lúc chuyển trang
  const shouldWarnLeaveRef = useRef(shouldWarnLeave);
  const reportsPathRef = useRef(reportsPath);
  const routerRef = useRef(router);
  useEffect(() => {
    shouldWarnLeaveRef.current = shouldWarnLeave;
  }, [shouldWarnLeave]);
  useEffect(() => {
    reportsPathRef.current = reportsPath;
  }, [reportsPath]);
  useEffect(() => {
    routerRef.current = router;
  }, [router]);

  useEffect(() => {
    function handlePopState() {
      const pendingNav = pendingNavigateRef.current;
      if (pendingNav) {
        pendingNavigateRef.current = null;
        guardEntryActiveRef.current = false;
        if (pendingNav.type === "replace") {
          routerRef.current.replace(pendingNav.href);
        } else {
          routerRef.current.push(pendingNav.href);
        }
        return;
      }
      if (!guardEntryActiveRef.current) return;
      guardEntryActiveRef.current = false;
      if (!shouldWarnLeaveRef.current) {
        // Form đã trống: bản ghi phụ thừa, lùi tiếp về trang trước hoặc fallback sang danh sách
        isLeavingRef.current = true;
        if (hadPriorHistoryRef.current) {
          window.history.back();
        } else {
          routerRef.current.replace(reportsPathRef.current);
        }
        return;
      }
      // Back vừa bỏ bản ghi phụ: vẫn ở form, hỏi trước khi rời
      setPendingHref(BACK_NAVIGATION);
      setIsLeaveConfirmOpen(true);
    }
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  function navigateAfterPoppingGuard(type: "push" | "replace", href: string) {
    isLeavingRef.current = true;
    if (guardEntryActiveRef.current) {
      guardEntryActiveRef.current = false;
      pendingNavigateRef.current = { type, href };
      window.history.back();
    } else if (type === "replace") {
      router.replace(href);
    } else {
      router.push(href);
    }
  }

  function leave() {
    isLeavingRef.current = true;
    if (hadPriorHistoryRef.current) {
      // Còn bản ghi phụ thì lùi qua cả nó để về đúng trang trước form (ví dụ hội thoại)
      const steps = guardEntryActiveRef.current ? 2 : 1;
      guardEntryActiveRef.current = false;
      window.history.go(-steps);
    } else {
      navigateAfterPoppingGuard("replace", reportsPath);
    }
  }

  function handleCancel() {
    if (shouldWarnLeave) {
      setPendingHref(null);
      setIsLeaveConfirmOpen(true);
    } else {
      leave();
    }
  }

  async function confirmSend() {
    if (!pendingValues || !applicationId || pendingValues.category === "") return;
    setSubmitError(null);
    try {
      await createReport.mutateAsync({
        applicationId,
        category: pendingValues.category,
        description: pendingValues.description.trim(),
        files,
      });
      setPendingValues(null);
      navigateAfterPoppingGuard("replace", `${reportsPath}?sent=1`);
    } catch (err) {
      setPendingValues(null);
      setSubmitError(err);
    }
  }

  const backToApplications = isParent ? "/parent/jobs" : "/tutor/applications";
  const targetStatus = target.isError ? toApiError(target.error).status : null;
  const canRetryTarget = targetStatus !== 400 && targetStatus !== 422;

  // Mở form không có applicationId, hoặc phiếu không thuộc mình (404)
  if (applicationId === null || targetStatus === 404) {
    return (
      <div className="py-8">
        <EmptyState
          title="Chưa chọn phiếu ứng tuyển"
          message="Hãy mở báo cáo từ phiếu ứng tuyển, hồ sơ ứng viên hoặc cuộc trò chuyện."
          actionText={isParent ? "Tin tìm gia sư" : "Ứng tuyển của tôi"}
          onAction={() => router.push(backToApplications)}
        />
      </div>
    );
  }

  return (
    <div className="py-8 space-y-4 sm:space-y-6 max-w-3xl">
      <div className="flex items-center justify-between gap-3">
        <button
          type="button"
          onClick={handleCancel}
          className="inline-flex min-h-11 sm:min-h-0 items-center text-sm font-semibold text-primary hover:underline cursor-pointer"
        >
          ← Quay lại
        </button>
        <Link
          href={reportsPath}
          className="inline-flex min-h-11 sm:min-h-0 items-center text-sm font-semibold text-primary hover:underline"
        >
          Báo cáo đã gửi →
        </Link>
      </div>

      <div className="space-y-1">
        <h1 className="text-2xl font-bold text-on-surface">Báo cáo vi phạm</h1>
        <p className="text-sm text-on-surface-variant">
          Báo cáo gửi cho Quản trị viên. Người bị báo cáo chỉ được báo khi có kết luận vi phạm.
        </p>
      </div>

      {target.isPending ? (
        <LoadingSpinner label="Đang tải phiếu ứng tuyển..." />
      ) : target.data == null ? (
        <ErrorAlert
          title="Không tải được phiếu ứng tuyển"
          message={toApiError(target.error).message}
          onRetry={canRetryTarget ? () => void target.refetch() : undefined}
        />
      ) : (
        <form
          noValidate
          onSubmit={handleSubmit((values) => {
            setSubmitError(null);
            setPendingValues(values);
          })}
          className="space-y-5 rounded-3xl border border-slate-200/90 bg-surface-container-lowest p-4 sm:p-6 shadow-sm"
        >
          {/* [0] Đối tượng */}
          <p className="text-sm text-on-surface">
            <span className="font-semibold">Báo cáo về: </span>
            {describeTarget(target.data, isParent)}
          </p>

          {/* [1] Lỗi từ server */}
          {submitError ? (
            <div className="space-y-2">
              <ApiErrorAlert error={submitError} />
              {toApiError(submitError).status === 409 ? (
                <Link href={reportsPath} className="text-sm font-semibold text-primary hover:underline">
                  Báo cáo đã gửi →
                </Link>
              ) : null}
            </div>
          ) : null}

          {/* [2] Loại vi phạm, bắt đầu chưa chọn */}
          <fieldset className="space-y-2" aria-describedby={errors.category ? "category-error" : undefined}>
            <legend className="text-sm font-semibold text-on-surface">
              Loại vi phạm<span className="ml-1 text-error">*</span>
            </legend>
            <div className="grid gap-2 sm:grid-cols-2">
              {CATEGORY_OPTIONS.map((category) => (
                <label
                  key={category}
                  className={`flex min-h-11 items-center gap-3 rounded-2xl border px-4 py-2 cursor-pointer transition-colors hover:bg-surface-container-low has-[:checked]:border-primary has-[:checked]:bg-primary-fixed/30 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primary/40 ${
                    errors.category ? "border-error" : "border-slate-300"
                  }`}
                >
                  <input
                    type="radio"
                    value={category}
                    className="h-4 w-4 shrink-0 accent-primary"
                    {...register("category", { validate: CATEGORY_VALIDATE })}
                  />
                  <span className="text-sm text-on-surface">{VIOLATION_CATEGORY_LABELS[category]}</span>
                </label>
              ))}
            </div>
            {errors.category ? (
              <p id="category-error" className="text-xs text-error font-medium">
                {errors.category.message}
              </p>
            ) : null}
          </fieldset>

          {/* [3] Mô tả */}
          <Textarea
            label="Mô tả"
            required
            rows={6}
            maxLength={DESCRIPTION_MAX_LENGTH}
            showCount
            currentValue={description}
            helperText="Kể rõ chuyện gì xảy ra, khi nào."
            error={errors.description?.message}
            {...register("description", { validate: DESCRIPTION_VALIDATE })}
          />

          {/* [4] Minh chứng */}
          <EvidenceFilePicker
            label="Minh chứng"
            files={files}
            maxFiles={MAX_VIOLATION_EVIDENCES}
            error={fileError}
            disabled={createReport.isPending}
            onChange={setFiles}
            onError={setFileError}
          />

          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button type="button" variant="outline" className="min-h-11 sm:min-h-0" onClick={handleCancel}>
              Hủy
            </Button>
            {/* [5] Gửi */}
            <Button
              type="submit"
              className="min-h-11 sm:min-h-0"
              isLoading={createReport.isPending}
              disabled={createReport.isPending}
            >
              {createReport.isPending ? "Đang gửi..." : "Gửi báo cáo"}
            </Button>
          </div>
        </form>
      )}

      <ConfirmDialog
        isOpen={pendingValues !== null}
        onClose={() => setPendingValues(null)}
        onConfirm={confirmSend}
        title="Gửi báo cáo vi phạm?"
        message="Sau khi gửi bạn không sửa hay xóa được báo cáo."
        confirmText="Gửi báo cáo"
        variant="warning"
        isLoading={createReport.isPending}
      />

      <ConfirmDialog
        isOpen={isLeaveConfirmOpen}
        onClose={() => {
          // Ở lại sau khi bấm Back: đẩy lại bản ghi phụ, giữ nguyên mô tả và tệp đã chọn
          if (pendingHref === BACK_NAVIGATION && !guardEntryActiveRef.current) {
            window.history.pushState(window.history.state, "", window.location.href);
            guardEntryActiveRef.current = true;
          }
          setIsLeaveConfirmOpen(false);
          setPendingHref(null);
        }}
        onConfirm={() => {
          const targetHref = pendingHref;
          setIsLeaveConfirmOpen(false);
          setPendingHref(null);
          if (targetHref === BACK_NAVIGATION) {
            isLeavingRef.current = true;
            if (hadPriorHistoryRef.current) {
              // Bản ghi phụ đã bị Back bỏ đi, lùi thêm một bước là về trang trước form
              window.history.back();
            } else {
              router.replace(reportsPath);
            }
          } else if (targetHref) {
            navigateAfterPoppingGuard("push", targetHref);
          } else {
            leave();
          }
        }}
        title="Rời trang?"
        message="Bạn có thay đổi chưa lưu. Rời trang?"
        confirmText="Rời trang"
        cancelText="Ở lại"
        variant="warning"
      />
    </div>
  );
}
