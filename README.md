# PILAR

Pendataan dan Informasi Lingkungan Antarwilayah — Pemerintah Kota Tegal, BAPPERIDA.

**Status: Phase 3 — Metadata, instrumen dan aturan.** Tersedia IAM Google/wilayah, master kategori/subkategori/satuan, bank pertanyaan/version/opsi, import draft workbook/JSON dengan provenance, instrumen/clone/publish immutable, rule builder visual dan preview. Database development sudah dimigrasikan dan 60 pertanyaan sumber sudah diimpor sebagai kandidat **belum ditinjau**. Tidak ada instrumen published otomatis. Periode, entri RT, submission/approval dan laporan menunggu Phase 4+.

## Dokumen

- [PRD](PRD.md) dan [aturan implementasi](AGENTS.md).
- [Rencana, dependency, dan requirement traceability matrix](docs/implementation-plan.md).
- [Keputusan teknis dan kebijakan terbuka](docs/decisions.md).
- [Pemeriksaan sumber seed](docs/seed-review.md), [kontrak API](docs/api.md).
- [Deployment Ubuntu/Nginx](docs/deployment.md), [laporan Phase 3](docs/phase-3-report.md), [riwayat Phase 2](docs/phase-2-report.md), [skema database](docs/database.md) dan [riwayat Phase 1](docs/phase-1-report.md).

## Stack dan struktur

