"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useForm, useWatch } from "react-hook-form";

import {
  ApiErrorAlert, Badge, Button, ConfirmDialog, EmptyState, ErrorAlert,
  Input, LoadingSpinner, Select, Textarea,
} from "@/components";
import { useSubjects } from "@/lib/subjects-api";
import { toApiError } from "@/lib/axios";
import { formatMoney } from "@/lib/format";
import { PROVINCES } from "@/lib/provinces";
import {
  EDUCATION_LEVEL_LABELS, TEACHING_MODE_LABELS,
  type EducationLevel, type SubjectResponse, type TeachingMode,
} from "@/types/catalog";

import { ACTION_LINK, REQUEST_STATUS } from "../../_lib/parent-request-display";
import {
  type ParentRequest, type RequestInput, type Student,
  useParentRequest, useParentStudents, useSaveParentRequest,
} from "../../_lib/parent-requests-api";

import { UUID_PATTERN } from "../../_lib/parent-request-rules";
import { useParentHistoryGuard } from "../../_lib/parent-history-guard";

const JOBS_PATH = "/parent/jobs";
const STUDENTS_PATH = "/parent/students";
const BACK_LINK = "inline-flex min-h-11 items-center text-sm font-semibold text-primary hover:underline";
const PROVINCE_OPTIONS = PROVINCES.map((province) => ({ value: province, label: province }));
const SESSION_OPTIONS = Array.from({ length: 7 }, (_, index) => ({
  value: String(index + 1), label: String(index + 1) + " buổi",
}));
const EDUCATION_OPTIONS = Object.entries(EDUCATION_LEVEL_LABELS).map(([value, label]) => ({ value, label }));
const TEACHING_OPTIONS = Object.entries(TEACHING_MODE_LABELS).map(([value, label]) => ({ value, label }));

interface RequestFields {
  studentId: string;
  subjectId: string;
  educationLevel: EducationLevel | "";
  teachingMode: TeachingMode | "";
  province: string;
  ward: string;
  address: string;
  sessionsPerWeek: string;
  minFee: string;
  maxFee: string;
  requirements: string;
}

function initialValues(request: ParentRequest | undefined, preferredStudentId?: string): RequestFields {
  return {
    studentId: request?.studentId ?? preferredStudentId ?? "",
    subjectId: request ? String(request.subjectId) : "",
    educationLevel: request?.educationLevel ?? "",
    teachingMode: request?.teachingMode ?? "",
    province: request?.province ?? "",
    ward: request?.ward ?? "",
    address: request?.address ?? "",
    sessionsPerWeek: request ? String(request.sessionsPerWeek) : "",
    minFee: request ? String(request.minFee) : "",
    maxFee: request ? String(request.maxFee) : "",
    requirements: request?.requirements ?? "",
  };
}

function validateFee(value: string) {
  const fee = Number(value);
  return (Number.isInteger(fee) && fee >= 50_000 && fee <= 2_000_000)
    || "Học phí từ 50.000 đến 2.000.000 đồng, nhập số nguyên";
}

function feePreview(value: string) {
  const amount = Number(value);
  return value.trim() && Number.isFinite(amount) ? formatMoney(amount) + "/buổi" : undefined;
}

