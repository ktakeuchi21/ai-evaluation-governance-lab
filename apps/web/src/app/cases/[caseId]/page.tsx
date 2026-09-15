import { CaseWorkspace } from "@/components/case-detail";
export const metadata = { title: "Synthetic case" };
export default async function Page({
  params,
}: {
  params: Promise<{ caseId: string }>;
}) {
  const { caseId } = await params;
  return <CaseWorkspace key={caseId} caseId={caseId} />;
}
