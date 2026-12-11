export type Decision = "ALLOW" | "REAIM" | "ESCALATE";
export type Outcome =
  | "VERIFIED"
  | "NO_EFFECT"
  | "UNEXPECTED_EFFECT"
  | "PARTIAL_EFFECT"
  | "AMBIGUOUS"
  | "EXECUTION_ERROR"
  | "NOT_EXECUTED";

export interface Metrics {
  decisions: number;
  allowed: number;
  reaimed: number;
  escalated: number;
  verified: number;
  not_executed: number;
  integrity_valid: boolean;
  mode: "demo" | "local" | string;
}

export interface EventRecord {
  id: number;
  created_at: number;
  kind: string;
  run_id: string | null;
  payload: {
    proposal?: {
      run_id?: string;
      step_id?: string;
      intent?: {
        operation?: string;
        target?: { label?: string; application?: string };
      };
    };
    decision?: { decision?: Decision; reason?: string; risk?: string };
    outcome?: Outcome;
    [key: string]: unknown;
  };
}

export interface EventsResponse {
  items: EventRecord[];
  integrity_valid: boolean;
}

export interface Escalation {
  id: string;
  action_id: string;
  status: string;
  approvable: boolean;
  expires_at: number;
  payload: {
    proposal?: {
      run_id?: string;
      step_id?: string;
      intent?: {
        operation?: string;
        target?: { label?: string; application?: string; role?: string };
      };
      action?: { type?: string; x?: number; y?: number };
    };
    decision?: { decision?: Decision; reason?: string; risk?: string };
  };
}

export interface PolicyRule {
  id: string;
  when: { application?: string; operation?: string; risks?: string[] };
  effect: "allow" | "deny" | "require_approval";
  explanation: string;
}

export interface Policy {
  id: string;
  name: string;
  version: number;
  default_effect: string;
  rules: PolicyRule[];
}

export interface PoliciesResponse {
  items: Policy[];
  active: { id: string; version: number } | null;
}

export interface Health {
  status: "ok" | string;
  mode: "demo" | "local" | string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  const payload: unknown = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail =
      typeof payload === "object" && payload !== null && "detail" in payload
        ? String(payload.detail)
        : `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return payload as T;
}

export const api = {
  metrics: () => request<Metrics>("/v1/dashboard/summary"),
  health: () => request<Health>("/health"),
  events: (limit = 100) => request<EventsResponse>(`/v1/events?limit=${limit}`),
  escalations: (status?: string) => {
    const query = status
      ? `?status=${encodeURIComponent(status)}&limit=100`
      : "?limit=100";
    return request<{ items: Escalation[] }>(`/v1/escalations${query}`);
  },
  policies: () => request<PoliciesResponse>("/v1/policies"),
  evidence: () =>
    request<{ valid: boolean; events: number }>("/v1/evidence/verify"),
  review: (
    item: Escalation,
    choice: "approve" | "reject" | "reaim" | "abort",
  ) =>
    request<{ id: string; status: string; approval_id?: string }>(
      `/v1/escalations/${encodeURIComponent(item.id)}/${choice}`,
      {
        method: "POST",
        body: JSON.stringify({
          action_id: item.action_id,
          reason: `${choice} selected in the local review queue`,
        }),
      },
    ),
};
