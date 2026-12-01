import type {
  CalendarItem,
  CalendarItemUpdate,
  CalendarWindow,
} from "@/lib/calendarTypes";
import { API_URL } from "@/lib/config";
import type {
  BankFiles,
  BankProfile,
  StatementDetail,
  StatementPdf,
  StatementUploadReceipt,
  StatementView,
  TransactionFilters,
  TransactionSearch,
} from "@/lib/ledgerTypes";
import type {
  FormAnswer,
  GmailConnectionState,
  GmailConnectStart,
  OnboardingView,
  UploadOptions,
} from "@/lib/onboardingTypes";
import type {
  AccountBalance,
  AgentPolicy,
  AgentPolicyUpdate,
  AuditRecord,
  AuthConfig,
  BeloConnection,
  BeloConnectStart,
  ChainVerification,
  CurrentUser,
  DemoInfo,
  DemoScenarioKind,
  DemoScenarioResult,
  GuardrailViolation,
  InboxView,
  MemoryCreate,
  MemoryRecord,
  MemoryUpdate,
  OperationRecord,
  OperationStatus,
  RunDetail,
  RunView,
  ScanResult,
  Suggestion,
  TokenResponse,
  Webhook,
  WebhookCreate,
  WebhookDelivery,
  WebhookEventTypeInfo,
  WebhookUpdate,
  WebhookWithSecret,
  WhatsAppSetupStart,
  WhatsAppState,
} from "@/lib/types";

const TOKEN_KEY = "belo_agent_token";
const LOGIN_PATH = "/login";
const HTTP_UNAUTHORIZED = 401;
const HTTP_UNPROCESSABLE = 422;

export const tokenStore = {
  get: (): string | null =>
    typeof window === "undefined" ? null : sessionStorage.getItem(TOKEN_KEY),
  set: (token: string) => sessionStorage.setItem(TOKEN_KEY, token),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export class GuardrailBlockedError extends ApiError {
  constructor(readonly violations: GuardrailViolation[]) {
    super(
      HTTP_UNPROCESSABLE,
      "El control de seguridad bloqueó esta instrucción.",
    );
  }
}

export function authHeaders(): Record<string, string> {
  const token = tokenStore.get();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export function signOut(): void {
  tokenStore.clear();
  window.location.assign(LOGIN_PATH);
}

function violationsFrom(body: unknown): GuardrailViolation[] | null {
  const hasViolations =
    body !== null &&
    typeof body === "object" &&
    "violations" in body &&
    Array.isArray(body.violations);
  return hasViolations ? (body.violations as GuardrailViolation[]) : null;
}

function detailFrom(body: unknown, fallback: string): string {
  const detail =
    body !== null && typeof body === "object" && "detail" in body
      ? body.detail
      : null;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && typeof detail[0]?.msg === "string") {
    return detail[0].msg;
  }
  return fallback;
}

async function failure(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null);
  const violations = violationsFrom(body);
  if (violations) return new GuardrailBlockedError(violations);
  return new ApiError(
    response.status,
    detailFrom(body, `La solicitud falló (${response.status}).`),
  );
}

export async function authorizedFetch(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
  const hadToken = tokenStore.get() !== null;
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { ...authHeaders(), ...init.headers },
  });
  const sessionExpired = response.status === HTTP_UNAUTHORIZED && hadToken;
  if (sessionExpired) {
    signOut();
  }
  if (!response.ok) throw await failure(response);
  return response;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await authorizedFetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init.headers },
  });
  return (await response.json()) as T;
}

function send<T>(
  method: "POST" | "PUT" | "PATCH",
  path: string,
  payload: object,
): Promise<T> {
  return request<T>(path, { method, body: JSON.stringify(payload) });
}

async function remove(path: string): Promise<void> {
  await authorizedFetch(path, { method: "DELETE" });
}

/** One `banks` entry per file, in file order: the API pairs them by position. */
function uploadBody(rows: BankFiles[]): FormData {
  const body = new FormData();
  for (const row of rows) {
    for (const file of row.files) {
      body.append("banks", row.bank);
      body.append("files", file);
    }
  }
  return body;
}

function queryString(filters: TransactionFilters): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== "") params.set(key, String(value));
  }
  const query = params.toString();
  return query ? `?${query}` : "";
}

