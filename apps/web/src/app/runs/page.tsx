import { Placeholder } from "@/components/placeholder";
export const metadata = { title: "Agent runs" };
export default function Page() {
  return (
    <Placeholder
      title="Agent runs"
      description="Execution records will show what an agent did and which tools it called."
      next="Versioned runs, tool activity, timing, and usage will be introduced with the execution layer."
    />
  );
}
