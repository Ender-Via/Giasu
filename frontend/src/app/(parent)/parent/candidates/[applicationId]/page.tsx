import { ParentCandidateScreen } from "../_components/ParentCandidateScreen";

export default async function ParentCandidatePage({ params }: { params: Promise<{ applicationId: string }> }) {
  const { applicationId } = await params;
  return <ParentCandidateScreen key={applicationId} applicationId={applicationId} />;
}
