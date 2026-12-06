import { ParentCandidateList } from "./_components/ParentCandidateList";

export default async function ParentJobCandidatesPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ParentCandidateList key={id} requestId={id} />;
}
