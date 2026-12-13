import { Suspense } from "react";
import { LoadingSpinner } from "@/components";
import { TutorTuitionScreen } from "./_components/TutorTuitionScreen";

// SCR-TUT-09 — Học phí (UC-16). useSearchParams cần Suspense để dựng tĩnh.
export default function TuitionPage() {
  return (
    <Suspense fallback={<LoadingSpinner label="Đang tải học phí…" />}>
      <TutorTuitionScreen />
    </Suspense>
  );
}