Python ≥3.12, FastAPI, SQLAlchemy 2 sync, psycopg 3, Pydantic 2, Alembic, PostgreSQL; Vue 3, TypeScript, Vite, Pinia, Vue Router dan PrimeVue. Modular monolith, satu API dan database; Nginx melayani SPA dan proxy API. [SQLAlchemy mendukung psycopg sync](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html#psycopg); konfigurasi tema mengikuti [PrimeVue Vite](https://primevue.org/vite/).

```text
backend/
  app/{core,api,models,schemas,services,repositories}
  alembic/versions/           # baseline + IAM/wilayah + metadata/instrumen/provenance
  tests/                     # pytest unit + PostgreSQL integration
  pyproject.toml, uv.lock
frontend/
  src/{api,components,features,router,stores,views}
  tests/{unit,e2e}            # Vitest + Playwright
  package.json, package-lock.json
docs/                        # rencana, keputusan, API, deployment, hasil
seed/                        # workbook + ekstraksi JSON asli; tidak otomatis diimpor
.github/workflows/ci.yml
```

Dependency mengikuti arah `api → services → repositories → models`. `core` menyediakan infrastructure, `schemas` menyediakan kontrak. Commit transaksi bisnis dilakukan eksplisit di service; session ditutup dan perubahan yang belum di-commit di-rollback pada akhir request. Health tidak melakukan perubahan data. Tidak ada `create_all` pada startup atau deployment.

## Prasyarat lokal

- Python 3.12 atau lebih baru dan [uv](https://docs.astral.sh/uv/getting-started/installation/).
- Node.js **22.13+** (Node 22 LTS disarankan), npm. [Vite](https://vite.dev/guide/) memerlukan runtime Node modern; minimum proyek juga memperhitungkan ESLint.
- PostgreSQL 14+ kompatibel; server development saat ini 14.24 dan integration test 18.6. CLI `psql`, `createdb` dan role/database lokal. CI menargetkan PostgreSQL 14 dan 18.
- Chromium untuk E2E; Playwright dapat mengunduhnya. Docker tidak diperlukan untuk setup lokal.

Perintah di bawah dimulai dari root repository kecuali dinyatakan lain.

### 1. Database dan environment

Contoh Ubuntu dengan PostgreSQL yang sudah terpasang:

```bash
sudo -u postgres createuser --pwprompt pilar
sudo -u postgres createdb --owner=pilar pilar
sudo -u postgres createdb --owner=pilar pilar_test
cp .env.example .env
cp .env.test.example .env.test
cp frontend/.env.example frontend/.env
```

Edit `.env` dan `.env.test`: gunakan host/port/role serta password lokal melalui URL `postgresql+psycopg://pilar:<password-yang-di-percent-encode>@localhost:5432/pilar` dan database `pilar_test` untuk test. Placeholder bukan kredensial siap pakai. Jika peer/socket lokal sudah dikonfigurasi, gunakan URL tanpa password yang sesuai. `pilar_test` harus terpisah dari `pilar`; test menolak nama DB tanpa akhiran `_test` atau nama yang sama dengan DB aplikasi. Jangan arahkan pengujian ke database berisi data penting.

Backend membaca `.env` root melalui path absolut; environment proses menimpa file. `DATABASE_URL` wajib dan hanya menerima `postgresql+psycopg`. `CORS_ORIGINS` berupa JSON array origin eksplisit, default kosong. Untuk login, isi Google client ID/secret/redirect URI, `FRONTEND_URL` dan `SESSION_SIGNING_KEY` minimal 32 karakter acak. Health tetap dapat dijalankan tanpa konfigurasi auth lengkap. Generate key lokal dengan `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`, lalu simpan hanya ke `.env`. Jangan mengganti key yang valid tanpa alasan operasional. Nilai `VITE_*` selalu publik: jangan memasukkan password/token/client secret di frontend.

### 2. Backend dan migration

```bash
cd backend
uv sync --frozen --python 3.12
uv run alembic upgrade head
uv run alembic current
uv run alembic check
uv run uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000 --no-access-log
```

Head `9515b0298513` menambahkan tabel metadata, instrumen/rule dan provenance pada skema Phase 2. Lihat [skema database](docs/database.md). Import sumber hanya draft; tidak ada instrumen resmi, data RT atau jawaban yang dihasilkan otomatis. Autogenerate mendatang harus direview; jangan menggunakan downgrade/migrasi destruktif pada produksi tanpa persetujuan. Migrasi dijalankan sebagai langkah terpisah, bukan otomatis ketika web server startup.

Pada terminal lain:

```bash
curl --fail http://127.0.0.1:8000/api/v1/health/live
curl --fail http://127.0.0.1:8000/api/v1/health/ready
```

`live` tetap 200 saat DB mati; `ready` memberi 503 jika tidak dapat melakukan `SELECT 1`. Readiness tidak membuktikan seluruh skema domain terpasang: jalankan migrasi/check sebelum menerima traffic. Dokumentasi OpenAPI development: `http://127.0.0.1:8000/api/v1/docs`; dinonaktifkan pada `APP_ENV=production`.

### 3. Frontend

Mulai terminal baru dari root:

```bash
cd frontend
npm ci
npm run dev
```

Buka `http://localhost:5173` untuk login Google agar host cookie konsisten dengan callback default `http://localhost:8000/api/v1/auth/google/callback`. Gunakan host yang sama secara konsisten, jangan mencampur localhost dan 127.0.0.1 pada alur login. Vite meneruskan `/api/v1` ke `API_PROXY_TARGET=http://127.0.0.1:8000`. Shell menampilkan state loading, sukses berdasarkan respons API, atau gagal dengan tombol coba lagi; tidak membuat angka progres atau data RT contoh. Route `/status` dan 404 tersedia. Navigasi dan tombol dapat digunakan dengan keyboard; dukungan reduced-motion tersedia.

`API_PREFIX` backend dan `VITE_API_BASE_URL` frontend harus konsisten; default `/api/v1`. `VITE_BASE_PATH` mengatur base SPA saat build dan Vue Router (default `/`). Contoh Nginx memakai default; sesuaikan lokasi proxy/SPA jika base diubah. Environment Vite diikat saat build, sehingga perubahan memerlukan rebuild. CORS memakai allowlist dengan credentials. Cookie auth terlindungi CSRF dan Origin; gunakan deployment same-origin Nginx. Jika SPA berada di subpath, sesuaikan juga `FRONTEND_URL` agar callback kembali ke subpath itu.

## Perintah quality dan test

Dari root, ekspor environment test lokal (file ini hanya berisi assignment shell):

```bash
set -a
. ./.env.test
set +a
cd backend
uv run ruff check .
uv run ruff format --check .
uv run pytest -m 'not integration'
uv run pytest -m integration
uv run pytest
```

Tanpa `TEST_DATABASE_URL`, test yang membutuhkan PostgreSQL akan **skip**, bukan dianggap integration lulus. CI selalu mengatur DB test. Test mencakup config, secret redaction, error envelope, CORS, request ID, prefix, live tanpa DB, ready 503, PostgreSQL nyata, baseline upgrade berulang/check/downgrade baseline/upgrade, serta session rollback. Test migration dapat melakukan downgrade penuh pada database test khusus: jangan arahkan ke DB aplikasi/berisi data penting. Suite juga menguji Google JWT/state/nonce/PKCE, CSRF, refresh reuse/concurrency, revoke, cross-region, hierarchy, last admin, audit immutable dan import atomik/idempotent.

Migration smoke test hanya pada DB test, setelah `TEST_DATABASE_URL` diekspor:

```bash
cd backend
DATABASE_URL="$TEST_DATABASE_URL" uv run alembic upgrade head
DATABASE_URL="$TEST_DATABASE_URL" uv run alembic check
```

Perintah frontend dari root:

```bash
cd frontend
npm run lint
npm run typecheck
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

Pada Ubuntu CI, instal browser beserta library sistem menggunakan `npx playwright install --with-deps chromium`. E2E otomatis menjalankan server Vite pada port 5173 dan menguji desktop serta 360×800. API di-mock untuk skenario sukses/gagal/loading yang deterministik; backend/PostgreSQL diuji terpisah. Ini belum E2E bisnis/login Google. Untuk Chrome lokal yang sudah terpasang, dapat gunakan `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/path/to/chrome npm run test:e2e`.

CI menjalankan frozen install, Ruff, pytest dengan PostgreSQL terpisah (Python 3.12 dan 3.14), migration smoke, ESLint/typecheck/Vitest/build/Playwright. File workflow tersedia; status GitHub Actions hanya dapat dinilai setelah dijalankan di repository GitHub. Workspace awal ini tidak memiliki metadata Git yang bisa digunakan, sehingga belum ada commit/push/PR.

## Batas fase dan langkah berikutnya

Berhenti pada Phase 3. Phase 4 berikutnya mencakup periode/jadwal, snapshot peserta dan instrumen, render form operasional, typed answers, draft/submit dan snapshot pengajuan. Tidak ada role otomatis dari domain email; akun harus diprovisikan. Login Google interaktif, sumber master wilayah resmi dan kebijakan produksi masih perlu diverifikasi bersama pengguna. Daftar lengkap ada dalam rencana dan keputusan.


## Login Google dan administrator awal

Pada Google Cloud Console, gunakan OAuth Client tipe **Web application**; Authorized redirect URI harus persis sama dengan `GOOGLE_REDIRECT_URI` (default `http://localhost:8000/api/v1/auth/google/callback`). Untuk consent screen Testing, tambahkan akun pengujian yang diizinkan. Jangan memakai URL callback proyek lain.

1. Pastikan `.env` berisi `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `SESSION_SIGNING_KEY`, `GOOGLE_REDIRECT_URI`, `FRONTEND_URL=http://localhost:5173` dan CORS origin `http://localhost:5173`.
2. Jalankan backend di port 8000 dan frontend di port 5173 dengan perintah di atas.
3. Buka `http://localhost:5173/login`, pilih **Masuk dengan Google**, gunakan akun yang sudah didaftarkan.
4. Akun administrator awal yang diberikan pengguna sudah diprovisikan pada database development ini. Pada database baru, gunakan [perintah bootstrap sekali pakai](docs/database.md). Tidak ada password administrator bawaan.
5. Buka **Wilayah** untuk menambahkan/import sumber wilayah resmi; buka **Pengguna** untuk mendaftarkan email dan memberikan role/wilayah. Administrator sistem tidak otomatis validator.

First-link hanya Gmail atau Google Workspace verified yang sudah terdaftar. Akun nonaktif ditolak, penugasan dimuat dari server pada setiap request. Logout/revoke/reuse refresh mencabut family; access token disimpan hanya di memory, bukan localStorage. Refresh bersamaan memakai token yang sama diperlakukan sebagai reuse, sehingga browser lintas tab dapat perlu login kembali jika refresh bertabrakan.

Template Excel tersedia melalui halaman Wilayah. Sheet `Wilayah` memakai kolom tepat `level`, `code`, `name`, `parent_path`; level API `CITY`, `DISTRICT`, `VILLAGE`, `RW`, `RT`. `parent_path` berisi urutan kode induk dari kota dipisahkan `/`, bukan nama. Baris induk boleh di bagian lain file karena resolver mencari parent bertahap. Preview tidak menulis data; commit menolak seluruh file jika ada error. Import ulang baris identik tidak menggandakan wilayah; perubahan definisi kode yang sudah ada harus dilakukan melalui edit, bukan ditimpa diam-diam.


## Menggunakan Phase 3

1. Masuk sebagai akun CITY_ADMIN yang ditentukan pengguna. Penugasan sudah diberikan pada kota yang tersedia. SUPERADMIN sistem tidak otomatis memiliki akses instrumen; tidak ada tambahan hak validator.
2. Bila Google Cloud consent screen masih Testing, pemilik Cloud harus mengizinkan akun CITY_ADMIN pada daftar test users. Login Google interaktif tetap perlu dicoba pengguna.
3. Buka **Pertanyaan** (`/admin/pertanyaan`). Enam puluh sumber sudah menjadi kandidat draft pada development. Tinjau definisi/tipe/agregasi (termasuk rujukan Bandung/program/tanggal), lalu **Simpan versi baru** dengan konfirmasi review bila sudah benar. Definisi sumber asli dan versi lama tetap tersedia.
4. Gunakan **Master metadata** (`/admin/metadata`) untuk kategori/subkategori/satuan dan **Instrumen** (`/admin/instrumen`) untuk membuat draft. Pilih versi pertanyaan yang telah ditinjau, atur urutan dan simpan susunan.
5. Tambahkan aturan lewat kontrol visual: tipe, operand pertanyaan/konstanta, operator, pesan, severity dan penjelasan wajib. Tidak ada editor kode yang dieksekusi. Hapus referensi rule terlebih dahulu bila akan menghapus pertanyaannya dari susunan.
6. Gunakan **Uji contoh jawaban**. Preview membedakan belum dijawab, nol, false dan N/A; contoh tidak masuk data RT. Perubahan belum disimpan menonaktifkan uji/publish sampai API mengonfirmasi simpan.
7. Periksa hasil konfigurasi, konfirmasikan review dan **Publish dan kunci instrumen**. Published tidak dapat diubah; gunakan **Clone menjadi draft** untuk versi berikutnya. Publish belum mengaktifkan periode dan bukan publikasi internet.

Import tambahan mendukung `Data_Entri_RT.xlsx` (hanya sheet Semua Pertanyaan) atau `questions.json`, maksimal 2 MB/5.000 baris. Preview menampilkan error/baris/kandidat; commit atomik memakai file hash. Import ulang workbook atau JSON yang sama/ekuivalen tidak menggandakan pertanyaan. Perubahan isi pada identitas sumber yang sama ditolak agar tidak menimpa bank secara diam-diam. File di `seed/` tetap sumber asli, bukan metadata resmi.

API Phase 3 dan format JSON rule dijelaskan pada [docs/api.md](docs/api.md). Detail hasil dan batas verifikasi ada di [laporan Phase 3](docs/phase-3-report.md). `backend/start.sh` buatan pengguna tetap dipertahankan; perintah startup di atas tetap dapat dipakai.
