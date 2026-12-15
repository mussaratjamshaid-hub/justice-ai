# ⚖️ JUSTICE AI
### Legal Rights, Complaint & Case Preparation Platform — Pakistan (English · اردو)

> **Understand Your Rights. Organize Your Case. Prepare for Justice.**

JUSTICE AI helps people in Pakistan understand general legal rights, register and track complaints, find the right official complaint channel, organise documents, evidence and timelines, and prepare focused questions before consulting a qualified lawyer.

> ⚠️ JUSTICE AI provides **general legal information, not legal advice or representation**. Complaints registered in the app are **not** filed with any government body. AI output is never presented as verified evidence or as a legal opinion.

---

## Contents
1. [Feature overview](#1-feature-overview)
2. [Quick start (Docker)](#2-quick-start-docker)
3. [Local development](#3-local-development)
4. [Demo mode vs live AI](#4-demo-mode-vs-live-ai)
5. [Architecture](#5-architecture)
6. [GenAI design & anti-fabrication safeguards](#6-genai-design--anti-fabrication-safeguards)
7. [Security & privacy model](#7-security--privacy-model)
8. [Database schema](#8-database-schema)
9. [API overview](#9-api-overview)
10. [Testing](#10-testing)
11. [Legal knowledge base & portal directory curation](#11-legal-knowledge-base--portal-directory-curation)
12. [Configuration reference](#12-configuration-reference)
13. [Known limitations & roadmap](#13-known-limitations--roadmap)

---

## 1. Feature overview

| Module | What it does |
|---|---|
| **Authentication & roles** | Registration, email verification (single-use hashed tokens), bcrypt password hashing, password reset, account lockout after 5 failed logins, JWT sessions, profile management. Four roles with separate dashboards: **Citizen**, **Legal Professional**, **Complaint Officer**, **Administrator**. |
| **AI Legal Rights Assistant** | Natural-language questions in English or Urdu → topic detection (family, property, employment, consumer, cybercrime, tenancy, harassment, financial, civil) → structured answer: user-stated facts *vs* AI interpretation, possible rights, general procedures, verified references with status/date, uncertainties, clarifying questions, next steps, urgency flag. Follow-up conversations are stored. |
| **Complaint registration portal** | 4-step wizard (details → description → evidence → review & consent). Auto-generated reference number (`JAI-2026-XXXXXX`), AI summary, AI category suggestion, timestamp, next steps and matching official channels. Drafts, edit, upload more documents, status tracking & notifications, PDF summary, withdrawal, response to “additional information required”. Workflow: Draft → Submitted → Under Review → Additional Info Required → Referred → Resolved → Closed (+ Withdrawn). |
| **Official portal directory** | Searchable/filterable directory of verified Pakistani complaint channels with eligibility, guidance, contacts, **verification source and last-verified date**. Links to the official portals only; no fake integrations. |
| **AI case preparation engine** | Turns a free-text situation into an editable workspace: overview, main issues, important dates, parties, documents, missing-information checklist, lawyer questions, preparation steps, unresolved questions. |
| **Document intelligence** | Upload PDF / DOCX / TXT / JPG / PNG. Magic-byte validation, private storage, text extraction (PyMuPDF, python-docx), OCR with Tesseract (eng+urd) for scans/images, AI summary, plain-language explanation, dates, names, important clauses (verbatim), missing info, full-text search, preview, download, delete. |
| **Case timeline generator** | AI proposes events from the situation **and each document** (linked to its source document, marked *unverified*). Users add/edit/confirm/delete events. Visual timeline + chronological table. |
| **Evidence management** | Evidence records with category, description, private notes, linked file and linked timeline events; search & filter; every view of shared material is audit-logged. |
| **Lawyer consultation preparation** | Briefing view + **PDF export** (facts, chronology, questions, documents to bring, unresolved concerns, checklist). Request consultations, share cases with verified lawyers (summary-only or with documents), revoke access. |
| **AI legal report generator** | Full report (case details, AI summary, timeline, document inventory, lawyer questions, general procedures, references requiring verification, disclaimers) as **PDF** and a print-friendly web view. Urdu text is shaped correctly in PDFs. |
| **Dashboards** | Citizen (stats, 6-month activity, status donut, categories, recent complaints/cases/conversations/activity, upcoming consultations), Officer (queue, caseload), Professional (requests, scheduling, notes, shared cases), Admin (users, complaint analytics, 30-day submissions, assignments, officers, professional verification, audit logs, knowledge base, directory, AI usage monitoring). Charts use Recharts. |
| **Notifications** | In-app notifications for submissions, status changes, uploads, assignments, consultation updates and 24-hour reminders; email via SMTP when configured. |
| **Bilingual UI** | English/Urdu switch with RTL layout; AI answers in the chosen language. |

## 2. Quick start (Docker)

Requirements: Docker 24+ with Compose v2.

```bash
cp .env.example .env
# edit .env: set SECRET_KEY (e.g. `openssl rand -hex 32`), POSTGRES_PASSWORD, optionally GEMINI_API_KEY and SMTP_*
docker compose up -d --build
open http://localhost:8080
```

* `db` – PostgreSQL 16 with **pgvector** (extension created by `database/init.sql`).
* `api` – FastAPI; runs `alembic upgrade head` on start, seeds reference data (roles, categories, legal sources, portal directory) and, if `SEED_DEMO_DATA=true`, labelled demo accounts.
* `web` – nginx serving the built React app and proxying `/api` to the API.

Interactive API docs: `http://localhost:8080/api/docs`.

**Demo accounts** (only when `SEED_DEMO_DATA=true`; password `Demo@12345`):

| Role | Email |
|---|---|
| Citizen | `citizen@demo.justice-ai.pk` |
| Legal professional (verified) | `lawyer@demo.justice-ai.pk` |
| Complaint officer | `officer@demo.justice-ai.pk` |
| Administrator | `admin@demo.justice-ai.pk` |

Demo records are flagged `is_demo` and shown with a **“Demo data”** badge. Set `SEED_DEMO_DATA=false` for any real deployment.

Run the test suite inside the container: `docker compose run --rm api sh -c "cd /srv && pytest"`.

## 3. Local development

```bash
# system packages (Debian/Ubuntu): tesseract-ocr tesseract-ocr-urd fonts-dejavu-core
# backend
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
export PYTHONPATH=$(pwd)/..:$(pwd)      # ai_engine, document_processor, legal_knowledge_base live at the repo root
uvicorn app.main:app --reload --port 8000   # SQLite by default; tables auto-created in dev

# frontend (Node 20+)
cd ../frontend
npm install
npm run dev        # http://localhost:5173 (proxies /api → :8000)
```

To use PostgreSQL locally: `DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/justice_ai USE_PGVECTOR=true alembic upgrade head`.

When SMTP is not configured (and `ENV` is not `production`), the API returns a clearly labelled **development-only** verification/reset link so the flows can be completed locally. In production these links are only sent by email.

## 4. Demo mode vs live AI

| | Live mode | Demo mode |
|---|---|---|
| Trigger | `GEMINI_API_KEY` set | no key (or a live call fails → `demo_fallback`) |
| Generation | Gemini (`GEMINI_MODEL`, default `gemini-2.5-flash`) with JSON `response_schema` | Deterministic heuristics: bilingual keyword topic classifier, hand-written general guidance without section numbers, regex extraction of dates/names/amounts/clauses |
| Embeddings | `gemini-embedding-001` (768-dim) | Hashed bag-of-words (`hash-bow-v1`) – real lexical retrieval |
| Labelling | “Live AI” badge | **“Demo mode – not live AI”** badge on every AI output, stored as `ai_mode`/`analysis_mode` |

Every AI call is logged (feature, mode, model, prompt name/version, latency, errors) and visible under **Admin → AI monitoring**. After adding an API key, run **Admin → Legal knowledge → Re-index embeddings** so the knowledge base is embedded with the live model.

## 5. Architecture

```
 React + TS + Tailwind + Recharts + Framer Motion  (frontend/)
        │  JWT bearer · JSON · multipart uploads
        ▼
 nginx  ── /api ──►  FastAPI  (backend/app)
                       ├── routers/      auth, users, complaints, directory, assistant, documents,
                       │                 cases (timeline, evidence, sharing, reports), consultations,
                       │                 notifications, officer, admin, dashboard
                       ├── services/     permissions (object-level authz), audit, notify (+SMTP),
                       │                 ai (engine + RAG retrieval + usage log), pdf, storage, seed, retention
                       ├── models.py     SQLAlchemy 2 (24 tables) · alembic/ migrations
                       │
                       ├── ai_engine/            Gemini client · versioned prompts · structured schemas
                       │                         · demo engine · reference-integrity guards · embeddings
                       ├── document_processor/   upload validation · PyMuPDF/docx/OCR extraction · entity extraction
                       └── legal_knowledge_base/ seed sources & verified portal directory · section-aware chunker
                       ▼
 PostgreSQL 16 + pgvector (HNSW cosine index)      private upload volume
```

## 6. GenAI design & anti-fabrication safeguards

1. **Retrieval first.** Each question retrieves top-k passages from active knowledge-base sources (pgvector cosine search, topic-aware boosting).
2. **Grounded prompt.** The versioned system prompt forbids inventing laws, sections, citations, fees, deadlines or procedures and requires citing only provided `chunk_id`s.
3. **Structured output.** Gemini is called with Pydantic `response_schema`; responses are re-validated server-side.
4. **Reference integrity guard** (`ai_engine/guards.py`): references not in the retrieved set are **dropped**; any “Section/Article/دفعہ N” mentioned in the answer that does not appear in retrieved official text is **flagged** to the user as unverified.
5. **Provenance shown.** Every reference displays source, jurisdiction, verification status (*Official text* / *Metadata verified* / *Pending verification*), check date, official link and an excerpt from the stored passage (never model-written).
6. **Facts vs interpretation.** `user_stated_facts` is separate from AI interpretation; uncertainties and “consult a lawyer” are explicit; danger keywords raise urgency and point to Police 15.
7. **Complaint channels** suggested by AI are filtered to slugs that exist in the verified directory.
8. **AI extractions** (timeline events, document dates/clauses) are stored as *unverified* until the user confirms them.

## 7. Security & privacy model

* **Authentication:** bcrypt (SHA-256 pre-hash), JWT (HS256) with expiry, lockout after 5 failures (15 min), constant-shape login errors, single-use hashed tokens for verification/reset (48 h / 1 h), identical response for unknown emails on reset.
* **Authorisation on every endpoint** + object-level checks in `services/permissions.py` (unauthorised lookups return **404** to prevent ID probing):
  * Citizens: only their own complaints, cases, documents, evidence, conversations.
  * Complaint officers: only complaints with an **active** assignment (reassignment revokes access) and their attachments; cannot edit complainant content.
  * Legal professionals: must be **verified by an admin**; see only cases explicitly shared by the owner (summary-only or with documents); never see private evidence notes; read-only.
  * Administrators: metadata only. Reading a complaint's narrative requires a **justified sensitive-access request** (min. 15-char reason), which is audit-logged and **notifies the complainant**. There is no admin endpoint that serves private documents.
* **Uploads:** extension whitelist, magic-byte sniffing (rejects spoofed files and macro-enabled DOCX), size limit, filename sanitisation, random storage names outside the web root, `0600` permissions, served only through authorised endpoints with `no-store` and `nosniff`.
* **Input validation** with Pydantic on every request; uniform 422 error format.
* **Rate limiting** on auth and AI endpoints (sliding window per IP).
* **Audit logs** for logins, complaint actions, status changes, uploads, downloads/previews, sharing, sensitive access, admin changes, consent changes and data exports.
* **Consent:** explicit per-complaint consent, per-case consent, and revocable account-level consent before any AI processing (HTTP 428 until given).
* **Data rights:** export all personal data (JSON), delete account (files purged, records deleted/anonymised), retention job for abandoned drafts, old conversations and AI usage logs.
* **Secrets:** only in environment variables; the Gemini key never reaches the browser. The app refuses to start in production with a placeholder `SECRET_KEY`.
* **Headers:** CSP, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: no-referrer`.

## 8. Database schema

24 normalised tables with FKs, check constraints, unique constraints and indexes (migration `backend/alembic/versions/0001_initial_schema.py`):

`roles`, `users`, `user_profiles`, `auth_tokens`, `complaint_categories`, `complaints`, `complaint_status_history`, `complaint_assignments`, `case_records`, `case_access_grants`, `timeline_events`, `documents`, `evidence`, `evidence_timeline_links`, `ai_conversations`, `ai_messages`, `ai_usage_logs`, `legal_sources`, `legal_chunks` (pgvector `vector(768)` + HNSW index), `official_portals`, `consultation_requests`, `consultation_notes`, `notifications`, `audit_logs`.

## 9. API overview

Full OpenAPI docs at `/api/docs`. Main groups:

| Prefix | Highlights |
|---|---|
| `/api/auth` | register, login, verify-email, resend-verification, forgot/reset-password, me |
| `/api/users` | profile update, change password, professional verification request, verified professionals list, data export, account deletion |
| `/api/complaints` | CRUD drafts, submit, withdraw, respond, `summary.pdf`, categories |
| `/api/directory` | official portals (search/filter), legal sources |
| `/api/assistant` | ask, conversations, status |
| `/api/documents` | upload (+analyse), list/search, detail, file (download/preview), analyse, update, delete |
| `/api/cases` | CRUD, generate, timeline CRUD + AI extract, evidence CRUD, grants, `report`, `briefing.pdf`, `report.pdf` |
| `/api/consultations` | request, list, upcoming, accept/decline/schedule/complete/cancel, notes |
| `/api/officer` | assigned complaints, stats, status change |
| `/api/admin` | overview, complaints (metadata), assign, status, sensitive access, users, staff accounts, officers, professional verification, audit logs, AI usage, legal sources (create/update/upload official text/re-index), portals, jobs (reminders, retention) |
| `/api/dashboard` | citizen, professional |

## 10. Testing

```bash
pip install -r backend/requirements-dev.txt
pytest            # from the repository root
```

63 tests across `tests/`:

| File | Covers |
|---|---|
| `test_auth.py` | registration, verification, hashing, weak passwords, role escalation, duplicates, lockout, reset, protected endpoints, profile, account deletion |
| `test_complaints.py` | submission (reference format, AI summary, portals), notifications, email-verification & consent gates, AI categorisation, edit rules, withdrawal, full officer workflow, PDF, filters |
| `test_permissions.py` | cross-citizen isolation, officer assignment scope & revocation, admin metadata-only + audited sensitive access, documents hidden from admins, professional grants (summary vs documents), unverified professionals |
| `test_documents.py` | PDF/DOCX/TXT extraction & analysis, **image OCR**, rejected types/spoofing/size, filename sanitising, search/preview/download/delete, complaint attachments |
| `test_cases_timeline.py` | case preparation output & editing, consent, AI timeline extraction (dedup, document linking), evidence linking, reports, consultation flow & reminders |
| `test_ai.py` | demo answer structure, Urdu, urgency, consent (428), conversation privacy, reference guard, **mocked live Gemini** (hallucinated reference stripped), labelled fallback, usage logging |
| `test_admin_and_validation.py` | admin-only endpoints, analytics, assignment, user management, professional verification, KB ingestion → retrieval → deactivation, directory integrity, validation errors, rate limiting, security headers, retention |

The suite was also exercised against PostgreSQL 16 (Alembic migration + API boot), and every page of the UI was checked in a headless browser (registration → verification → complaint wizard → submission → case workspace → AI timeline → document analysis → Urdu assistant).

## 11. Legal knowledge base & portal directory curation

**Portal directory** (`legal_knowledge_base/portals.json`) — checked on **9 Dec 2026** against official sites and reporting; each entry stores its verification source:

* Pakistan Citizen Portal (PMDU) · Wafaqi Mohtasib (Federal Ombudsman) · Office of the Ombudsman Punjab · **NCCIA** (the FIA Cyber Crime Wing was dissolved and replaced by the National Cyber Crime Investigation Agency; complaints via its official portal or helpline 1799) · FOSPAH · Punjab Consumer Protection Council portal · PTA Complaint Management System.
* Punjab Labour & HR Department is listed as **pending verification** (no contact details asserted).

Admins can add/edit entries; an entry can only be marked *verified* with a verification source and date. Direct submission is disabled for all entries (`supports_direct_submission=false`) because no officially authorised API integration exists.

**Legal sources** (`legal_knowledge_base/sources.json`) ship as **metadata + editorial scope notes** (no section numbers, clearly labelled “not statutory text”). To make provisions citable, an administrator uploads the **official text** (e.g. PDF from `pakistancode.gov.pk`) in *Admin → Legal knowledge*; it is chunked by section heading, embedded and marked *Official text*. Sources not yet checked are shown as *Pending verification*.

> Before relying on the platform with real users, have a qualified Pakistani lawyer review the seeded scope notes, verify each source against official publications, and upload official texts.

## 12. Configuration reference

See `.env.example`. Key variables: `SECRET_KEY`, `DATABASE_URL` / `POSTGRES_*`, `USE_PGVECTOR`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_EMBED_MODEL`, `EMBED_DIM`, `RAG_TOP_K`, `MAX_UPLOAD_MB`, `OCR_LANGS`, `SMTP_*`, `FRONTEND_URL`, `CORS_ORIGINS`, `RATE_LIMIT_*`, `RETENTION_*`, `SEED_DEMO_DATA`.

## 13. Upgrade modules (Dec 2026)

Added without breaking existing features (see `UPGRADE_NOTES.md` for the full plan, file list and run instructions):

| Module | What it does |
|---|---|
| **AI Legal Document Generator** (`/app/drafts`, `/api/drafts`) | Editable complaint summaries, formal letters and application drafts generated from user-supplied fields plus the user's own case/complaint record. Template-based and labelled as such; never invents legal provisions or citations — missing details stay as `[placeholders]`. Every draft is marked “AI-generated draft — for professional review”. Owner-only CRUD, PDF + DOCX export. |
| **Voice-Based Urdu Assistant** | Microphone input on the AI Assistant page using the browser Web Speech API (`ur-PK` / `en-US`). The transcript lands in the editable text box for review **before** sending; replies stay text-based. Browsers without speech recognition show an honest unsupported message. |
| **Smart Notification Center** | Per-user preferences (complaint updates, consultation reminders, pending tasks) enforced centrally in `services/notify.py` — opted-out categories are neither created nor emailed; account-security messages are never gated. Pending tasks are derived from real records (draft complaints, information requests, missing case information, upcoming consultations). |
| **Advanced Analytics** (`/app/analytics`, `/api/analytics`) | Complaint category statistics, complaint/case/consultation status distribution, 12-month trend, resolution rate. Citizens see only their own data; administrators see platform aggregates plus an admin performance summary. |
| **Background document analysis** | Uploads can request `analyze_in_background=true`; analysis runs via FastAPI `BackgroundTasks` with `documents.analysis_status` (`pending → processing → completed/failed`) and the Documents page polls until done. Synchronous analysis remains the default, so existing flows are unchanged. |

No new environment variables are required for these modules. Database changes ship as Alembic migration `0002` (SQLite dev databases get the new tables via `create_all`).

## 14. Known limitations & roadmap

* The seeded knowledge base contains no official statutory text yet; answers in both modes therefore cite scope notes marked *requires verification* until official texts are uploaded.
* UI translation covers navigation and core labels; long-form page copy is English. AI answers are fully bilingual (live mode), demo-mode Urdu covers the main guidance.
* The rate limiter and reminder scheduler are in-process (single API replica). For horizontal scaling move them to Redis / a worker.
* JWTs are stored in `localStorage`; for higher-assurance deployments switch to `httpOnly` cookies with CSRF protection and add refresh-token rotation and 2FA.
* Uploaded files are stored on a private volume; add at-rest encryption / object storage with server-side encryption and malware scanning (e.g. ClamAV) for production.
* Docker images were not built in the authoring environment; the compose file is validated and the services were run directly (Python 3.13, Node 22, PostgreSQL 16).

---

**Disclaimer:** JUSTICE AI is an information and organisation tool. It is not a law firm, does not provide legal representation, and does not file complaints with courts or government departments. Always consult a qualified lawyer for decisions about your case.
