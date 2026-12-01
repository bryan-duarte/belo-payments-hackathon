export type Currency = "ARS" | "USD" | "USDC" | "BRL" | "MXN" | "COP" | "CLP";

export type Money = { amount: string; currency: Currency };

export type TokenResponse = { access_token: string; token_type: string };

export type Verdict = "execute" | "review" | "block";
export type RuleEffect = "pass" | "review" | "block";
export type OperationKind = "payment";

export type RiskSignalName =
  | "new_counterparty"
  | "amount_spike"
  | "velocity"
  | "off_hours";

export type RiskSignal = {
  name: RiskSignalName;
  fired: boolean;
  weight: string;
  detail: string;
};

export type RuleResult = {
  rule_id: string;
  name: string;
  effect: RuleEffect;
  reason: string;
  score?: string | null;
  signals?: RiskSignal[];
};

export type CurrencyLimits = {
  per_operation_max: string;
  auto_approve_max: string;
  monthly_budget: string;
  daily_max?: string | null;
};

export type CounterpartyLimit = {
  counterparty: string;
  currency: Currency;
  max_amount: string;
};

export type RiskSettings = {
  review_threshold: string;
  min_agent_confidence: string;
};

export type AgentPolicy = {
  id: string;
  version: number;
  allowed_operations: OperationKind[];
  limits: Partial<Record<Currency, CurrencyLimits>>;
  blocked_counterparties: string[];
  counterparty_limits: CounterpartyLimit[];
  risk: RiskSettings;
  created_at: string;
};

export type AgentPolicyUpdate = Omit<
  AgentPolicy,
  "id" | "version" | "created_at"
>;

export type OperationStatus =
  | "proposed"
  | "pending_approval"
  | "approving"
  | "executed"
  | "blocked"
  | "rejected";

export type DecisionActor = "agent" | "human" | "system";

export type PaymentRequest = {
  owner_id: string;
  run_id: string | null;
  kind: OperationKind;
  account_id: string;
  counterparty: string;
  amount: Money;
  reason: string;
  agent_confidence?: string | null;
};

export type DecisionRecord = {
  id: string;
  operation_id: string;
  actor: DecisionActor;
  verdict: Verdict;
  rule_results: RuleResult[];
  explanation: string;
  policy_id: string | null;
  policy_version: number | null;
  note: string | null;
  created_at: string;
};

export type OperationRecord = {
  id: string;
  owner_id: string;
  run_id: string | null;
  request: PaymentRequest;
  status: OperationStatus;
  transfer_id: string | null;
  decisions: DecisionRecord[];
  created_at: string;
};

export type RunStatus =
  | "queued"
  | "running"
  | "completed"
  | "failed"
  | "stopped";

export const LIVE_RUN_STATUSES: ReadonlySet<RunStatus> = new Set([
  "queued",
  "running",
]);

export type RunEventType =
  | "run_started"
  | "memories_recalled"
  | "todos"
  | "thinking"
  | "tool_started"
  | "tool_finished"
  | "llm_call"
  | "operation"
  | "agent_summary"
  | "limit_exceeded"
  | "steer_requested"
  | "steer_applied"
  | "run_stopped"
  | "findings_recorded"
  | "belo_order_prepared"
  | "run_finished";

export type RunEvent = {
  seq: number;
  run_id: string;
  type: RunEventType;
  payload: Record<string, unknown>;
  at: string;
};

export type RunPurpose = "chat" | "research" | "bill_order";

export type RunView = {
  id: string;
  /** Short title written by the backend; older runs have none. */
  title?: string | null;
  instruction: string;
  status: RunStatus;
  summary: string | null;
  limit_hit: string | null;
  operation_id: string | null;
  created_at: string;
  purpose: RunPurpose;
  calendar_item_id: string | null;
  /** Offers a finished research run recorded; null when it recorded none. */
  offers_found?: number | null;
};

export type RunDetail = RunView & {
  events: RunEvent[];
  operation: OperationRecord | null;
};

export type AccountBalance = {
  account_id: string;
  currency: Currency;
  available: string;
};

export type GuardrailViolation = {
  code: string;
  message: string;
  probability: number;
};

export type AuditRecord = {
  seq: number;
  event_id: string;
  event_type: string;
  owner_id: string;
  subject_id: string | null;
  summary: string;
  payload: Record<string, unknown>;
  evidence: Record<string, unknown>;
  occurred_at: string;
  recorded_at: string;
  prev_hash: string;
  hash: string;
};

export type ChainVerification = {
  is_intact: boolean;
  records_checked: number;
  head_hash: string | null;
  first_broken_seq: number | null;
  reason: string | null;
  pending_events: number;
  verified_at: string;
};
export type MemoryKind = "preference" | "fact" | "feedback" | "event";
export type MemorySource =
  | "run"
  | "approval"
  | "rejection"
  | "manual"
  | "statement";

export type MemoryRecord = {
  id: string;
  kind: MemoryKind;
  text: string;
  counterparty: string | null;
  source: MemorySource;
  source_id: string | null;
  active: boolean;
  created_at: string;
  updated_at: string;
};