function RequestForm({
  request, preferredStudentId, students, subjects, onConflict,
}: {
  request?: ParentRequest;
  preferredStudentId?: string;
  students: Student[];
  subjects: SubjectResponse[];
  onConflict: (status: number | null) => void;
}) {
  const router = useRouter();
  const mutation = useSaveParentRequest();
  const [pendingSave, setPendingSave] = useState<RequestInput | null>(null);
  const [leaveHref, setLeaveHref] = useState<string | null>(null);
  const { control, register, handleSubmit, reset, getValues, formState: { errors, isDirty, isSubmitting } } = useForm<RequestFields>({
    defaultValues: initialValues(request, preferredStudentId),
  });
  const teachingMode = useWatch({ control, name: "teachingMode" });
  const requirements = useWatch({ control, name: "requirements" });
  const minFee = useWatch({ control, name: "minFee" });
  const maxFee = useWatch({ control, name: "maxFee" });
  const needsLocation = teachingMode === "Offline" || teachingMode === "Both";
  const readOnly = request?.status === "Hired" || request?.status === "Closed";
  const saving = isSubmitting || mutation.isPending;

  useParentHistoryGuard(() => {
    if (!isDirty || readOnly) return true;
    if (saving) return false;
    return window.confirm("Các thay đổi chưa lưu sẽ mất nếu bạn rời trang. Bạn có muốn rời trang?");
  });

  useEffect(() => {
    if (!isDirty || readOnly) return;

    function beforeUnload(event: BeforeUnloadEvent) {
      event.preventDefault();
    }

    function handleLink(event: MouseEvent) {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const anchor = event.target instanceof Element ? event.target.closest("a[href]") : null;
      if (!(anchor instanceof HTMLAnchorElement) || anchor.hasAttribute("download") || (anchor.target && anchor.target !== "_self")) return;
      const url = new URL(anchor.href);
      if (url.origin !== window.location.origin || url.pathname + url.search === window.location.pathname + window.location.search) return;
      event.preventDefault();
      event.stopPropagation();
      if (!saving) setLeaveHref(url.pathname + url.search + url.hash);
    }

    window.addEventListener("beforeunload", beforeUnload);
    window.addEventListener("click", handleLink, true);
    return () => {
      window.removeEventListener("beforeunload", beforeUnload);
      window.removeEventListener("click", handleLink, true);
    };
  }, [isDirty, readOnly, saving]);

  async function save(input: RequestInput) {
    try {
      await mutation.mutateAsync({ id: request?.id, input });
      reset(getValues());
      router.replace(JOBS_PATH + "?result=" + (request ? "updated" : "created"));
    } catch (error) {
      onConflict(toApiError(error).status);
    } finally {
      setPendingSave(null);
    }
  }

  const submit = handleSubmit(async (fields) => {
    if (readOnly || !fields.educationLevel || !fields.teachingMode) return;

    const input: RequestInput = {
      studentId: fields.studentId,
      subjectId: Number(fields.subjectId),
      educationLevel: fields.educationLevel,
      teachingMode: fields.teachingMode,
      sessionsPerWeek: Number(fields.sessionsPerWeek),
      minFee: Number(fields.minFee),
      maxFee: Number(fields.maxFee),
      requirements: fields.requirements.trim(),
    };
    if (request?.title) input.title = request.title;
    if (fields.teachingMode !== "Online") {
      input.province = fields.province;
      input.ward = fields.ward.trim();
      if (fields.address.trim()) input.address = fields.address.trim();
    }
    if (request?.status === "Recruiting") {
      setPendingSave(input);
    } else {
      await save(input);
    }
  });

  function leave() {
    if (isDirty && !readOnly) setLeaveHref(JOBS_PATH);
    else router.push(JOBS_PATH);
  }

  return (
    <>
      <button type="button" className={BACK_LINK} onClick={leave} disabled={saving}>← Tin tìm gia sư</button>
      <form noValidate onSubmit={submit} className="space-y-5 rounded-3xl border border-slate-200 bg-surface-container-lowest p-4 shadow-sm sm:p-6">
        {request && (
          <div className="space-y-2">
            <Badge tone={REQUEST_STATUS[request.status].tone}>{REQUEST_STATUS[request.status].label}</Badge>
            {request.status === "Rejected" && request.rejectReason && (
              <p className="whitespace-pre-wrap break-words rounded-2xl bg-error-container/40 p-3 text-sm text-on-error-container">
                Lý do từ chối: {request.rejectReason}
              </p>
            )}
          </div>
        )}
        {readOnly && (
          <p className="rounded-2xl bg-surface-container-low p-3 text-sm text-on-surface-variant">
            Tin đã tuyển hoặc đã đóng, không sửa được.
          </p>
        )}
        <ApiErrorAlert error={mutation.error} />
        <fieldset disabled={readOnly || saving} className="grid min-w-0 gap-4 sm:grid-cols-2">
          <div>
            <Select label="Học sinh" placeholder="Chọn học sinh" required
              options={students.map((student) => ({ value: student.id, label: student.fullName + " (Lớp " + student.gradeLevel + ")" }))}
              error={errors.studentId?.message}
              {...register("studentId", {
                validate: (value) => students.some((student) => student.id === value) || "Vui lòng chọn học sinh",
              })}
            />
            {!readOnly && <Link href={STUDENTS_PATH} className={BACK_LINK}>Thêm học sinh</Link>}
          </div>
          <Select label="Môn học" placeholder="Chọn môn học" required
            options={subjects.map((subject) => ({ value: subject.id, label: subject.name }))}
            error={errors.subjectId?.message}
            {...register("subjectId", {
              validate: (value) => subjects.some((subject) => String(subject.id) === value) || "Vui lòng chọn môn học",
            })}
          />
          <Select label="Cấp học" placeholder="Chọn cấp học" required options={EDUCATION_OPTIONS}
            error={errors.educationLevel?.message}
            {...register("educationLevel", { required: "Vui lòng chọn cấp học" })}
          />
          <Select label="Hình thức dạy" placeholder="Chọn hình thức dạy" required options={TEACHING_OPTIONS}
            error={errors.teachingMode?.message}
            {...register("teachingMode", { required: "Vui lòng chọn hình thức dạy" })}
          />
          {needsLocation && (
            <>
              <Select label="Tỉnh/thành" placeholder="Chọn tỉnh/thành" required options={PROVINCE_OPTIONS}
                error={errors.province?.message}
                {...register("province", {
                  validate: (value, fields) => fields.teachingMode === "Online"
                    || PROVINCES.some((province) => province === value) || "Vui lòng chọn tỉnh/thành",
                })}
              />
              <Input label="Phường/xã" required maxLength={100} error={errors.ward?.message}
                {...register("ward", {
                  validate: (value, fields) => {
                    const length = value.trim().length;
                    return fields.teachingMode === "Online" || (length >= 1 && length <= 100) || "Phường/xã từ 1 đến 100 ký tự";
                  },
                })}
              />
              <div className="sm:col-span-2">
                <Input label="Địa chỉ cụ thể" maxLength={200} error={errors.address?.message}
                  {...register("address", {
                    validate: (value, fields) => fields.teachingMode === "Online"
                      || value.trim().length <= 200 || "Địa chỉ không quá 200 ký tự",
                  })}
                />
              </div>
            </>
          )}
          <div className="sm:col-span-2 sm:max-w-sm">
            <Select label="Số buổi mỗi tuần" placeholder="Chọn số buổi" required options={SESSION_OPTIONS}
              error={errors.sessionsPerWeek?.message}
              {...register("sessionsPerWeek", { required: "Vui lòng chọn số buổi mỗi tuần" })}
            />
          </div>
          <Input label="Học phí tối thiểu/buổi" type="number" inputMode="numeric" min={50000} max={2000000} step={1} required
            helperText={feePreview(minFee)} error={errors.minFee?.message}
            {...register("minFee", { validate: validateFee })}
          />
          <Input label="Học phí tối đa/buổi" type="number" inputMode="numeric" min={50000} max={2000000} step={1} required
            helperText={feePreview(maxFee)} error={errors.maxFee?.message}
            {...register("maxFee", { validate: {
              fee: validateFee,
              range: (value, fields) => validateFee(fields.minFee) !== true
                || Number(value) >= Number(fields.minFee) || "Học phí tối thiểu không được lớn hơn tối đa",
            } })}
          />
          <div className="sm:col-span-2">
            <Textarea label="Yêu cầu với gia sư" required rows={4} maxLength={2000} showCount currentValue={requirements}
              error={errors.requirements?.message}
              {...register("requirements", {
                validate: {
                  required: (value) => Boolean(value.trim()) || "Vui lòng nhập yêu cầu với gia sư",
                  length: (value) => value.trim().length <= 2000 || "Yêu cầu không quá 2000 ký tự",
                },
              })}
            />
          </div>
        </fieldset>
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" className="min-h-11" onClick={leave} disabled={saving}>
            {readOnly ? "Về danh sách" : "Hủy"}
          </Button>
          {!readOnly && (
            <Button type="submit" className="min-h-11" isLoading={saving}>
              {saving ? "Đang gửi..." : request ? "Lưu và gửi duyệt" : "Gửi duyệt"}
            </Button>
          )}
        </div>
      </form>

      {pendingSave && (
        <ConfirmDialog
          isOpen
          title="Gửi duyệt lại tin?"
          message="Tin sẽ chuyển sang Chờ duyệt và tạm ẩn với gia sư cho tới khi được duyệt lại. Ứng viên đã ứng tuyển vẫn giữ nguyên."
          confirmText="Gửi duyệt"
          isLoading={mutation.isPending}
          onClose={() => setPendingSave(null)}
          onConfirm={() => save(pendingSave)}
        />
      )}
      {leaveHref && (
        <ConfirmDialog
          isOpen
          title="Rời trang khi chưa lưu?"
          message="Các thay đổi chưa lưu sẽ mất nếu bạn rời trang."
          confirmText="Rời trang"
          cancelText="Ở lại"
          onClose={() => setLeaveHref(null)}
          onConfirm={() => { reset(); router.push(leaveHref); }}
        />
      )}
    </>
  );
}

