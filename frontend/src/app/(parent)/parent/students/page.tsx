"use client";

import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";

import {
  ApiErrorAlert, Button, EmptyState, ErrorAlert, Input,
  LoadingSpinner, Modal, NoticeBanner, Select,
} from "@/components";
import { useNotice } from "@/lib/use-notice";
import { toApiError } from "@/lib/axios";

import { ACTION_LINK } from "../_lib/parent-request-display";
import { type Student, useParentStudents, useSaveParentStudent } from "../_lib/parent-requests-api";

const GRADES = Array.from({ length: 12 }, (_, index) => ({
  value: String(index + 1),
  label: "Lớp " + (index + 1),
}));

function StudentDialog({
  student, onClose, onSaved, onMissing,
}: {
  student: Student | null;
  onClose: () => void;
  onSaved: (message: string) => void;
  onMissing: (message: string) => void;
}) {
  const mutation = useSaveParentStudent();
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm({
    defaultValues: {
      fullName: student?.fullName ?? "",
      gradeLevel: student ? String(student.gradeLevel) : "",
    },
  });

  const submit = handleSubmit(async ({ fullName, gradeLevel }) => {
    try {
      await mutation.mutateAsync({
        id: student?.id,
        input: { fullName: fullName.trim(), gradeLevel: Number(gradeLevel) },
      });
      onSaved(student ? "Đã cập nhật học sinh." : "Đã thêm học sinh.");
    } catch (error) {
      const apiError = toApiError(error);
      if (student && apiError.status === 404) onMissing(apiError.message);
    }
  });

  return (
    <Modal
      isOpen
      title={student ? "Sửa học sinh" : "Thêm học sinh"}
      onClose={onClose}
      closeOnEscape={!isSubmitting}
      closeOnBackdropClick={!isSubmitting}
      showCloseButton={!isSubmitting}
    >
      <form noValidate onSubmit={submit} className="space-y-4">
        <ApiErrorAlert error={mutation.error} />
        <fieldset disabled={isSubmitting} className="space-y-4">
          <Input
            label="Tên gọi / Nhãn gợi nhớ"
            helperText="Chỉ dùng để bạn phân biệt học sinh. Tên này không công khai trên tin tuyển."
            required
            autoFocus
            error={errors.fullName?.message}
            {...register("fullName", {
              validate: (value) => {
                const length = value.trim().length;
                return (length >= 2 && length <= 100) || "Tên gọi từ 2 đến 100 ký tự";
              },
            })}
          />
          <Select
            label="Lớp"
            required
            placeholder="Chọn lớp"
            options={GRADES}
            error={errors.gradeLevel?.message}
            {...register("gradeLevel", { required: "Vui lòng chọn lớp" })}
          />
        </fieldset>
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" className="min-h-11" onClick={onClose} disabled={isSubmitting}>Hủy</Button>
          <Button type="submit" className="min-h-11" isLoading={isSubmitting}>Lưu</Button>
        </div>
      </form>
    </Modal>
  );
}

export default function ParentStudentsPage() {
  const query = useParentStudents();
  const [dialog, setDialog] = useState<{ student: Student | null } | null>(null);
  const { notice, setNotice } = useNotice(null);

  const addStudent = () => setDialog({ student: null });
  const close = () => setDialog(null);

  return (
    <div className="space-y-6 py-8">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-on-surface">Học sinh của tôi</h1>
          <p className="mt-1 text-sm text-on-surface-variant">
            Thêm học sinh trước khi đăng tin tìm gia sư cho học sinh đó.
          </p>
        </div>
        <Button className="min-h-11" onClick={addStudent}>+ Thêm học sinh</Button>
      </header>

      {notice && <NoticeBanner {...notice} onClose={() => setNotice(null)} />}
      {query.isError && query.data && (
        <ErrorAlert title="Không thể làm mới" message="Đang hiển thị danh sách học sinh từ lần tải trước." onRetry={() => void query.refetch()} />
      )}

      {query.data === undefined ? (
        query.isError ? (
          <ErrorAlert message={toApiError(query.error).message} onRetry={() => void query.refetch()} />
        ) : <LoadingSpinner label="Đang tải danh sách học sinh..." />
      ) : query.data.length === 0 ? (
        <EmptyState
          title="Bạn chưa thêm học sinh nào."
          message="Thêm học sinh để đăng tin tìm gia sư."
          actionText="Thêm học sinh"
          onAction={addStudent}
        />
      ) : (
        <ul className="space-y-3">
          {query.data.map((student) => (
            <li key={student.id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-surface-container-lowest p-4 shadow-sm">
              <div className="min-w-0">
                <h2 className="break-words font-semibold text-on-surface">{student.fullName}</h2>
                <p className="text-sm text-on-surface-variant">Lớp {student.gradeLevel}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" className="min-h-11" onClick={() => setDialog({ student })}>Sửa</Button>
                <Link className={ACTION_LINK} href={"/parent/jobs/new?studentId=" + encodeURIComponent(student.id)}>
                  Đăng tin cho học sinh này
                </Link>
              </div>
            </li>
          ))}
        </ul>
      )}

      {dialog && (
        <StudentDialog
          student={dialog.student}
          onClose={close}
          onSaved={(message) => { close(); setNotice({ message, role: "status" }); }}
          onMissing={(message) => {
            close();
            setNotice({ message, role: "alert" });
            void query.refetch();
          }}
        />
      )}
    </div>
  );
}
