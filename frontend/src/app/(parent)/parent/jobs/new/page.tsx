import { ParentRequestEditor } from "../_components/ParentRequestEditor";

export default async function NewParentRequestPage({
  searchParams,
}: {
  searchParams: Promise<{ studentId?: string | string[] }>;
}) {
  const { studentId } = await searchParams;
  return <ParentRequestEditor preferredStudentId={typeof studentId === "string" ? studentId : undefined} />;
}