export function ParentRequestEditor({
  requestId, preferredStudentId,
}: {
  requestId?: string;
  preferredStudentId?: string;
}) {
  const validId = !requestId || UUID_PATTERN.test(requestId);
  const detail = useParentRequest(validId ? requestId : undefined);
  const students = useParentStudents();
  const subjects = useSubjects();
  const request = detail.data;
  const isMissing = !validId || (detail.isError && toApiError(detail.error).status === 404);

  function refreshAfterConflict(status: number | null) {
    if (status === 404) void students.refetch();
    if (requestId && (status === 404 || status === 409)) void detail.refetch();
  }

  return (
    <div className="space-y-4 py-8">
      <h1 className="text-2xl font-bold text-on-surface">{requestId ? "Sửa tin tìm gia sư" : "Đăng tin tìm gia sư"}</h1>
      {isMissing ? (
        <div className="space-y-3 text-center">
          <EmptyState title="Không tìm thấy tin." message="Tin không còn tồn tại hoặc không thuộc tài khoản của bạn." />
          <Link className={ACTION_LINK} href={JOBS_PATH}>Về danh sách tin</Link>
        </div>
      ) : requestId && request === undefined ? (
        detail.isError ? <ErrorAlert message={toApiError(detail.error).message} onRetry={() => void detail.refetch()} />
          : <LoadingSpinner label="Đang tải tin..." />
      ) : students.data === undefined ? (
        students.isError ? <ErrorAlert message={toApiError(students.error).message} onRetry={() => void students.refetch()} />
          : <LoadingSpinner label="Đang tải học sinh..." />
      ) : !students.data.length && !request ? (
        <div className="space-y-3 text-center">
          <EmptyState title="Bạn cần thêm học sinh trước khi đăng tin." message="Thêm học sinh để tiếp tục đăng tin tìm gia sư." />
          <Link className={ACTION_LINK} href={STUDENTS_PATH}>Thêm học sinh</Link>
        </div>
      ) : subjects.data === undefined ? (
        subjects.isError ? <ErrorAlert message={toApiError(subjects.error).message} onRetry={() => void subjects.refetch()} />
          : <LoadingSpinner label="Đang tải môn học..." />
      ) : (
        <>
          {detail.isError && request && (
            <ErrorAlert message={toApiError(detail.error).message} onRetry={() => void detail.refetch()} />
          )}
          {students.isError && (
            <ErrorAlert message={toApiError(students.error).message} onRetry={() => void students.refetch()} />
          )}
          {subjects.isError && (
            <ErrorAlert message={toApiError(subjects.error).message} onRetry={() => void subjects.refetch()} />
          )}
          <RequestForm
            request={request}
            preferredStudentId={students.data.some((student) => student.id === preferredStudentId) ? preferredStudentId : undefined}
            students={students.data}
            subjects={subjects.data}
            onConflict={refreshAfterConflict}
          />
        </>
      )}
    </div>
  );
}
