import { ParentRequestEditor } from "../../_components/ParentRequestEditor";

export default async function EditParentRequestPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ParentRequestEditor key={id} requestId={id} />;
}
