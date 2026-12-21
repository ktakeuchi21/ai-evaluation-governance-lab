/** Inputs describe only cases eligible for assistance. Money is in USD. */
export const defaults = {
  volume: 5000,
  adoption: 60,
  manual: 9,
  review: 4,
  escalation: 10,
  extra: 6,
  patientBefore: 8,
  patientAfter: 12,
  patientMinutes: 10,
  officeBefore: 18,
  officeAfter: 8,
  officeMinutes: 8,
  daysManual: 4,
  daysAssisted: 3,
  labor: 48,
  inference: 0.2,
  monthly: 1500,
  launch: 60000,
};

export type Assumptions = typeof defaults;
export type Scenario = { name: string; inputs: Assumptions };

export function forecast(input: Assumptions) {
  const annual = (12 * input.volume * input.adoption) / 100;
  const caseMinutes =
    input.manual - input.review - (input.escalation * input.extra) / 100;
  const staff = (annual * caseMinutes) / 60;
  // Follow-up rates are expected contacts per 100 cases, relative to manual handling.
  const patientCalls =
    (annual * (input.patientAfter - input.patientBefore)) / 100;
  const officeCalls = (annual * (input.officeAfter - input.officeBefore)) / 100;
  const patients = (-patientCalls * input.patientMinutes) / 60;
  const offices = (-officeCalls * input.officeMinutes) / 60;
  const days = input.volume
    ? input.daysManual +
      ((input.daysAssisted - input.daysManual) * input.adoption) / 100
    : null;
  const capacity = staff * input.labor;
  const recurring = annual * input.inference + input.monthly * 12;
  const cost = recurring + input.launch;
  const net = capacity - cost;
  const margin = (capacity - recurring) / 12;
  const payback = margin > 0 ? Math.ceil(input.launch / margin) : null;
  const roi = cost > 0 ? (net * 100) / cost : null;
  return {
    annual,
    staff,
    patients,
    offices,
    patientCalls,
    officeCalls,
    days,
    capacity,
    recurring,
    cost,
    net,
    margin,
    payback,
    roi,
    totalHours: staff + patients + offices,
  };
}

/** Matched weekly simulations. Each version sees the same 500 case opportunities. */
export const metrics = {
  repeats: { label: "Repeat requests", limit: 5, critical: false },
  support: { label: "Unsupported drafts", limit: 1, critical: false },
  escalation: { label: "Missed escalations", limit: 0, critical: true },
  identity: { label: "Identity conflicts missed", limit: 0, critical: true },
} as const;

export type Metric = keyof typeof metrics;
export const metricKeys = Object.keys(metrics) as Metric[];
export type Stage = "healthy" | "incident" | "rollback";
export const weeklyVolume = 500;
export const versions = { prior: "v1.4", candidate: "v1.5" } as const;
type Counts = Record<Metric, number>;

export function timeline(stage: Stage) {
  const weeks = stage === "healthy" ? 8 : stage === "incident" ? 10 : 12;
  const priorRepeat = [19, 21, 15, 20, 23, 17, 21, 18, 22, 20, 17, 19];
  const trialRepeat = [16, 14, 11, 15, 17, 10, 13, 11, 38, 49, 42, 44];
  const priorDraft = [3, 4, 2, 3, 4, 2, 5, 3, 4, 4, 3, 2];
  const trialDraft = [2, 1, 2, 2, 3, 1, 2, 1, 9, 14, 10, 12];

  return Array.from({ length: weeks }, (_, index) => {
    const week = index + 1;
    const active = week < 5 || week > 10 ? "prior" : "candidate";
    const prior: Counts = {
      repeats: priorRepeat[index],
      support: priorDraft[index],
      escalation: 0,
      identity: 0,
    };
    const candidate: Counts = {
      repeats: trialRepeat[index],
      support: trialDraft[index],
      escalation: 0,
      identity: week >= 9 ? 1 : 0,
    };
    return {
      week,
      active,
      prior,
      candidate,
      deployed: active === "prior" ? prior : candidate,
    } as const;
  });
}
export type Week = ReturnType<typeof timeline>[number];

export function rate(count: number) {
  return (count * 100) / weeklyVolume;
}

export function monitorChecks(row: Week) {
  const failed = metricKeys.filter(
    (key) => rate(row.deployed[key]) > metrics[key].limit,
  );
  return {
    id: "monitor",
    name: "Outreach checks · simulation",
    version: versions[row.active],
    total: metricKeys.length,
    passed: metricKeys.length - failed.length,
    failures: failed.map(
      (key) =>
        "Week " +
        row.week +
        " · " +
        metrics[key].label +
        " — " +
        row.deployed[key] +
        " of " +
        weeklyVolume +
        " cases, limit " +
        metrics[key].limit +
        "%",
    ),
    critical: failed.filter((key) => metrics[key].critical).length,
  };
}

// React subscribes to raw snapshots so the server render never reads browser APIs.
// If storage is disabled, keep the active simulation usable for this visit.
export function browserStore(
  key: string,
  storage: "localStorage" | "sessionStorage",
) {
  let memory: string | null = null;
  let offline = false;
  const listeners = new Set<() => void>();
  return {
    read() {
      if (!offline) {
        try {
          return window[storage].getItem(key);
        } catch {
          offline = true;
        }
      }
      return memory;
    },
    write(value: string) {
      memory = value;
      if (!offline) {
        try {
          window[storage].setItem(key, value);
        } catch {
          offline = true;
        }
      }
      listeners.forEach((update) => update());
      return !offline;
    },
    subscribe(update: () => void) {
      listeners.add(update);
      function storageChanged(event: StorageEvent) {
        if (event.key === key || event.key === null) update();
      }
      window.addEventListener("storage", storageChanged);
      return () => {
        listeners.delete(update);
        window.removeEventListener("storage", storageChanged);
      };
    },
  };
}
