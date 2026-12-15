# JUSTICE AI — Upgrade Notes (Dec 2026)

## Implementation plan (as executed)

1. **Inspect first.** The existing codebase was audited before coding. Most of
   the requested platform already existed and was left untouched (see below).
2. **Add only the genuinely missing modules** as real backend + frontend
   functionality, following existing patterns (owner-only 404 permission
   checks, serializers, audit logging, Recharts, dark navy/teal/gold design).
3. **Database changes** via a new Alembic migration (`0002`); SQLite dev
   databases pick the new tables up through the existing `create_all` path.
4. **Test** with new pytest coverage for every new endpoint, run the full
   suite, and verify the frontend production build.

## Already existed (verified, not duplicated)

- **AI Document Analyzer** — PDF/DOCX/TXT/image upload with magic-byte
  validation, text extraction, Tesseract OCR (eng+urd), AI summary,
  plain-language explanation, key dates, names, verbatim important clauses,
  missing-information list, search/preview/download/delete.
- **Smart Case Timeline** — AI-proposed events from the situation and each
  document (linked, marked unverified), user add/edit/confirm/delete, visual
  timeline + chronological table.
- **Legal Research Assistant** — Pakistani legal information grounded in a
  verified knowledge base with source citations/links, verification status
  and dates, reference-integrity guards that drop unverified citations,
  uncertainty + follow-up questions, English/Urdu.
- **Smart Case Preparation** — editable workspace: overview, main issues,
  important dates, parties, documents, missing-information checklist, lawyer
  questions, preparation steps, PDF briefing/report export.
- **Dashboards with charts** — citizen/professional/admin dashboards with
  Recharts (status donut, category bars, 6-month activity).
- **Notifications** — in-app notifications + optional SMTP email, unread
  counts, mark-read, consultation reminders from the maintenance loop.
- **Auth/permissions** — 4 roles, object-level authorization with 404
  anti-probing, consent gating for AI processing, audit logs.

## Newly added in this upgrade

### 1. AI Legal Document Generator
- `GET /api/drafts/templates`, `POST /api/drafts/generate`, `GET /api/drafts`,
  `GET/PATCH/DELETE /api/drafts/{id}`, `GET /api/drafts/{id}/export.pdf`,
  `GET /api/drafts/{id}/export.docx`.
- Templates: complaint summary, formal letter, application draft. Generated
  deterministically from user-supplied fields plus the user's own linked
  case/complaint record (ownership verified). **No legal provisions,
  section numbers or case citations are ever inserted**; missing details are
  `[placeholders]`. Generation mode is labelled `template` (honest labelling,
  same spirit as the existing demo/live AI badges).
- Drafts persist per user (`legal_drafts` table), fully editable, owner-only
  (other users get 404), audit-logged. Every draft, PDF and DOCX carries
  “AI-generated draft — for professional review”.
- Frontend page `/app/drafts`: template picker, fields, optional case/
  complaint linking, editable editor, save, PDF/DOCX export, delete,
  loading/error/empty states, sidebar entry (citizen + professional).

### 2. Voice-Based Urdu Assistant
- `frontend/src/components/VoiceInput.tsx`: Web Speech API
  (`SpeechRecognition`/`webkitSpeechRecognition`), `ur-PK` / `en-US` toggle,
  mic start/stop, permission-denied and unsupported-browser messages.
- Integrated into the AI Assistant page: the transcript is placed in the
  editable question box for **review before submitting**; nothing is sent
  automatically. Responses remain text-based.
- Backend `Permissions-Policy` changed from `microphone=()` to
  `microphone=(self)` so the mic works when served same-origin.
- Note: speech recognition quality depends on the browser (best in
  Chrome/Edge); some browsers send audio to their vendor's service. This is
  a browser feature, not a JUSTICE AI integration, and is not claimed as one.

### 3. Smart Notification Center
- `notification_preferences` table + `GET/PUT /api/notifications/preferences`
  (complaint updates, consultation reminders, pending tasks; defaults on).
- Preferences are enforced centrally in `services/notify.py`: opted-out
  categories are neither stored nor emailed. Account-security, admin,
  privacy, assignment and case-shared messages are never gated.
- `GET /api/notifications/pending-tasks`: real tasks derived from the user's
  records — draft complaints not submitted, `additional_info_required`
  complaints, active cases with missing information, consultations in the
  next 7 days. Returns `enabled: false` when the user opted out.
- Frontend: preferences toggles + pending-tasks panel on the Notifications
  page.

### 4. Advanced Analytics
- `GET /api/analytics/overview?months=12` — own-data scope for
  citizen/professional/officer, platform scope for administrators.
  Complaint category statistics, complaint/case/consultation status
  distribution, monthly trend (created/submitted/cases), resolution rate.
