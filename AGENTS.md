# AGENTS.md — PILAR

## Mission
Implement PILAR (Pendataan dan Informasi Lingkungan Antarwilayah) according to `PRD.md`. Read it before modifying code. User-confirmed requirements take precedence over proposed defaults. Document unresolved decisions in `docs/decisions.md`.

## Stack and repository
- Python 3.12+, FastAPI, SQLAlchemy 2, Pydantic 2, Alembic, PostgreSQL, psycopg 3.
- Vue 3, TypeScript, Vite, Pinia, Vue Router, PrimeVue. Use stable compatible versions and lockfiles.
- Suggested layout: `backend/app/{core,api,models,schemas,services,repositories}`, `backend/alembic`, `backend/tests`, `frontend/src/{api,components,features,router,stores,views}`, `frontend/tests`, `docs`, `seed`.
- Modular monolith. No microservices, Redis, Celery or Docker requirement unless approved. Provide `.env.example`, local setup and Ubuntu/Nginx deployment instructions.

## Implementation rules
- Enforce RBAC and territorial scope server-side on every protected resource. Deny by default.
- Use database transactions, FK/unique/check constraints, Alembic migrations and request-scoped sessions.
- Dynamic forms and rule engine must be metadata-driven. Never hardcode 60 questions into models or Vue components. Never use eval/exec for rules.
- `seed/questions.json` contains source data, not approved production metadata. Import as draft, preserve original definitions, no invented rules or actual RT data.
- Use immutable published instruments, submission snapshots and append-only approval events. Revisions restart validation from RW. No validator edits to RT answers.
- Enforce schedule in backend using Asia/Jakarta date interpretation and UTC timestamps; end-exclusive interval. Do not rely on client clock or cron.
- Distinguish zero, false, unanswered and N/A. Aggregate only permitted snapshots and expose coverage.
- Never commit secrets, tokens, production credentials or personal data. No destructive migration or production deployment without approval.
- UI in Indonesian, identifiers in English, mobile-first, accessible controls. Do not claim successful save until API confirms.

## Workflow
1. Inspect existing repo and PRD; preserve existing working code.
2. Create implementation plan and requirement traceability in `docs/implementation-plan.md`.
3. Work one roadmap phase at a time; implement migration, service, API, UI and tests.
4. Run relevant tests and lint/typecheck/build. Report actual results; never claim tests passed if not run.
5. Update README, API notes and decision log. Identify blockers and unresolved policy decisions.

## Testing
Use pytest with a separate PostgreSQL test database, Vitest and Playwright. Test cross-region access, deadlines, duplicate approval, stale versions, return/re-submit, immutable versions, zero vs null, aggregation coverage and import idempotency. Do not substitute SQLite for PostgreSQL integration tests.

## First task
Implement Phase 1 foundation only. Establish repo layout, dependency manifests, config, PostgreSQL connection, Alembic, health endpoints, Vue shell, README and CI. Provide exact run/test commands. Stop and report remaining work before moving to Phase 2.
