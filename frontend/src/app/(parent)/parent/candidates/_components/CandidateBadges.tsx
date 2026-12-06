import { Badge } from "@/components";
import {
  TUTOR_APPLICATION_STATUS_LABELS,
  TUTOR_APPLICATION_STATUS_TONES,
  type TutorApplicationStatus,
} from "@/types/tutor-application";

export function CandidateStatus({ status }: { status: TutorApplicationStatus }) {
  return (
    <Badge tone={TUTOR_APPLICATION_STATUS_TONES[status]}>
      {TUTOR_APPLICATION_STATUS_LABELS[status]}
    </Badge>
  );
}

export function CandidateVerification({ verified }: { verified: boolean }) {
  return (
    <Badge tone={verified ? "positive" : "neutral"}>
      {verified ? "Đã xác thực sinh viên" : "Chưa xác thực sinh viên"}
    </Badge>
  );
}
