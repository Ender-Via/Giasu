"use client";

import { useState, type FormEvent } from "react";
import { Button, Input, Select } from "@/components";
import { PROVINCES } from "@/lib/provinces";
import { EDUCATION_LEVEL_LABELS, type EducationLevel } from "@/types/catalog";
import { useSubjects } from "../../profiles/_lib/subjects-api";
import {
  countActiveFilters,
  EMPTY_JOB_FILTERS,
  MAX_WARD_LENGTH,
  parseEducationLevel,
  parseSearchTeachingMode,
  SEARCH_TEACHING_MODE_OPTIONS,
  validateJobFilterValues,
  type JobFilterFormValues,
} from "../_lib/tutor-job-rules";

const EDUCATION_LEVEL_OPTIONS = [
  { value: "", label: "Tất cả" },
  ...(Object.entries(EDUCATION_LEVEL_LABELS) as [EducationLevel, string][]).map(
    ([value, label]) => ({ value, label })
  ),
];

const TEACHING_MODE_OPTIONS = [
  { value: "", label: "Tất cả" },
  ...SEARCH_TEACHING_MODE_OPTIONS,
];

const PROVINCE_OPTIONS = [
  { value: "", label: "Tất cả" },
  ...PROVINCES.map((province) => ({ value: province, label: province })),
];

interface JobFiltersProps {
  appliedFilters: JobFilterFormValues;
  onApply: (next: JobFilterFormValues) => void;
  onReset: () => void;
}

// SCR-TUT-04 [2] — Bộ lọc tìm tin tuyển. Chỉ gọi API khi bấm "Áp dụng" (hành vi 1).
export function JobFilters({ appliedFilters, onApply, onReset }: JobFiltersProps) {
  const subjectsQuery = useSubjects();
  const [draft, setDraft] = useState<JobFilterFormValues>(appliedFilters);
  const [clientError, setClientError] = useState<string | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);

  const activeCount = countActiveFilters(appliedFilters);
  const subjectOptions = [
    { value: "", label: subjectsQuery.isPending ? "Đang tải..." : "Tất cả" },
    ...(subjectsQuery.data ?? []).map((subject) => ({
      value: String(subject.id),
      label: subject.name,
    })),
  ];

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const errorMessage = validateJobFilterValues(draft);
    if (errorMessage) {
      setClientError(errorMessage);
      return;
    }
    setClientError(null);
    setMobileOpen(false);
    onApply(draft);
  }

  function handleResetClick() {
    setDraft(EMPTY_JOB_FILTERS);
    setClientError(null);
    setMobileOpen(false);
    onReset();
  }

  function handleProvinceChange(province: string) {
    setDraft((prev) => ({
      ...prev,
      province,
      ward: province === "" ? "" : prev.ward,
    }));
    if (clientError) setClientError(null);
  }

  return (
    <section
      aria-label="Bộ lọc tìm tin"
      className="rounded-3xl border border-slate-200/90 bg-surface-container-lowest p-4 shadow-sm space-y-3"
    >
      <div className="flex items-center justify-between gap-2 lg:hidden">
        <Button
          variant="outline"
          size="sm"
          aria-expanded={mobileOpen}
          onClick={() => setMobileOpen((open) => !open)}
          className="min-h-11"
        >
          {activeCount > 0 ? `Bộ lọc (${activeCount})` : "Bộ lọc"}
        </Button>
        {activeCount > 0 ? (
          <Button variant="ghost" size="sm" onClick={handleResetClick} className="min-h-11">
            Xóa bộ lọc
          </Button>
        ) : null}
      </div>

      <form
        onSubmit={handleSubmit}
        noValidate
        className={`${mobileOpen ? "block" : "hidden"} lg:block space-y-3`}
      >
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Select
            label="Môn"
            value={draft.subjectId}
            options={subjectOptions}
            onChange={(e) => {
              setDraft((prev) => ({ ...prev, subjectId: e.target.value }));
              if (clientError) setClientError(null);
            }}
          />

          <Select
            label="Cấp học"
            value={draft.educationLevel}
            options={EDUCATION_LEVEL_OPTIONS}
            onChange={(e) => {
              setDraft((prev) => ({
                ...prev,
                educationLevel: parseEducationLevel(e.target.value),
              }));
              if (clientError) setClientError(null);
            }}
          />

          <Select
            label="Hình thức"
            value={draft.teachingMode}
            options={TEACHING_MODE_OPTIONS}
            onChange={(e) => {
              setDraft((prev) => ({
                ...prev,
                teachingMode: parseSearchTeachingMode(e.target.value),
              }));
              if (clientError) setClientError(null);
            }}
          />

          <Select
            label="Tỉnh/thành"
            value={draft.province}
            options={PROVINCE_OPTIONS}
            onChange={(e) => handleProvinceChange(e.target.value)}
          />

          <Input
            label="Phường/xã"
            value={draft.ward}
            maxLength={MAX_WARD_LENGTH}
            disabled={draft.province === ""}
            placeholder={
              draft.province === "" ? "Chọn tỉnh/thành trước" : "Ví dụ: Phường Bến Thành"
            }
            onChange={(e) => {
              setDraft((prev) => ({ ...prev, ward: e.target.value }));
              if (clientError) setClientError(null);
            }}
          />

          <Input
            label="Học phí từ (₫)"
            inputMode="numeric"
            placeholder="Ví dụ: 150000"
            value={draft.feeFrom}
            onChange={(e) => {
              setDraft((prev) => ({ ...prev, feeFrom: e.target.value }));
              if (clientError) setClientError(null);
            }}
          />

          <Input
            label="Học phí đến (₫)"
            inputMode="numeric"
            placeholder="Ví dụ: 300000"
            value={draft.feeTo}
            onChange={(e) => {
              setDraft((prev) => ({ ...prev, feeTo: e.target.value }));
              if (clientError) setClientError(null);
            }}
          />
        </div>

        {clientError ? (
          <p role="alert" className="text-xs font-medium text-error">
            {clientError}
          </p>
        ) : null}

        <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
          <Button
            variant="ghost"
            onClick={handleResetClick}
            className="min-h-11 sm:min-h-0"
          >
            Xóa bộ lọc
          </Button>
          <Button
            type="submit"
            variant="primary"
            className="min-h-11 sm:min-h-0"
          >
            Áp dụng
          </Button>
        </div>
      </form>
    </section>
  );
}
