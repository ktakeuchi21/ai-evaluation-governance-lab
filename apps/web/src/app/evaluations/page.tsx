import { EvaluationWorkbench } from "@/components/evaluation-workbench";
export const metadata = { title: "Evaluations" };
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ run?: string; case?: string }>;
}) {
  const params = await searchParams;
  return (
    <EvaluationWorkbench initialRun={params.run} initialCase={params.case} />
  );
}