- `GET /api/analytics/admin` — admin-only performance summary (users,
  documents, active/unassigned assignments, AI calls/failures last 30 days).
- Frontend page `/app/analytics` with existing Recharts components
  (trend area chart, category bars, status donuts), stat cards,
  loading/error/empty states, sidebar entry (all roles; admin sees platform).

### 5. Background document analysis
- `documents.analysis_status`: `none | pending | processing | completed | failed`.
- Upload accepts `analyze_in_background=true` (with `analyze=true`):
  analysis runs via FastAPI `BackgroundTasks` in its own DB session; the
  Documents page polls every 4 s while any document is pending/processing
  and shows status chips (analysing / failed — open to retry).
- Synchronous analysis remains the default, so the existing upload flow and
  tests are unchanged. This is in-process background work (single replica),
  consistent with the existing rate-limiter/reminder design; for horizontal
  scaling move it to a real worker queue.

### Bug fix
- `backend/requirements.txt`: `pillow==13.0.0.post1` does not exist on PyPI;
  changed to `pillow>=11.0,<14.0`.

## Environment variables

**No new environment variables are required.** Existing variables
(`SECRET_KEY`, `DATABASE_URL`, `GEMINI_API_KEY`, `SMTP_*`, …) are unchanged;
see `.env.example` and README §12. Without `GEMINI_API_KEY` the platform
runs in clearly labelled Demo AI mode, as before.

## How to run locally

> **Python version matters:** use **Python 3.12**. Python 3.15 is too new —
> `pydantic-core` has no wheel for it and the source build fails.

Backend (terminal 1, from the project root):

```powershell
py -3.12 -m venv venv312
venv312\Scripts\python -m pip install -r backend\requirements.txt
$env:PYTHONPATH = "$PWD;$PWD\backend"
venv312\Scripts\python -m uvicorn app.main:app --port 8000
```

Frontend (terminal 2):

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 (the API alone on :8000 returns 404 for `/` in
this layout — that is expected). Demo login (when `SEED_DEMO_DATA=true`):
`citizen@demo.justice-ai.pk` / `Demo@12345`.

PostgreSQL deployments: run `alembic upgrade head` in `backend/` to apply
migration `0002`. Docker Compose users get this automatically on API start.

Tests (from project root): `pytest` (needs `backend/requirements-dev.txt`;
the image-OCR test additionally needs the `tesseract` binary installed).

## Legal safety

- JUSTICE AI is not a lawyer and does not give legal advice or representation.
- Generated drafts are preparation aids marked for professional review; they
  contain no fabricated provisions or citations, and placeholders must be
  completed and checked by the user / a qualified legal professional.
- Legal information keeps its existing verified-source citations,
  verification status and uncertainty communication.
- Complaints and drafts stored in JUSTICE AI are **not** filed with any
  court or government department.

## Files created

- `backend/app/routers/drafts.py`
- `backend/app/routers/analytics.py`
- `backend/app/services/drafts.py`
- `backend/alembic/versions/0002_drafts_prefs_analysis_status.py`
- `frontend/src/pages/app/Drafts.tsx`
- `frontend/src/pages/app/Analytics.tsx`
- `frontend/src/components/VoiceInput.tsx`
- `tests/test_upgrade_modules.py`
- `UPGRADE_NOTES.md` (this file)

## Files modified

- `backend/app/models.py` — `LegalDraft`, `NotificationPreference`,
  `Document.analysis_status`
- `backend/app/schemas.py` — `DraftGenerateIn`, `DraftUpdate`,
  `NotificationPrefsIn`
- `backend/app/serializers.py` — `draft_out`, `notification_prefs_out`,
  `analysis_status` in `document_out`
- `backend/app/routers/notifications.py` — preferences + pending-tasks endpoints
- `backend/app/routers/documents.py` — opt-in background analysis + status
- `backend/app/services/notify.py` — preference gating
- `backend/app/main.py` — register drafts/analytics routers,
  `microphone=(self)` permissions policy
- `backend/requirements.txt` — pillow pin fix
- `frontend/src/App.tsx` — `/app/drafts`, `/app/analytics` routes
- `frontend/src/components/Layout.tsx` — sidebar entries
- `frontend/src/lib/types.ts` — Draft/Analytics/preference types,
  `analysis_status`
- `frontend/src/lib/i18n.tsx` — `drafts` / `analytics` nav labels (en + ur)
- `frontend/src/pages/app/Assistant.tsx` — voice input integration
- `frontend/src/pages/app/Notifications.tsx` — preferences + pending tasks UI
- `frontend/src/pages/app/Documents.tsx` — background analysis upload,
  polling, status chips
- `README.md` — upgrade modules section
