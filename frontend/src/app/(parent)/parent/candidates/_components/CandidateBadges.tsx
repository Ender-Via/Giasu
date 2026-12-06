import { Badge, Icons } from "@/components";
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

export function CandidateVerification({ verified, verifiedLabel = "Đã xác thực sinh viên" }: { verified: boolean; verifiedLabel?: string }) {
  return (
    <Badge icon={verified ? <Icons.Check /> : undefined} tone={verified ? "positive" : "neutral"}>
      {verified ? verifiedLabel : "Chưa xác thực sinh viên"}
    </Badge>
  );
}
