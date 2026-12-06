export type FlowLevel = "spotting" | "light" | "medium" | "heavy";

export interface PeriodRecord {
  id: string;
  start_date: string;
  end_date: string | null;
  flow: FlowLevel | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface PeriodInput {
  start_date: string;
  end_date?: string | null;
  flow?: FlowLevel | null;
  notes?: string | null;
}

export interface SymptomRecord {
  id: string;
  record_date: string;
  symptom: string;
  severity: number | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface SymptomInput {
  record_date: string;
  symptom: string;
  severity?: number | null;
  notes?: string | null;
}

export interface SymptomCatalogueItem {
  key: string;
  label: string;
  group: string;
}

export interface TrackerSummary {
  period_count: number;
  symptom_count: number;
  first_record_date: string | null;
  last_period_start: string | null;
  current_period_open: boolean;
}

export type InsightKind = "cycle_length" | "period_duration" | "symptom_frequency" | "symptom_days" | "guidance";

export interface Insight {
  kind: InsightKind;
  title: string;
  statement: string;
  basis: string;
  records_used: number;
  source_url: string | null;
  source_label: string | null;
}

export interface CycleStats {
  logged_periods: number;
  completed_cycles: number;
  cycle_lengths_days: number[];
  average_cycle_length: number | null;
  median_cycle_length: number | null;
  shortest_cycle: number | null;
  longest_cycle: number | null;
  average_period_duration: number | null;
  periods_with_duration: number;
  last_period_start: string | null;
  days_since_last_period_start: number | null;
}

export interface DataRequirement {
  metric: string;
  message: string;
}

export type PredictionStatus = "upcoming" | "due" | "later_than_usual" | "period_now";

export interface PeriodPrediction {
  predicted_start: string;
  window_start: string;
  window_end: string;
  expected_cycle_length: number;
  days_until: number;
  status: PredictionStatus;
  cycles_used: number;
  cycles_excluded: number;
  personal_weight: number;
  basis: string;
  symptom_hint: string | null;
  method: "history" | "ovulation" | "late_update";
}

export type FertileWindowStatus = "upcoming" | "active" | "passed" | "confirmed_lh";

export interface FertileWindow {
  window_start: string;
  window_end: string;
  estimated_ovulation: string;
  cycle_day_start: number;
  cycle_day_end: number;
  estimated_ovulation_day: number;
  status: FertileWindowStatus;
  days_until_start: number;
  prompt_lh_test: boolean;
  basis: string;
  planning_note: string;
  disclaimer: string;
}

export interface ComplicationAlert {
  id: string;
  severity: "advisory" | "urgent";
  category: "bleeding" | "cycle" | "pain" | "infection" | "late_period" | "general";
  title: string;
  message: string;
  recommended_action: string;
  source_url: string | null;
  source_label: string | null;
}

export interface CycleTrendPoint {
  start_date: string;
  length_days: number;
  period_days: number | null;
  normal_range: boolean;
}

export interface SymptomTrendPoint {
  symptom: string;
  label: string;
  group: string;
  days: number;
  severe_days: number;
}

export interface InsightsResponse {
  stats: CycleStats;
  insights: Insight[];
  requirements: DataRequirement[];
  prediction: PeriodPrediction | null;
  fertile_window: FertileWindow | null;
  alerts: ComplicationAlert[];
  planning_pregnancy: boolean;
  cycle_trend: CycleTrendPoint[];
  symptom_trend: SymptomTrendPoint[];
  generated_from: string;
}

export interface NotificationPreferences {
  planning_pregnancy: boolean;
  notify_period: boolean;
  notify_ovulation: boolean;
  notify_complications: boolean;
  push_subscribed: boolean;
}

export interface DueNotification {
  id: string;
  kind: "period_upcoming" | "ovulation_window" | "complication_alert";
  severity: "info" | "advisory" | "urgent";
  title: string;
  body: string;
  action_url: string;
  action_label: string;
}

export interface DueNotificationsResponse {
  generated_on: string;
  planning_pregnancy: boolean;
  notifications: DueNotification[];
}

export interface TranslateResponse {
  translated_text: string;
  target_language: Language;
  model: string | null;
  fallback_reason: string | null;
}

export type LanguageChoice = "auto" | "en" | "hi" | "hinglish";
export type Language = "en" | "hi" | "hinglish";
export type ResponseMode = "llm" | "retrieval_only" | "insufficient_evidence" | "triage_template" | "curated_guidance";
export type TriageLevel = "ROUTINE" | "SEE_DOCTOR" | "SAME_DAY" | "EMERGENCY_NOW";
export type LifeStage = "pregnant" | "postpartum" | "not_pregnant";

export interface TriageSignal {
  signal: string;
  source: "text" | "semantic" | "context" | "conversation" | "learned" | "llm";
  evidence: string;
}

export interface TriageInfo {
  level: TriageLevel;
  category: string | null;
  title: string | null;
  signals: TriageSignal[];
  source_url: string | null;
  source_label: string | null;
  post_check: string | null;
  safety_history?: string[];
  carried_from_earlier: boolean;
  barriers: string[];
  symptom_eased: boolean;
}

export interface SourceRef {
  ref: number;
  source_id: string;
  title: string;
  publisher: string;
  url: string;
  doc_type: string;
  topic: string;
  section: string | null;
  excerpt: string;
  score: number | null;
  accessed_date: string | null;
  updated_date: string | null;
  cited: boolean;
}

export interface SafetyNotice {
  level: "advisory" | "urgent";
  title: string;
  message: string;
  source_url: string | null;
  source_label: string | null;
}

export interface ChatResponse {
  answer: string;
  mode: ResponseMode;
  language_detected: Language;
  language_used: Language;
  sources: SourceRef[];
  safety: { level: "none" | "advisory" | "urgent"; notices: SafetyNotice[] };
  model: string | null;
  retrieved_count: number;
  best_score: number | null;
  evidence_strength: "none" | "weak" | "moderate" | "strong";
  latency_ms: number;
  fallback_reason: string | null;
  tracker_context_used: boolean;
  triage: TriageInfo | null;
  disclaimer: string;
  further_reading?: FurtherReading[];
}

export interface FurtherReading {
  id: string;
  title: string;
  publisher: string;
  url: string;
  topic: string;
  why: string;
  terms: string;
}

export interface HealthStatus {
  status: string;
  app_env: string;
  auth_mode: string;
  llm: { provider: string; model: string | null; configured: boolean };
  knowledge: {
    indexed_sources: number;
    embedding_model: string;
    index_ready: boolean;
    chunk_count: number;
    vector_store: string;
  };
}

export interface AccountSession {
  mode: "local" | "session";
  authenticated: boolean;
  account_id: string | null;
  display_name: string | null;
  email: string | null;
}

export interface KnowledgeSource {
  id: string;
  title: string;
  publisher: string;
  url: string;
  doc_type: string;
  topic: string;
  language: string;
  published_date: string | null;
  updated_date: string | null;
  accessed_date: string | null;
  license_note: string | null;
  chunk_count: number;
  status: string;
}

export type Specialty = "gynecologist" | "general-physician";

export interface HandOff {
  id: string;
  name: string;
  url: string;
  cost: string;
  how: string[];
  note: string;
}

export interface HandOffs {
  city: string | null;
  specialty: Specialty;
  options: HandOff[];
  notice: string;
}

export interface Helpline {
  number: string;
  name: string;
  when: string;
}

export interface JanAushadhiResult {
  query: string | null;
  list_available: boolean;
  total_on_list: number;
  matches: { drug_code: string; name: string; unit_size: string }[];
  list_source: { title: string; url: string; as_of: string };
  price_note: string;
  kendra: { official_site: string; maps_url: string; app: string; helpline: string; how: string[] };
  online_pharmacies: { name: string; url: string }[];
  pharmacy_note: string;
  facts: { text: string; source: string; url: string }[];
  advice: string;
}

export interface SummaryInput {
  months: number;
  include_cycles: boolean;
  include_symptoms: boolean;
  include_mood_symptoms: boolean;
  include_checks: boolean;
  reason: string | null;
  questions: string[];
}

export interface VisitSummary {
  generated_on: string;
  covers_from: string;
  covers_to: string;
  reason: string | null;
  questions: string[];
  suggested_specialist: Specialty;
  specialist_reason: string;
  flags: { text: string; basis: string }[];
  cycles: {
    periods_logged: number;
    last_period_start: string | null;
    median_cycle_length: number | null;
    shortest_cycle: number | null;
    longest_cycle: number | null;
    cycles_outside_21_35: number;
    average_period_days: number | null;
    longest_period_days: number | null;
    heavy_flow_periods: number;
    periods: { start: string; end: string | null; days: number | null; flow: string | null; cycle_length: number | null }[];
    prediction: PeriodPrediction | null;
  } | null;
  symptoms: { symptom: string; days: number; max_severity: number | null }[] | null;
  checks: { check: string; date: string; result: string }[] | null;
  note: string;
}

export type AdviceLanguage = "en" | "hi" | "hinglish";

// ---------------------------------------------------------------- PCOS self-check
export type PcosZone = "low" | "moderate" | "high";

export interface PcosCheckInput {
  age: number;
  height_cm: number;
  weight_kg: number;
  irregular_cycles: boolean | null;
  period_days: number | null;
  weight_gain: boolean;
  hair_growth: boolean;
  skin_darkening: boolean;
  hair_loss: boolean;
  pimples: boolean;
  fast_food: boolean;
  regular_exercise: boolean;
  follicles_left?: number | null;
  follicles_right?: number | null;
  years_since_first_period?: number | null;
  use_tracker: boolean;
  save_result: boolean;
  language: AdviceLanguage;
}

export interface PcosCheckResult {
  zone: PcosZone;
  probability: number;
  bmi: number;
  reasons: string[];
  filled_from_tracker: string[];
  advice: string[];
  saved_id: string | null;
  model_note: string;
  used_ultrasound?: boolean;
  ultrasound_note?: string | null;
}

export interface PcosCheckRecord {
  id: string;
  created_at: string;
  zone: PcosZone;
  probability: number;
}

export interface PcosPrefill {
  irregular_cycles: boolean | null;
  irregular_evidence: string | null;
  period_days: number | null;
  period_evidence: string | null;
}

// ---------------------------------------------------------------- privacy centre
export interface PrivacySummary {
  stored: { key: string; what: string; count: number }[];
  never_stored: string[];
  rights_note: string;
}
