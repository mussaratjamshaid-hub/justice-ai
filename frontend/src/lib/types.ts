export type Role = "citizen" | "legal_professional" | "complaint_officer" | "administrator";

export interface Profile {
  phone?: string | null; city?: string | null; province?: string | null; organization?: string | null; bio?: string | null;
  bar_enrollment_no?: string | null; bar_council?: string | null; specializations: string[];
  professional_status: "none" | "pending" | "verified" | "rejected"; notify_email: boolean; ai_processing_consent: boolean;
}
export interface User {
  id: number; email: string; full_name: string; role: Role; email_verified: boolean; preferred_language: "en" | "ur";
  is_active: boolean; is_demo: boolean; created_at: string; profile: Profile | null; last_login_at?: string | null;
}
export interface Brief { id: number; full_name: string; role: Role }

export interface Portal {
  id: number; slug: string; name: string; name_ur?: string | null; categories: string[]; jurisdiction: string; website: string;
  complaint_url?: string | null; phone?: string | null; email?: string | null; address?: string | null; eligibility: string;
  guidance: string[]; notes?: string | null; verification_status: "verified" | "pending"; verification_source?: string | null;
  last_verified_at?: string | null; supports_direct_submission: boolean; is_active: boolean;
}

export interface HistoryItem { from_status: string | null; to_status: string; note: string | null; changed_by: Brief | null; created_at: string }
export interface Complaint {
  id: number; reference_no: string; title: string; category: string | null; category_name: string | null; status: string; is_demo: boolean;
  submitted_at: string | null; created_at: string; updated_at: string | null; assigned_officer: Brief | null;
  description?: string; incident_date?: string | null; location?: string | null; involved_party?: string | null; preferred_language?: string;
  consent_given?: boolean; ai_summary?: string | null; ai_suggested_category?: string | null; ai_next_steps?: string[];
  ai_suggested_portals?: string[]; ai_mode?: string | null; owner?: Brief; history?: HistoryItem[]; documents?: Doc[]; portals?: Portal[];
  notice?: string; allowed_transitions?: string[];
}

export interface DocAnalysis {
  document_type?: string; summary?: string; plain_language_explanation?: string; key_dates?: { date: string; description: string }[];
  names?: string[]; important_clauses?: { title: string; text: string; explanation: string }[]; missing_information?: string[];
  cautions?: string[]; disclaimer?: string;
}
export interface Doc {
  id: number; original_filename: string; mime_type: string; size_bytes: number; sha256: string; category: string; case_id: number | null;
  complaint_id: number | null; ocr_used: boolean; page_count: number | null; has_text: boolean; analysis: DocAnalysis | null;
  analysis_mode: string | null; analysis_status?: string; uploaded_at: string; is_demo: boolean; extracted_text?: string | null; match_snippet?: string; warnings?: string[];
}

export interface TimelineEvent {
  id: number; case_id: number; title: string; event_date: string | null; date_text: string | null; description: string; category: string;
  document_id: number | null; verification_status: "unverified" | "user_confirmed" | "document_supported"; source: "user" | "ai"; created_at: string;
}
export interface Evidence {
  id: number; case_id: number; title: string; description: string; category: string; private_notes: string | null; document: Doc | null;
  event_ids: number[]; created_at: string;
}
export interface CaseRecord {
  id: number; title: string; category: string | null; status: string; complaint_id: number | null; is_demo: boolean; ai_mode: string | null;
  ai_generated_at: string | null; user_edited_at: string | null; created_at: string; updated_at: string | null; event_count: number;
  document_count?: number; situation?: string; overview?: string | null; main_issues?: string[]; important_dates?: { date: string; description: string }[];
  parties?: { name: string; role: string }[]; available_documents?: string[]; missing_information?: string[]; lawyer_questions?: string[];
  preparation_steps?: string[]; unresolved_questions?: string[]; is_owner?: boolean; owner?: Brief; events?: TimelineEvent[]; documents?: Doc[];
  evidence?: Evidence[]; grants?: { id: number; grantee: Brief; include_documents: boolean; created_at: string }[];
}

export interface Reference {
  chunk_id: number; source_title: string; heading: string | null; excerpt: string; official_url: string | null; jurisdiction: string;
  verification_status: string; is_official_text: boolean; verified_at: string | null; relevance: string; requires_verification: boolean;
}
export interface LegalAnswer {
  topic: string; topic_label: string; summary: string; user_stated_facts: string[]; general_information: string[]; possible_rights: string[];
  general_procedures: string[]; references: Reference[]; uncertainties: string[]; follow_up_questions: string[]; next_steps: string[];
  consult_professional: boolean; urgency: "low" | "medium" | "high"; disclaimer: string; mode: string;
  guard_report: { dropped_references: number[]; unverified_citations: string[] }; retrieved_passages: number;
}
export interface Message { id: number; role: "user" | "assistant"; content: string; structured: LegalAnswer | null; mode: string | null; created_at: string }

export interface Consultation {
  id: number; topic: string; message: string; status: string; preferred_mode: string; scheduled_at: string | null; case_id: number | null;
  case_title: string | null; client: Brief; professional: Brief | null; created_at: string;
}
export interface Notification { id: number; type: string; title: string; body: string; link: string | null; read: boolean; emailed: boolean; created_at: string }

export interface DraftTemplate { id: string; name: string; description: string; fields: string[] }
export interface Draft {
  id: number; template: string; title: string; content: string; fields: Record<string, string>;
  language: string; generation_mode: string; case_id: number | null; complaint_id: number | null;
  notice: string; created_at: string; updated_at: string | null;
}
export interface NotificationPrefs { complaint_updates: boolean; consultation_reminders: boolean; pending_tasks: boolean }
export interface PendingTask { kind: string; title: string; detail: string; link: string; created_at: string }
export interface AnalyticsData {
  scope: "own" | "platform"; generated_at: string;
  totals: { complaints: number; submitted: number; drafts: number; resolved_or_closed: number;
            cases: number; consultations: number; resolution_rate_pct: number | null };
  complaints_by_category: { category: string; count: number }[];
  complaints_by_status: { status: string; count: number }[];
  cases_by_status: { status: string; count: number }[];
  consultations_by_status: { status: string; count: number }[];
  monthly_trend: { month: string; complaints: number; submitted: number; cases: number }[];
  admin?: { users_total: number; users_new_30d: number; documents_total: number; active_assignments: number;
            unassigned_open_complaints: number; complaints_new_30d: number; ai_calls_30d: number; ai_failures_30d: number };
}
