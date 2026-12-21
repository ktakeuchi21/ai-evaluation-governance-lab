export type Tab = "replay" | "compare" | "release" | "value" | "monitor";
export type Suite = {
  id: string;
  name: string;
  total: number;
  passed: number;
  failures: string[];
  version: string;
  critical: number;
  canRemediate?: boolean;
  displayGuard?: boolean;
};
export type WorkbenchProps = {
  onSuite: (result: Suite) => void;
  onNavigate: (tab: Tab) => void;
};
