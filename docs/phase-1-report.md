# Laporan Phase 1 — Project Foundation

Tanggal: 2 Desember 2026, Asia/Jakarta. **Scope foundation selesai; berhenti sebelum Phase 2.** Ini bukan pernyataan bahwa PILAR siap produksi atau seluruh acceptance criteria bisnis terpenuhi.

## Hasil implementasi

- Layout modular monolith, manifest Python/Node dan lockfile, `.gitignore`, environment contoh backend/test/frontend.
- FastAPI factory dengan Pydantic settings, SQLAlchemy 2 sync/psycopg 3, session per request, rollback perubahan tanpa commit dan koneksi UTC dengan timeout.
- Alembic revision `0001_foundation` tanpa tabel domain. Tidak ada skema IAM/instrumen/submission atau data RT yang dibuat; Alembic mengelola version table.
- Health live/ready, error JSON terstruktur, request ID, log JSON dengan severity 5xx dan tanpa body/credential, CORS allowlist.
- Vue 3 + TypeScript + PrimeVue + Pinia + Router + Vite: beranda, status layanan, 404, retry/loading/error, skip link/keyboard/focus dan reduced motion.
- pytest dengan PostgreSQL test asli, Vitest dan Playwright; CI GitHub Actions untuk Python 3.12/3.14 dan frontend Node 22.
- Analisis seluruh bagian PRD, traceability seluruh ID fungsional/KPI/AC, dependency/roadmap, keputusan teknis, pemeriksaan sumber, API notes serta runbook Ubuntu/Nginx/systemd/backup.
- Requirement autentikasi Google Account sudah menggantikan password lokal dalam rencana/keputusan. Environment Google disiapkan sebagai reservasi; login nyata belum dibuat karena milik Phase 2.

## Hasil verifikasi aktual

Lingkungan lokal: Python 3.14.9 dan Python 3.12.16 terisolasi, PostgreSQL **18.6** sementara di `/tmp` (loopback port 55432), database khusus `pilar_test`, Node **26.13.0**, npm 12.2.2, Chrome lokal melalui Playwright 1.65.2. Tidak menggunakan SQLite. PostgreSQL 16/17, Node 22 di GitHub, Ubuntu/Nginx/systemd, produksi dan Google OAuth nyata belum diuji dalam sesi ini.

| Pemeriksaan | Hasil aktual |
|---|---|
| Seluruh 60 baris × 7 atribut workbook utama dibanding JSON | Cocok; lima sheet kategori mengulang data yang sama |
| `uv sync --frozen` | Berhasil; lockfile Python dibuat dan dapat dipasang |
| `ruff check .` | Lulus |
| `ruff format --check .` | Lulus, 22 file |
| `pytest` Python 3.14 + PostgreSQL | **29 passed**, 0 skipped, 1 warning dependency |
| `uv run --frozen --isolated --python 3.12 pytest` + PostgreSQL | **29 passed**, 0 skipped, 1 warning dependency |
| CLI Alembic `upgrade head` dan `check` | Berhasil, tidak ada upgrade baru/drift |
| Integration baseline upgrade berulang → check → downgrade baseline → upgrade | Lulus pada database test, tanpa tabel bisnis |
| `npm ci --offline` dari cache lockfile | Berhasil, 252 paket |
| `npm run lint` (ESLint 10) | Lulus |
| `npm run typecheck` | Lulus |
| `npm test` | **8 passed** dalam 3 file |
| `npm run build` | Lulus; bundle utama sekitar 312 kB / 77 kB gzip |
| `npm run test:e2e` dengan Chrome lokal | **6 passed**, desktop dan viewport 360×800 |
| Smoke browser tanpa mock: Vue → proxy Vite → HTTP FastAPI → PostgreSQL | Berhasil pada lebar 1440, 1024, 768, 390 dan 360px; tidak ada overflow horizontal atau page error |
| Inspeksi screenshot desktop dan mobile setelah animasi selesai | Teks terbaca, layout/kontrol tersedia, status berasal dari API nyata |

Skenario Playwright otomatis menggunakan mock API untuk state sukses/gagal/retry/loading serta menguji navigasi/reload/404/keyboard. Smoke browser tambahan di atas menggunakan API dan PostgreSQL nyata. Ini bukan alur RT → validator atau login Google.

Error yang diperbaiki selama pengerjaan: baris Python melewati batas lint, minimum engine Node setelah upgrade ESLint, dan opsi `path_separator=os` Alembic. ESLint lama diganti versi stabil yang masih didukung setelah registry memberi peringatan. Pembatasan socket sandbox membuat percobaan awal TestClient/PostgreSQL tidak berjalan; proses lama dihentikan dan pengujian berhasil dengan akses loopback yang disetujui. Tidak ada test gagal yang dibiarkan.

Satu warning yang masih ada: Starlette 1.10 menandai kompatibilitas TestClient dengan `httpx` sebagai deprecated dan merekomendasikan `httpx2`. Test tetap lulus; ini dependency development, bukan kegagalan endpoint/runtime. Migrasi test client dapat dievaluasi pada pembaruan dependency berikutnya. Playwright juga mengeluarkan warning environment `NO_COLOR`/`FORCE_COLOR`, tanpa kegagalan test.

## Batas dan pekerjaan tersisa

- Workflow CI telah ditulis tetapi belum dijalankan di GitHub. Workspace awal tidak memiliki metadata Git yang dapat digunakan; tidak ada commit/push/PR.
- Tidak ada deployment produksi, migrasi destruktif produksi, data pribadi/RT nyata, import metadata resmi, atau perubahan workbook/JSON sumber.
- Readiness menguji `SELECT 1`, tidak menjamin revision skema domain. Migration/check harus menjadi deployment gate.
- AC-01–AC-24 bisnis belum dinyatakan selesai; uji shell mobile hanya menutup bagian foundation dari AC-23. Restore AC-24 dan UAT belum dilakukan.
- Kebijakan Google Workspace vs Gmail, provisioning/allowlist dan konfigurasi Google Cloud (client/callback/secret) diperlukan sebelum integrasi Google nyata. Google Account hanya membuktikan identitas, bukan hak akses otomatis.
- Definisi sumber yang menyebut Bandung/program/tanggal spesifik harus ditinjau BAPPERIDA; tidak disesuaikan diam-diam.

Phase 2 berikutnya: skema akun/identitas Google/sesi/role/permission/assignment/wilayah/audit, OIDC backend, session rotation/revocation, deny-by-default RBAC dan territorial scope, master/import wilayah resmi, UI login/admin dan negative authorization tests. Fase ini **belum dimulai**. Seluruh keputusan terbuka ada di [decisions.md](decisions.md), roadmap dan matriks di [implementation-plan.md](implementation-plan.md); perintah setup/test di [README](../README.md).