// The PDF needs the session token, so it is fetched as a blob, not linked directly.
async function statementPdf(statementId: string): Promise<StatementPdf> {
  const response = await authorizedFetch(`/statements/${statementId}/pdf`);
  const blob = await response.blob();
  return {
    url: URL.createObjectURL(blob),
    isLocked: response.headers.get("X-Pdf-Locked") === "true",
  };
}

export const api = {
  statements: () => request<StatementView[]>("/statements"),
  banks: () => request<BankProfile[]>("/banks"),
  statement: (statementId: string) =>
    request<StatementDetail>(`/statements/${statementId}`),
  statementPdf,
  transactions: (filters: TransactionFilters = {}) =>
    request<TransactionSearch>(`/transactions${queryString(filters)}`),
  login: (email: string, password: string) =>
    send<TokenResponse>("POST", "/auth/login", { email, password }),
  authConfig: () => request<AuthConfig>("/auth/config"),
  nicknameLogin: (nickname: string) =>
    send<TokenResponse>("POST", "/auth/nickname", { nickname }),
  me: () => request<CurrentUser>("/auth/me"),
  demoLogin: () => send<TokenResponse>("POST", "/auth/demo", {}),
  demoInfo: () => request<DemoInfo>("/demo/info"),
  demoScenario: (kind: DemoScenarioKind, billKey?: string) =>
    send<DemoScenarioResult>("POST", "/demo/scenarios", {
      kind,
      bill_key: billKey ?? null,
    }),
  demoAuthorizeBelo: (operate: boolean) =>
    send<BeloConnection>("POST", "/demo/belo/authorize", { operate }),
  demoConnectWhatsApp: () =>
    send<WhatsAppState>("POST", "/demo/whatsapp/connect", {}),
  inbox: () => request<InboxView>("/inbox"),
  stopRun: (runId: string, reason: string | null) =>
    send<RunView>("POST", `/agent/runs/${runId}/stop`, { reason }),
  steerRun: (runId: string, message: string) =>
    send<RunView>("POST", `/agent/runs/${runId}/steer`, { message }),
  operation: (operationId: string) =>
    request<OperationRecord>(`/operations/${operationId}`),
  startRun: (instruction: string) =>
    send<RunView>("POST", "/agent/runs", { instruction }),
  run: (runId: string) => request<RunDetail>(`/agent/runs/${runId}`),
  operations: (status?: OperationStatus) =>
    request<OperationRecord[]>(
      status ? `/operations?status=${status}` : "/operations",
    ),
  approve: (operationId: string, note: string | null) =>
    send<OperationRecord>("POST", `/operations/${operationId}/approve`, {
      note,
    }),
  reject: (operationId: string, note: string | null) =>
    send<OperationRecord>("POST", `/operations/${operationId}/reject`, {
      note,
    }),
  policy: () => request<AgentPolicy>("/policy"),
  updatePolicy: (update: AgentPolicyUpdate) =>
    send<AgentPolicy>("PUT", "/policy", update),
  accounts: () => request<AccountBalance[]>("/accounts"),
  scanNow: () => send<ScanResult>("POST", "/advisor/scan", {}),
  suggestion: (suggestionId: string) =>
    request<Suggestion>(`/advisor/suggestions/${suggestionId}`),
  acceptSuggestion: (suggestionId: string) =>
    send<Suggestion>("POST", `/advisor/suggestions/${suggestionId}/accept`, {}),
  dismissSuggestion: (suggestionId: string) =>
    send<Suggestion>(
      "POST",
      `/advisor/suggestions/${suggestionId}/dismiss`,
      {},
    ),
  auditRecords: () => request<AuditRecord[]>("/audit/records"),
  verifyAudit: () => request<ChainVerification>("/audit/verify"),
  memories: () => request<MemoryRecord[]>("/memories"),
  createMemory: (memory: MemoryCreate) =>
    send<MemoryRecord>("POST", "/memories", memory),
  updateMemory: (memoryId: string, update: MemoryUpdate) =>
    send<MemoryRecord>("PATCH", `/memories/${memoryId}`, update),
  deleteMemory: async (memoryId: string): Promise<void> => {
    await authorizedFetch(`/memories/${memoryId}`, { method: "DELETE" });
  },
  webhookEventTypes: () =>
    request<WebhookEventTypeInfo[]>("/webhooks/event-types"),
  webhooks: () => request<Webhook[]>("/webhooks"),
  createWebhook: (create: WebhookCreate) =>
    send<WebhookWithSecret>("POST", "/webhooks", create),
  updateWebhook: (webhookId: string, update: WebhookUpdate) =>
    send<Webhook>("PATCH", `/webhooks/${webhookId}`, update),
  deleteWebhook: async (webhookId: string) => {
    await authorizedFetch(`/webhooks/${webhookId}`, { method: "DELETE" });
  },
  rotateWebhookSecret: (webhookId: string) =>
    send<WebhookWithSecret>("POST", `/webhooks/${webhookId}/rotate-secret`, {}),
  testWebhook: (webhookId: string) =>
    send<WebhookDelivery>("POST", `/webhooks/${webhookId}/test`, {}),
  webhookDeliveries: (webhookId: string) =>
    request<WebhookDelivery[]>(`/webhooks/${webhookId}/deliveries`),
  beloConnection: () => request<BeloConnection>("/belo/connection"),
  startBeloConnect: (operate: boolean) =>
    send<BeloConnectStart>(
      "POST",
      operate ? "/belo/connect?operate=true" : "/belo/connect",
      {},
    ),
  disconnectBelo: () => remove("/belo/connection"),
  whatsapp: () => request<WhatsAppState>("/whatsapp"),
  connectWhatsApp: (phone: string) =>
    send<WhatsAppState>("PUT", "/whatsapp/phone", { phone }),
  newWhatsAppCode: () =>
    send<WhatsAppState>("POST", "/whatsapp/activation", {}),
  startWhatsAppOwnNumber: () =>
    send<WhatsAppSetupStart>("POST", "/whatsapp/own-number", {}),
  confirmWhatsAppOwnNumber: (setup_link_id: string, phone_number_id: string) =>
    send<WhatsAppState>("POST", "/whatsapp/own-number/confirm", {
      setup_link_id,
      phone_number_id,
    }),
  disconnectWhatsApp: () =>
    request<WhatsAppState>("/whatsapp/phone", { method: "DELETE" }),
  onboarding: () => request<OnboardingView>("/onboarding"),
  startOnboarding: () => send<OnboardingView>("POST", "/onboarding/start", {}),
  answerForm: (formId: string, answer: FormAnswer) =>
    send<OnboardingView>("POST", `/onboarding/forms/${formId}`, answer),
  uploadOptions: () => request<UploadOptions>("/onboarding/upload-options"),
  uploadStatements: async (rows: BankFiles[]) => {
    const response = await authorizedFetch("/onboarding/uploads", {
      method: "POST",
      body: uploadBody(rows),
    });
    return (await response.json()) as OnboardingView;
  },
  uploadStatementFiles: async (rows: BankFiles[]) => {
    const response = await authorizedFetch("/statements/uploads", {
      method: "POST",
      body: uploadBody(rows),
    });
    return (await response.json()) as StatementUploadReceipt;
  },
  unlockBank: (bankSlug: string, password: string) =>
    send<StatementView[]>(
      "POST",
      `/banks/${encodeURIComponent(bankSlug)}/password`,
      {
        password,
      },
    ),
  calendar: (start: string, end: string) =>
    request<CalendarWindow>(`/calendar?start=${start}&end=${end}`),
  calendarItem: (itemId: string) =>
    request<CalendarItem>(`/calendar/items/${itemId}`),
  readyOrders: () => request<CalendarItem[]>("/calendar/ready-orders"),
  calendarItemRuns: (itemId: string) =>
    request<RunView[]>(`/calendar/items/${itemId}/runs`),
  updateCalendarItem: (itemId: string, change: CalendarItemUpdate) =>
    send<CalendarItem>("PATCH", `/calendar/items/${itemId}`, change),
  markPaid: (itemId: string) =>
    send<CalendarItem>("POST", `/calendar/items/${itemId}/paid`, {}),
  runCalendarItem: (itemId: string) =>
    send<{ run_id: string }>("POST", `/calendar/items/${itemId}/run`, {}),
  gmailStatus: () => request<GmailConnectionState>("/gmail/status"),
  gmailConnect: () => send<GmailConnectStart>("POST", "/gmail/connect", {}),
  gmailConfirm: (connectedAccountId: string) =>
    send<GmailConnectionState>("POST", "/gmail/confirm", {
      connected_account_id: connectedAccountId,
    }),
};
