import type {
  AccountSession,
  PcosCheckInput,
  PcosCheckRecord,
  PcosCheckResult,
  PcosPrefill,
  PrivacySummary,
  ChatResponse,
  HandOffs,
  Helpline,
  FurtherReading,
  JanAushadhiResult,
  Specialty,
  SummaryInput,
  VisitSummary,
  DueNotificationsResponse,
  HealthStatus,
  InsightsResponse,
  KnowledgeSource,
  Language,
  LanguageChoice,
  LifeStage,
  NotificationPreferences,
  PeriodInput,
  PeriodRecord,
  SymptomCatalogueItem,
  SymptomInput,
  SymptomRecord,
  TrackerSummary,
  TranslateResponse,
} from "./types";

export class ApiError extends Error {
  status: number;
  fieldErrors: Record<string, string>;

  constructor(status: number, message: string, fieldErrors: Record<string, string> = {}) {
    super(message);
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

const BASE = import.meta.env.VITE_API_BASE ?? "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, {
      credentials: "include",
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError(0, "Cannot reach the SakhiSahay server. Is the backend running?");
  }
  if (response.status === 204) return undefined as T;
  const text = await response.text();
  const body = text ? safeJson(text) : null;
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/api/auth/")) {
      window.dispatchEvent(new Event("ss-account-expired"));
    }
    const fieldErrors: Record<string, string> = {};
    if (body && Array.isArray(body.errors)) {
      for (const e of body.errors) fieldErrors[e.field || "_"] = e.message;
    }
    const detail =
      typeof body?.detail === "string"
        ? body.detail
        : typeof body?.detail?.message === "string"
          ? body.detail.message
          : response.statusText;
    throw new ApiError(response.status, detail || "Request failed", fieldErrors);
  }
  return body as T;
}

function safeJson(text: string) {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

export const api = {
  health: () => request<HealthStatus>("/api/health"),
  account: () => request<AccountSession>("/api/auth/session"),
  signup: (email: string, password: string, displayName: string) =>
    request<AccountSession>("/api/auth/signup", { method: "POST", body: JSON.stringify({ email, password, display_name: displayName }) }),
  login: (email: string, password: string) =>
    request<AccountSession>("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  logout: () => request<void>("/api/auth/logout", { method: "POST" }),
  changePassword: (currentPassword: string, newPassword: string) =>
    request<{ status: string }>("/api/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    }),
  forgotPassword: (email: string) =>
    request<{ message: string; delivery: string }>("/api/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  resetPassword: (token: string, newPassword: string) =>
    request<{ status: string }>("/api/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token, new_password: newPassword }),
    }),

  privacySummary: () => request<PrivacySummary>("/api/privacy/summary"),
  privacyExport: () => request<Record<string, unknown>>("/api/privacy/export"),
  privacyEraseAll: () => request<Record<string, number>>("/api/privacy/all", { method: "DELETE" }),

  pcosPrefill: () => request<PcosPrefill>("/api/pcos/prefill"),
  pcosCheck: (data: PcosCheckInput) => request<PcosCheckResult>("/api/pcos/check", { method: "POST", body: JSON.stringify(data) }),
  pcosHistory: () => request<PcosCheckRecord[]>("/api/pcos/history"),
  pcosClearHistory: () => request<void>("/api/pcos/history", { method: "DELETE" }),

  summary: () => request<TrackerSummary>("/api/tracker/summary"),
  symptomCatalogue: () => request<SymptomCatalogueItem[]>("/api/tracker/symptom-catalogue"),

  periods: () => request<PeriodRecord[]>("/api/tracker/periods"),
  createPeriod: (data: PeriodInput) => request<PeriodRecord>("/api/tracker/periods", { method: "POST", body: JSON.stringify(data) }),
  updatePeriod: (id: string, data: PeriodInput) =>
    request<PeriodRecord>(`/api/tracker/periods/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deletePeriod: (id: string) => request<void>(`/api/tracker/periods/${id}`, { method: "DELETE" }),

  symptoms: () => request<SymptomRecord[]>("/api/tracker/symptoms"),
  createSymptom: (data: SymptomInput) => request<SymptomRecord>("/api/tracker/symptoms", { method: "POST", body: JSON.stringify(data) }),
  updateSymptom: (id: string, data: SymptomInput) =>
    request<SymptomRecord>(`/api/tracker/symptoms/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deleteSymptom: (id: string) => request<void>(`/api/tracker/symptoms/${id}`, { method: "DELETE" }),
  deleteAllData: () => request<{ periods_deleted: number; symptoms_deleted: number }>("/api/tracker/all", { method: "DELETE" }),

  insights: () => request<InsightsResponse>("/api/insights"),

  chat: (
    question: string,
    language: LanguageChoice,
    includeTrackerContext: boolean,
    lifeStage: LifeStage | null = null,
    history: string[] = [],
    anonymous = false,
    allowLiveModel = true,
    issuedTriage: { level: "SAME_DAY" | "EMERGENCY_NOW"; category: string | null } | null = null,
  ) =>
    request<ChatResponse>("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        question,
        language,
        include_tracker_context: includeTrackerContext && !anonymous,
        use_tracker_for_safety: !anonymous,
        life_stage: lifeStage,
        history,
        anonymous,
        allow_live_model: allowLiveModel,
        issued_triage: issuedTriage,
      }),
    }),

  knowledgeSources: () => request<KnowledgeSource[]>("/api/knowledge/sources"),
  furtherReading: () => request<FurtherReading[]>("/api/knowledge/further-reading"),
  doctorOptions: (city: string, specialty: Specialty) =>
    request<HandOffs>(`/api/doctors/options?city=${encodeURIComponent(city)}&specialty=${specialty}`),
  helplines: () => request<Helpline[]>("/api/doctors/helplines"),
  janAushadhi: (q: string, city: string) =>
    request<JanAushadhiResult>(`/api/medicines/jan-aushadhi?q=${encodeURIComponent(q)}&city=${encodeURIComponent(city)}`),
  visitSummary: (data: SummaryInput) => request<VisitSummary>("/api/summary", { method: "POST", body: JSON.stringify(data) }),

  notificationPreferences: () => request<NotificationPreferences>("/api/notifications/preferences"),
  updateNotificationPreferences: (data: Partial<Omit<NotificationPreferences, "push_subscribed">>) =>
    request<NotificationPreferences>("/api/notifications/preferences", { method: "PUT", body: JSON.stringify(data) }),
  dueNotifications: (discreet = false) => request<DueNotificationsResponse>(`/api/notifications/due?discreet=${discreet ? "true" : "false"}`),
  vapidPublicKey: () => request<{ public_key: string | null }>("/api/notifications/vapid-public-key"),
  subscribePush: (data: { endpoint: string; p256dh: string; auth: string; notify_period?: boolean; notify_ovulation?: boolean; notify_complications?: boolean }) =>
    request<NotificationPreferences>("/api/notifications/subscribe", { method: "POST", body: JSON.stringify(data) }),
  unsubscribePush: () => request<void>("/api/notifications/subscribe", { method: "DELETE" }),

  translateAnswer: (text: string, targetLanguage: Language, allowLiveModel = true) =>
    request<TranslateResponse>("/api/chat/translate", {
      method: "POST",
      body: JSON.stringify({ text, target_language: targetLanguage, allow_live_model: allowLiveModel }),
    }),
};
