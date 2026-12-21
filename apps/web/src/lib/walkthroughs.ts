import type { WalkthroughTour } from "@/components/walkthrough";

export const walkthroughs = {
  overview: {
    title: "System overview",
    steps: [
      {
        target: "overview-evaluations",
        title: "Start with an evaluation",
        description:
          "Open the workbench to inspect a scenario, compare prompt outputs, and save your assessment against the source evidence.",
      },
      {
        target: "overview-connections",
        title: "Check the connected systems",
        description:
          "These cards show the database, case AI provider, and analysis tools. Check their status when a workflow is unavailable.",
      },
      {
        target: "overview-services",
        title: "Find a service issue",
        description:
          "Each row tracks a case service. If documents or eligibility fail to load, check the matching row, then use Refresh to check again.",
      },
    ],
  },
  cases: {
    title: "Cases",
    steps: [
      {
        target: "cases-list",
        title: "Open a case",
        description:
          "Select a patient name to open their case. You can review the patient record and documents, check eligibility, and record a message there.",
      },
      {
        target: "cases-status",
        title: "Check its current state",
        description:
          "The status shows where a case stands. The patient ID and timestamps help you identify the right record before opening it.",
      },
      {
        target: "cases-pagination",
        title: "Move through the case list",
        description:
          "Use Previous and Next to browse the list. The count shows which cases are on the current page and how many are available.",
      },
    ],
  },
  case: {
    title: "Case workspace",
    steps: [
      {
        target: "case-patient",
        title: "Confirm the case",
        description:
          "Check the patient ID, date of birth, and case status before taking an action. Created and updated dates show when the case record changed.",
      },
      {
        target: "case-documents",
        title: "Read the supporting documents",
        description:
          "Review the available documents for the information needed to prepare this case. Missing records or service issues appear here.",
      },
      {
        target: "case-eligibility",
        title: "Check eligibility",
        description:
          "Select Check eligibility to retrieve a result for this patient. Open Result details to see the explanation behind it.",
      },
      {
        target: "case-message",
        title: "Record a message",
        description:
          "Choose the recipient ID, write your message, and select Record message. A receipt and saved time confirm that the message was recorded.",
      },
    ],
  },
  evaluations: {
    title: "Evaluation workbench",
    steps: [
      {
        target: "evaluation-run",
        title: "Choose a run",
        description:
          "Select the run you want to review. The summary above shows its automatic check results, saved assessments, request latency, and estimated model cost.",
      },
      {
        target: "evaluation-scenarios",
        title: "Find a scenario to inspect",
        description:
          "Select a scenario to load its sources and output. Search by name or filter for exceptions, prompt injection, or cases still awaiting an assessment.",
      },
      {
        target: "evaluation-evidence",
        title: "Compare the output with its sources",
        description:
          "Read the source snapshot alongside the model’s summary and suggested next step. Expand source records, automatic checks, and cited evidence to investigate a claim.",
      },
      {
        target: "evaluation-comparison",
        title: "Compare prompt approaches",
        description:
          "Compare prompts opens the matching baseline and grounded outputs side by side. Look for differences in missing information, flags, and support for claims.",
      },
      {
        target: "evaluation-assessment",
        title: "Save your judgment",
        description:
          "Assess usefulness, source support, and conciseness, then add a note explaining your decision. The optional timer records review time. Saved assessments appear in Governance & review.",
      },
    ],
  },
  runs: {
    title: "Evaluation runs",
    steps: [
      {
        target: "runs-history",
        title: "Inspect a saved run",
        description:
          "Compare run status, automatic checks, assessment counts, and estimated cost. Select Inspect to open a run’s scenarios and outputs in the workbench.",
      },
      {
        target: "runs-provider",
        title: "Check run availability",
        description:
          "This status shows whether the model connection is ready. If live runs are disabled, open Setup details to see what needs attention.",
      },
      {
        target: "runs-configuration",
        title: "Choose what to evaluate",
        description:
          "Select a dataset, a prompt variant, and the number of requests. The run uses that many cases from the start of the dataset, so a small run is useful for an initial check.",
      },
      {
        target: "runs-cost",
        title: "Review the cost before starting",
        description:
          "Check the planning estimate and confirm the usage charges before starting. Output limit and pricing lets you adjust the maximum response length and inspect the rates.",
      },
      {
        target: "runs-progress",
        title: "Follow the run",
        description:
          "Track completed requests here. You can cancel the remaining requests while the current one finishes, then inspect the available results.",
      },
    ],
  },
  governance: {
    title: "Governance & review",
    steps: [
      {
        target: "governance-start",
        title: "Review an output",
        description:
          "Open the workbench to compare an output with its sources and save your assessment. Return here to see those judgments together.",
      },
      {
        target: "governance-summary",
        title: "Check review coverage",
        description:
          "The counts show how many assessments have been saved and how many runs are available. Refresh to pick up the latest saved changes.",
      },
      {
        target: "governance-assessments",
        title: "Find a judgment to revisit",
        description:
          "Scan usefulness, claim support, conciseness, and notes to spot outputs that need attention. Select a case ID to reopen its output and update the assessment.",
      },
    ],
  },
} satisfies Record<string, WalkthroughTour>;
