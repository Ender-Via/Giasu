"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm, useWatch } from "react-hook-form";
import {
  ApiErrorAlert,
  Button,
  ConfirmDialog,
  ErrorAlert,
  Icons,
  LoadingSpinner,
  Select,
  Textarea,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { AVAILABILITY_LABELS, type TutorProfileResponse } from "@/types/tutor-profile";
import {
  APPLY_INTRODUCTION_VALIDATE,
  APPLY_PROFILE_VALIDATE,
  MAX_INTRODUCTION_LENGTH,
  MAX_OPEN_APPLICATIONS,
  type ApplyFormValues,
} from "../../../applications/_lib/tutor-application-rules";
import {
  useApplyToJob,
  useMyApplications,
} from "../../../applications/_lib/tutor-applications-api";
import { useMyTutorProfiles } from "../../../profiles/_lib/tutor-profiles-api";

interface ApplySectionProps {
  requestId: string;
  hasOpenApplication: boolean;
  onApplied: (message: string) => void;
}

// SCR-TUT-05 [5] — Khối ứng tuyển (FR-09, BR-08, BR-10, D21, D36)
export function ApplySection({
  requestId,
  hasOpenApplication,
  onApplied,
}: ApplySectionProps) {
  const profilesQuery = useMyTutorProfiles();
  const applicationsQuery = useMyApplications({ page: 1, pageSize: 1 });

  // Thứ tự điều kiện thay form theo SCR-TUT-05 Trạng thái:
  // 1) Đã ứng tuyển → 2) Chưa có hồ sơ Approved → 3) Đã đủ 5 phiếu đang chờ → 4) Form
  if (hasOpenApplication) {
    return (
      <section className="rounded-3xl border border-slate-200/90 bg-surface-container-lowest p-4 sm:p-6 shadow-sm space-y-2">
        <h2 className="text-lg font-bold text-on-surface">Ứng tuyển</h2>
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-primary/20 bg-primary-fixed/30 p-4 text-sm">
          <div className="flex items-center gap-2 font-semibold text-on-surface">
            <span className="text-primary" aria-hidden="true">
              <Icons.Check />
            </span>
            <span>Bạn đã ứng tuyển tin này.</span>
          </div>
          <Link
            href="/tutor/applications"
            className="inline-flex min-h-11 sm:min-h-0 items-center font-semibold text-primary hover:underline"
          >
            Xem phiếu ứng tuyển →
          </Link>
        </div>
      </section>
    );
  }

  if (profilesQuery.isPending || applicationsQuery.isPending) {
    return (
      <section className="rounded-3xl border border-slate-200/90 bg-surface-container-lowest p-4 sm:p-6 shadow-sm space-y-3">
        <h2 className="text-lg font-bold text-on-surface">Ứng tuyển</h2>
        <LoadingSpinner label="Đang kiểm tra điều kiện ứng tuyển..." />
      </section>
    );
  }

  if (!profilesQuery.data || !applicationsQuery.data) {
    const failedError = !profilesQuery.data ? profilesQuery.error : applicationsQuery.error;
    return (
      <section className="rounded-3xl border border-slate-200/90 bg-surface-container-lowest p-4 sm:p-6 shadow-sm space-y-3">
        <h2 className="text-lg font-bold text-on-surface">Ứng tuyển</h2>
        <ErrorAlert
          title="Không kiểm tra được điều kiện ứng tuyển"
          message={toApiError(failedError).message}
          onRetry={() => {
            if (!profilesQuery.data) void profilesQuery.refetch();
            if (!applicationsQuery.data) void applicationsQuery.refetch();
          }}
        />
      </section>
    );
  }

  const approvedProfiles = profilesQuery.data.filter((profile) => profile.status === "Approved");
  if (approvedProfiles.length === 0) {
    return (
      <section className="rounded-3xl border border-slate-200/90 bg-surface-container-lowest p-4 sm:p-6 shadow-sm space-y-3">
        <h2 className="text-lg font-bold text-on-surface">Ứng tuyển</h2>
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-surface-container-low p-4 text-sm">
          <p className="text-on-surface">Bạn cần một hồ sơ đã được duyệt để ứng tuyển.</p>
          <Link
            href="/tutor/profiles"
            className="inline-flex min-h-11 sm:min-h-0 items-center rounded-full bg-primary px-4 py-2 text-sm font-semibold text-on-primary hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            Hồ sơ gia sư
          </Link>
        </div>
      </section>
    );
  }

  const openCount = applicationsQuery.data.openCount;
  if (openCount >= MAX_OPEN_APPLICATIONS) {
    return (
      <section className="rounded-3xl border border-slate-200/90 bg-surface-container-lowest p-4 sm:p-6 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-bold text-on-surface">Ứng tuyển</h2>
          <span className="text-sm font-semibold text-amber-800">
            Phiếu đang chờ: {openCount}/{MAX_OPEN_APPLICATIONS}
          </span>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-100/70 p-4 text-sm text-amber-900">
          <p>
            Bạn đã có 5 phiếu đang chờ xử lý. Rút bớt phiếu hoặc chờ phụ huynh phản hồi.
          </p>
          <Link
            href="/tutor/applications"
            className="inline-flex min-h-11 sm:min-h-0 items-center font-semibold text-primary hover:underline shrink-0"
          >
            Xem phiếu ứng tuyển →
          </Link>
        </div>
      </section>
    );
  }

  const defaultApprovedId = approvedProfiles.find((profile) => profile.isDefault)?.id ?? "";

  return (
    <ApplyForm
      key={defaultApprovedId}
      requestId={requestId}
      approvedProfiles={approvedProfiles}
      defaultProfileId={defaultApprovedId}
      openCount={openCount}
      onApplied={onApplied}
    />
  );
}

function ApplyForm({
  requestId,
  approvedProfiles,
  defaultProfileId,
  openCount,
  onApplied,
}: {
  requestId: string;
  approvedProfiles: TutorProfileResponse[];
  defaultProfileId: string;
  openCount: number;
  onApplied: (message: string) => void;
}) {
  const router = useRouter();
  const applyMutation = useApplyToJob();
  const [submitError, setSubmitError] = useState<unknown>(null);
  const [isLockedByBan, setIsLockedByBan] = useState(false);
  const [pendingHref, setPendingHref] = useState<string | null>(null);
  const [isLeaveConfirmOpen, setIsLeaveConfirmOpen] = useState(false);

  const {
    register,
    control,
    handleSubmit,
    reset,
    formState: { errors, dirtyFields },
  } = useForm<ApplyFormValues>({
    defaultValues: {
      profileId: defaultProfileId,
      introduction: "",
    },
    mode: "onTouched",
  });

  const introductionValue = useWatch({ control, name: "introduction" }) ?? "";
  const hasUnsavedIntro = Boolean(dirtyFields.introduction) && introductionValue.trim() !== "";

  // Hỏi trước khi rời trang nếu lời giới thiệu có thay đổi chưa gửi (SCR-TUT-05 hành vi 4)
  useEffect(() => {
    if (!hasUnsavedIntro || isLockedByBan) return;
    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
    };
    const handleClickCapture = (event: MouseEvent) => {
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
      const target = event.target instanceof Element ? event.target : null;
      const anchor = target?.closest("a[href]");
      if (
        !(anchor instanceof HTMLAnchorElement) ||
        (anchor.target && anchor.target !== "_self") ||
        anchor.hasAttribute("download")
      ) {
        return;
      }
      const targetUrl = new URL(anchor.href, window.location.href);
      if (targetUrl.origin !== window.location.origin) return;
      if (targetUrl.pathname + targetUrl.search === window.location.pathname + window.location.search) {
        return;
      }
      event.preventDefault();
      event.stopPropagation();
      setPendingHref(targetUrl.pathname + targetUrl.search + targetUrl.hash);
      setIsLeaveConfirmOpen(true);
    };
    window.addEventListener("beforeunload", handleBeforeUnload);
    window.addEventListener("click", handleClickCapture, true);
    return () => {
      window.removeEventListener("beforeunload", handleBeforeUnload);
      window.removeEventListener("click", handleClickCapture, true);
    };
  }, [hasUnsavedIntro, isLockedByBan]);

  async function onSubmit(values: ApplyFormValues) {
    setSubmitError(null);
    try {
      await applyMutation.mutateAsync({
        requestId,
        profileId: values.profileId,
        introduction: values.introduction.trim(),
      });
      reset({ profileId: values.profileId, introduction: "" });
      onApplied("Đã gửi ứng tuyển. Phụ huynh sẽ xem hồ sơ của bạn.");
    } catch (err) {
      setSubmitError(err);
      // 403 khi đang bị khóa tính năng ứng tuyển (BR-10): khóa form cùng thông báo từ backend
      if (toApiError(err).status === 403) {
        setIsLockedByBan(true);
      }
    }
  }

  const profileOptions = approvedProfiles.map((profile) => ({
    value: profile.id,
    label: `${profile.title} (${AVAILABILITY_LABELS[profile.availability]})`,
  }));

  return (
    <>
      <form
        onSubmit={handleSubmit(onSubmit)}
        noValidate
        className="rounded-3xl border border-slate-200/90 bg-surface-container-lowest p-4 sm:p-6 shadow-sm space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-bold text-on-surface">Ứng tuyển</h2>
          <span className="text-sm font-medium text-on-surface-variant">
            Phiếu đang chờ: {openCount}/{MAX_OPEN_APPLICATIONS}
          </span>
        </div>

        {submitError ? <ApiErrorAlert error={submitError} /> : null}

        <fieldset disabled={isLockedByBan || applyMutation.isPending} className="space-y-4 min-w-0">
          <Select
            label="Hồ sơ dùng để ứng tuyển"
            required
            placeholder={defaultProfileId === "" ? "Chọn hồ sơ đã duyệt" : undefined}
            options={profileOptions}
            error={errors.profileId?.message}
            {...register("profileId", { validate: APPLY_PROFILE_VALIDATE })}
          />

          <Textarea
            label="Lời giới thiệu"
            required
            showCount
            maxLength={MAX_INTRODUCTION_LENGTH}
            currentValue={introductionValue}
            rows={4}
            placeholder="Giới thiệu kinh nghiệm giảng dạy phù hợp và lịch bạn dạy được..."
            helperText="Nêu kinh nghiệm phù hợp với học sinh này và lịch bạn dạy được."
            error={errors.introduction?.message}
            {...register("introduction", { validate: APPLY_INTRODUCTION_VALIDATE })}
          />
        </fieldset>

        <div className="flex justify-end">
          <Button
            type="submit"
            variant="primary"
            isLoading={applyMutation.isPending}
            disabled={isLockedByBan}
            className="w-full sm:w-auto min-h-11 sm:min-h-0"
          >
            Gửi ứng tuyển
          </Button>
        </div>
      </form>

      <ConfirmDialog
        isOpen={isLeaveConfirmOpen}
        onClose={() => setIsLeaveConfirmOpen(false)}
        onConfirm={() => {
          const href = pendingHref;
          setIsLeaveConfirmOpen(false);
          if (href) router.push(href);
        }}
        variant="warning"
        title="Rời trang?"
        confirmText="Rời trang"
        message="Bạn có thay đổi chưa lưu. Rời trang?"
      />
    </>
  );
}