export type MemoryCreate = {
  kind: MemoryKind;
  text: string;
  counterparty: string | null;
};

export type MemoryUpdate = Partial<MemoryCreate & { active: boolean }>;
export type CurrentUser = {
  user_id: string;
  email: string;
  nickname: string | null;
  is_demo: boolean;
};

export type AuthConfig = { open_signup: boolean; demo_mode: boolean };

export type DemoScenarioKind = "bill_gmail" | "bill_whatsapp" | "advisor_scan";

export type DemoScenarioResult = {
  kind: DemoScenarioKind;
  message: string;
  link: string | null;
};

/** What the default rules do with a demo bill of this amount. */
export type DemoBillResult = "auto_paid" | "needs_approval" | "blocked";

export type DemoBill = {
  key: string;
  company: string;
  service: string;
  amount: string;
  expected: DemoBillResult;
};

export type DemoInfo = {
  holder_name: string;
  email: string;
  bills: DemoBill[];
  whatsapp_ready: boolean;
};

export type InboxItemKind = "run" | "approval" | "suggestion" | "notice";

/** Where a Belo payment of a thread stands. Payments lead the Bandeja. */
export type PaymentStatus = "to_pay" | "paid" | "blocked";

export type InboxItem = {
  kind: InboxItemKind;
  id: string;
  run_id: string | null;
  title: string;
  subtitle: string | null;
  status: string;
  needs_you: boolean;
  amount: Money | null;
  link: string | null;
  /** Set only on a finished research run: how many offers it found (0 = nothing worth reading). */
  offers_found?: number | null;
  payment?: PaymentStatus | null;
  purpose?: RunPurpose | null;
  /** True for a run of a calendar item, false for a run that the user asked for. */
  scheduled?: boolean;
  at: string;
};

export type InboxCounts = {
  total: number;
  needs_you: number;
  running: number;
  suggestions: number;
};

export type InboxView = { items: InboxItem[]; counts: InboxCounts };

export type SuggestionSeverity = "info" | "warning" | "high";
export type SuggestionStatus = "open" | "accepted" | "dismissed";
export type SuggestionActionKind = "freeze_card" | "agent_run" | "acknowledge";

export type SuggestionAction = {
  kind: SuggestionActionKind;
  label: string;
  card_id?: string | null;
  instruction?: string | null;
};

export type Suggestion = {
  id: string;
  kind: string;
  severity: SuggestionSeverity;
  status: SuggestionStatus;
  title: string;
  insight: string;
  action: SuggestionAction;
  evidence: string[];
  trigger: "scheduled" | "manual";
  run_id: string | null;
  created_at: string;
  resolved_at: string | null;
};

export type ScanResult = {
  trigger: "scheduled" | "manual";
  scanned_transactions: number;
  created: Suggestion[];
  already_known: number;
};

export type DomainEventType =
  | "run.started"
  | "run.completed"
  | "run.failed"
  | "operation.pending_approval"
  | "operation.executed"
  | "operation.blocked"
  | "operation.rejected"
  | "suggestion.created"
  | "policy.updated";

export type WebhookFormat = "generic" | "slack";

export type Webhook = {
  id: string;
  url: string;
  format: WebhookFormat;
  event_types: DomainEventType[];
  description: string | null;
  active: boolean;
  secret_hint: string;
  created_at: string;
};

export type WebhookWithSecret = Webhook & { secret: string };

export type WebhookCreate = {
  url: string;
  event_types: DomainEventType[];
  description: string | null;
};

export type WebhookUpdate = Partial<
  Pick<Webhook, "url" | "event_types" | "description" | "active">
>;

export type DeliveryStatus = "pending" | "succeeded" | "failed";

export type WebhookDelivery = {
  id: string;
  webhook_id: string;
  event_id: string;
  event_type: string;
  summary: string;
  status: DeliveryStatus;
  attempts: number;
  response_status: number | null;
  last_error: string | null;
  next_attempt_at: string | null;
  created_at: string;
  delivered_at: string | null;
};

export type WebhookEventTypeInfo = { type: DomainEventType; label: string };

export type BeloConnectionStatus =
  | "connected"
  | "needs_reconnect"
  | "disconnected";

export type BeloConnection = {
  status: BeloConnectionStatus;
  scopes: string[];
  can_operate: boolean | null;
  connected_at: string | null;
};

export type BeloConnectStart = {
  authorize_url: string;
};

export type WhatsAppLinkStatus = "disconnected" | "pending" | "active";

export type WhatsAppActivation = {
  code: string;
  link: string | null;
  expires_at: string | null;
};

export type WhatsAppConnectionMode = "sandbox" | "own_number";

export type WhatsAppState = {
  phone: string | null;
  status: WhatsAppLinkStatus;
  mode: WhatsAppConnectionMode;
  activation: WhatsAppActivation | null;
  activated_at: string | null;
  sandbox_display_number: string;
  chat_link: string | null;
  own_number_available: boolean;
};

export type WhatsAppSetupStart = { redirect_url: string };
