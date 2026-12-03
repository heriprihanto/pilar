# Rencana implementasi PILAR

Jenis aplikasi: software administrasi pemerintahan; modular monolith, antarmuka operasional berbahasa Indonesia.

## Acuan dan batas pekerjaan

Acuan: seluruh AGENTS.md, PRD.md v1.0 (2 Desember 2026), README awal, serta kedua file dalam seed/. Tambahan pengguna: autentikasi menggunakan Google Account. Requirement pengguna ini menggantikan mekanisme password lokal pada AUTH-01 dan bagian terkait AUTH-02/PRD §15. Tidak ada implementasi autentikasi pada Phase 1.

Phase 1 selesai dan pengguna telah mengizinkan Phase 2 (IAM Google dan wilayah, termasuk koneksi serta tabel database). Phase 2 selesai; Phase 3 dilanjutkan sesuai bagian berikut. Pelaksanaan Phase 2: migration skema IAM/wilayah/audit; verifikasi koneksi `.env`; Google OIDC dan sesi/CSRF/revocation; RBAC dengan scope; API akun/assignment/tree/import; UI; PostgreSQL integration dan regresi frontend; update kontrak serta laporan. Persetujuan UAT, kebijakan produksi, dan deployment produksi berada di luar pekerjaan ini.

## Pelaksanaan Phase 3 (diizinkan pengguna 3 Desember 2026)

Scope INS-01–INS-05: (1) tabel kategori/subkategori/satuan/bank/version/opsi/instrumen/rule/provenance; (2) permission CITY_ADMIN dan kepemilikan kota pada metadata; (3) import workbook utama/JSON sebagai draft dengan preview, checksum, identitas baris, error atomik/idempotent; (4) versi pertanyaan append-only dan snapshot instrumen; (5) interpreter whitelist typed dengan validasi referensi/depth/cycle; (6) API/UI master, bank, builder visual, preview/ujicoba, clone/publish; (7) PostgreSQL integration, Vitest/Playwright, migration/check dan dokumentasi. Phase 4+ tetap ditunda. Tidak ada periode/entri RT atau publikasi instrumen sumber otomatis.

Exit gate: source 60 baris tetap utuh, import ulang tidak menduplikasi, kandidat metadata belum reviewed tidak bisa publish, published instrument/versi/options dibekukan di DB, clone dapat diedit, akses lintas kota ditolak, rule invalid/kode bebas ditolak, preview membedakan nol/false/unanswered/N/A dan menunjukkan ERROR/WARNING/not_evaluated. Traceability aktual dan hasil akhir dicatat terpisah setelah pengujian.

## Analisis requirement

1. **Tujuan dan KPI (§1–2):** pendataan semester seluruh RT dengan validasi RW → Kelurahan → Kecamatan → BAPPERIDA; histori mendukung perencanaan. KPI-01/02 usulan ≥95% menggunakan denominator peserta yang dibekukan; KPI-03/04/05 menuntut validasi wajib, aktor/waktu/versi, dan konfigurasi tanpa deploy. Target tersebut bukan statistik aktual Tegal.
2. **Sumber (§3):** workbook memiliki enam sheet. Hanya `Semua Pertanyaan` (60 baris, tujuh kolom) diimpor; lima sheet lainnya merupakan duplikasi pengelompokan. JSON memuat tujuh atribut sumber tanpa tipe/rule resmi. Nomor sumber berulang antar kategori sehingga bukan kode pertanyaan global. Import Phase 3 harus menyimpan provenance/hash, menghasilkan draft, preview/error per baris, commit atomik dan idempotensi. Tidak melakukan seed produksi atau membuat data RT contoh.
3. **Identitas dan wilayah (§4):** Google membuktikan identitas, sedangkan akun aktif, permission dan assignment wilayah ditentukan server PILAR. Semua sembilan role pada PRD tetap relevan; SUPERADMIN tidak otomatis validator. Multiple assignment aktif harus didukung; akun nonaktif harus kehilangan sesi. Endpoint bisnis deny by default. Google Account tidak berarti akses otomatis untuk semua akun Google.
4. **Workflow (§5):** satu submission per peserta, draft parsial, validasi server sebelum submit, snapshot immutable per revisi, approval append-only menunjuk snapshot. Return beralasan kembali ke RT lalu RW; validator tidak mengedit jawaban. Transisi status, lock/version dan idempotency key berada dalam transaksi; koreksi setelah final belum diputuskan.
5. **Periode (§6):** unik tahun/semester; tanggal referensi terpisah dari jadwal. Instrumen published dan hierarki peserta dibekukan saat aktivasi. Interpretasi tanggal Asia/Jakarta; simpan UTC TIMESTAMPTZ dengan batas akhir eksklusif. Otorisasi memakai jam server, tidak bergantung cron/browser. CLOSED/final menolak mutasi; dispensasi eksplisit tidak melampaui scope/final.
6. **Metadata dan rule (§7–9):** bank pertanyaan/opsi/satuan/version dan instrumen snapshot menggerakkan form. Integer BIGINT, decimal NUMERIC/Decimal, teks, boolean, date dan JSONB untuk pilihan; tepat satu nilai typed. UNANSWERED/ANSWERED/NOT_APPLICABLE terpisah; nol/false valid. Rule JSONB memakai interpreter whitelist dengan batas kedalaman, validasi referensi/tipe/cycle; tidak memakai eval/exec. ERROR dan WARNING dengan penjelasan memiliki konsekuensi submit berbeda. Tidak mengubah contoh PJU menjadi rule resmi otomatis.
7. **Laporan (§10):** gunakan snapshot/periode/hierarki kompatibel, status resmi APPROVED_CITY/PUBLISHED, label eksplisit untuk data sementara. Coverage RT, denominator, filter, tanggal dan definisi wajib terlihat. Null/N/A bukan nol; persentase bukan rata-rata tanpa bobot. Ekspor dibatasi scope dan disanitasi terhadap formula injection.
8. **Arsitektur/model/API (§11–13):** satu FastAPI REST JSON dan PostgreSQL, SPA Vue melalui Nginx. SQLAlchemy sync dan endpoint DB sync, session per request, commit eksplisit di service. UUID/FK/unique/check/index, Alembic sebagai sumber skema; tidak membuat seluruh tabel domain pada foundation. API `/api/v1`, pagination maks 100, error terstruktur/request ID, conflict 409 dan allowed_actions dari server.
9. **UX (§14):** mobile-first RT/RW, admin desktop; semua copy Indonesia, keyboard/focus/label/kontras, loading/error/empty state. Draft bertahan antar kategori; sukses hanya sesudah API mengonfirmasi. Shell foundation hanya beranda/status layanan dan halaman tidak ditemukan, tanpa data atau tombol bisnis semu.
10. **Operasional/keamanan (§15–16):** HTTPS, Google OIDC diverifikasi backend, sesi PILAR singkat/rotation/revocation, cookie HttpOnly Secure SameSite dan CSRF ketika sesi diterapkan; CORS allowlist. Log terstruktur tanpa token/PII, request ID dan readiness. Backup terenkripsi, restore dan load test sebelum produksi. Kapasitas 2.000 RT/150 pertanyaan/10 tahun/200 sesi serta p95/RPO/RTO merupakan target usulan yang perlu disahkan.
11. **Delivery (§17–19):** satu phase per perubahan, migration/API/UI/test/docs di setiap phase; PostgreSQL nyata untuk integration/concurrency, Vitest dan Playwright. Fitur S ditunda. DoD produk keseluruhan termasuk security scope/UAT bukan DoD foundation.

## Batas modul dan dependency

Alur dependency runtime: `api → services → repositories → models`, dengan `schemas` sebagai kontrak dan `core` untuk config/session/logging. Router tidak memanggil commit bisnis. Service menentukan transaksi dan kebijakan; repository melakukan query parameterized. Pada Phase 1, hanya modul health memakai query baca; folder domain disiapkan tanpa CRUD.

| Modul kelak | Tanggung jawab | Dependency |
|---|---|---|
| identity/access | Google OIDC, akun, sesi, permission, assignment | core, wilayah |
| regions | tree, import, inaktivasi, histori | identity/access, audit |
| instruments | bank/version, draft import, rule/publish | identity/access, provenance, audit |
| periods | jadwal, aktivasi, snapshot peserta | regions, published instruments |
| submissions | typed answers, validasi, snapshot | periods, rule engine, scope |
| approvals | approve/return, dispensasi, event immutable | submissions, schedules, scope, audit |
| reporting | monitoring, agregasi, coverage, ekspor | participant/snapshot/status terotorisasi |

Dependency fase: **1 → 2 → 3 → 4 → 5 → 6 → 7**, lalu fitur lanjutan 8 sesudah kebijakan disetujui. Audit dasar diperkenalkan Phase 2, diperluas pada tiap service. Snapshot submit harus sudah ada pada Phase 4 sebelum workflow Phase 5.

Dependency paket: Python ≥3.12, FastAPI/Pydantic 2/settings, SQLAlchemy 2/psycopg 3, Alembic, Uvicorn; pytest/httpx/Ruff untuk quality. Node 22.13+ (LTS disarankan), Vue 3/Router/Pinia, TypeScript/Vite, PrimeVue 4/themes; Vitest/Vue Test Utils/jsdom/Playwright/ESLint. Versi resolusi konkret disimpan dalam `backend/uv.lock` dan `frontend/package-lock.json`; tidak memakai pre-release.

## Roadmap dan exit gate

| Phase | Migration & service/API | UI | Pengujian dan exit gate |
|---|---|---|---|
| **1 – foundation (sekarang)** | config env, PostgreSQL/session, revision baseline Alembic tanpa tabel bisnis, live/ready, error/request ID/logging | shell Vue/Router/Pinia/PrimeVue, status dari API, 404 | pytest unit+PostgreSQL, Alembic upgrade/check, lint, typecheck, Vitest, Playwright 360px, build, CI; README/setup/Nginx/runbook |
| 2 – IAM/wilayah | users/roles/permissions/assignments/sessions/regions/audit, Google OIDC, scope, import wilayah | login Google dan master akun/wilayah | akun nonaktif/revoke, OIDC state/nonce/PKCE/audience, lintas wilayah, tree constraint; AC-01/02/22 |
| 3 – instrumen | kategori/subkategori/unit/question/version/options/instrument/rules, provenance/import ledger | bank, import preview/error, builder, clone/publish | AC-06/07/12/13/15/21; idempotensi/atomic import, immutable publish, interpreter |
| 4 – periode/entri | periods/schedules/participants/submissions/answers/snapshots, jadwal server, draft/validate/submit | form metadata, progress, referensi historis | AC-03/04/05/14/17/23; batas waktu, N/A, stale version, snapshot submit |
| 5 – workflow | approval_events/comments/dispensations, row lock/idempotency/return, history | inbox, detail/catatan, dispensasi | AC-08/09/10/11/18/19 dan AC-17; concurrent PostgreSQL, return/resubmit |
| 6 – dashboard/laporan | query aggregate/coverage/export sesuai scope, publikasi | monitoring/drill-down/rekap/Excel/audit | AC-16/20; snapshot/status, formula injection, historical compatibility, KPI |
| 7 – hardening/UAT | staging migrations, backup/restore, security/load review | aksesibilitas/mobile penuh | AC-24, seluruh AC regresi, end-to-end RT → semua validator → publikasi → laporan, UAT per aktor |
| 8 – lanjutan (S) | lampiran/notifikasi/indikator/GIS/OPD sesudah persetujuan | sesuai kebijakan | negative authorization, MIME/size, compatibility, delivery |

## Matriks keterlacakan requirement fungsional

Matriks berikut mempertahankan fase pemilik. AUTH-01 (Google), AUTH-02, WIL-01, WIL-02 telah diimplementasikan pada Phase 2; AUD-01 baru bagian IAM/wilayah/sesi. Fitur fase 3+ masih direncanakan. Status pengujian aktual Phase 2 ada pada tabel tambahan di bawah; nama skenario bisnis fase berikut bukan klaim test sudah ada.

| ID | Prioritas/fase | Modul/kontrak | Skenario uji wajib / AC |
|---|---|---|---|
| AUTH-01 (Google override) | M/2 | OIDC login/callback, refresh/logout/me | Google identity valid/tidak valid, state/nonce/PKCE, logout, reuse rotation AC-22; ubah/reset password lokal tidak berlaku |
| AUTH-02 | M/2 | users/assignments, session revoke | CRUD, nonaktif memutus sesi, admin tak otomatis approve, beberapa assignment |
| WIL-01 | M/2 | regions/tree/import | CRUD tree dan import resmi, cross-scope AC-01/02 |
| WIL-02 | M/2 | constraints tree/inaktivasi | kode duplikat, parent level/cycle salah ditolak, histori tetap |
| INS-01 | M/3 | categories/subcategories/units/questions/options | CRUD metadata dan scope admin |
| INS-02 | M/3 | question_versions | definisi/provenance/tipe/unit/wajib/urutan/agregasi tersimpan |
| INS-03 | M/3 | instruments/rules/validate | rule builder/preview; AC-06/07/21, not_evaluated/cycle/depth |
| INS-04 | M/3 | clone/publish | AC-12, published immutable dan clone editable |
| INS-05 | M/3 | imports/questions preview/commit | AC-15, 60 draft, atomik, duplikasi/hash/provenance, baris gagal |
| INS-06 | S/8 | conditional/derived metadata | visibility dan dependency/compatibility |
| PER-01 | M/4 | periods/schedules | unique year/semester, reference vs jadwal, AC-03 |
| PER-02 | M/4,6 | activate/close/publish | freeze peserta/instrumen AC-14/17, alasan perpanjangan, coverage publikasi |
| PER-03 | M/5 | dispensations | scope/tahap/start/end/revoke/alasan AC-18/19 |
| ENT-01 | M/4 | submissions/form | render tipe dari schema, definisi/kategori AC-13/23 |
| ENT-02 | M/4 | answers draft/progress | AC-04/05, zero/false/null/N/A, denominator nol, historis bukan auto-confirm |
| ENT-03 | M/4,5 | validate/submit/lock/revision | AC-03/04/06/07/10/17, snapshot/row_version |
| ENT-04 | M/5 | history/comments | catatan koreksi dan snapshot lama utuh AC-10 |
| ENT-05 | S/8 | autosave/attachments | save failure tidak tampil sukses, upload MIME/size/otorisasi |
| VAL-01 | M/5 | submissions inbox/detail | filter/scope/stage dan detail, AC-02 |
| VAL-02 | M/5 | approve/return | AC-08/09/10/11, idempotency, validator tidak edit |
| VAL-03 | M/5,6 | snapshot/history/compatibility | histori versi kompatibel, actor/time/version AC-10 |
| DASH-01 | M/6 | monitoring/progress | denominator peserta/status tahap; KPI-01/02 |
| DASH-02 | M/6 | reports/aggregation | AC-16, SUM/MIN/MAX/AVG/COUNT/DISTRIBUTION/NONE, coverage dan scope |
| DASH-03 | M/6 | reports/export.xlsx | AC-20, filter/status/metadata/coverage dan formula injection |
| DASH-04 | S/8 | tren/PDF/GIS/derived | kompatibilitas historis, bobot/rasio eksplisit |
| AUD-01 | M/2–6 | audit_logs/events | actor/time/request/snapshot, append-only approval, tanpa password/token |
| NOT-01 | S/8 | notifikasi | scope deadline/return/approve, tanpa dependensi cron untuk izin |

## Matriks lintas requirement dan pengujian foundation

| ID internal / acuan PRD | Fase | Bukti/uji |
|---|---|---|
| FND-01 / §11,17 | 1 | layout modular, manifest+lock; import app, frontend build |
| FND-02 / §11,15 | 1 | config validasi PostgreSQL/allowlist/prefix, secret tidak dicetak; tests config |
| FND-03 / §12,15 | 1 | Alembic baseline pada DB kosong, check tanpa drift; tests integration migration |
| FND-04 / §13,15 | 1 | live tanpa DB, ready SELECT 1 200 atau 503 tanpa bocoran; unit dan PostgreSQL |
| FND-05 / §13,15 | 1 | request ID, structured error/log, CORS; test health/error/CORS |
| FND-06 / §14, AC-23 parsial | 1 | shell Indonesia, keyboard/route/error/loading, responsive 360px; Vitest/Playwright |
| FND-07 / §16–18 | 1 | workflow CI PostgreSQL dan frontend, README, API notes, runbook Ubuntu/Nginx |
| KPI-01/02 / §2 | 6–7 | monitoring peserta, submission/final ratio; target usulan belum UAT |
| KPI-03 / §2 | 3–5 | required/rules submit; AC-04/06/07 |
| KPI-04 / §2 | 4–5 | snapshot + actor/time/version, audit concurrency; AC-10/11 |
| KPI-05 / §2 | 3–4 | metadata tanpa deploy; AC-13 |
| NFR-SEC / §4,15 | 2–7 | negative authorization setiap endpoint, HTTPS/OIDC/CSRF/revoke/rate limit |
| NFR-DATA / §8–12 | 3–6 | typed constraint, Decimal, immutable history, unique/FK/check/index, AC-05/12/14/16 |
| NFR-TIME / §6 | 4–5 | start inclusive/end exclusive UTC/Jakarta, overlap/closed/dispensation AC-03/17/18/19 |
| NFR-PERF / §15 | 6–7 | set-based/pagination, load 200 sesi; p95 CRUD <500ms/dashboard <2s usulan |
| NFR-OPS / §15, AC-24 | 7 | backup terenkripsi dan restore staging, RPO/RTO/retensi dikonfirmasi |
| NFR-UAT / §18 | 7 | persetujuan perwakilan seluruh jenjang; semua AC-01–AC-24 |

## Matriks acceptance criteria dan KPI

Semua nama test bisnis berikut adalah rencana untuk fase pemilik; belum merupakan file test yang sudah dijalankan. Tidak ada AC produk yang dinyatakan selesai hanya karena kerangka pengujian tersedia.

| ID | Fase | Skenario/test yang harus diwujudkan |
|---|---|---|
| AC-01 | 2,4 | `test_rt_cannot_read_or_mutate_other_rt`: GET dan mutasi lintas RT ditolak |
| AC-02 | 2,5 | `test_rw_out_of_scope_cannot_approve`: status/event tidak berubah |
| AC-03 | 4 | `test_entry_start_and_end_boundaries`: sebelum start dan tepat end_exclusive ditolak |
| AC-04 | 4 | `test_partial_draft_save_but_submit_rejected`: draft boleh parsial |
| AC-05 | 4 | `test_zero_false_null_and_na_are_distinct`: typed answer/progres benar |
| AC-06 | 3,4 | `test_active_pju_comparison_blocks_submission`: 422 dan pesan field |
| AC-07 | 3,4 | `test_warning_requires_explanation`: submit menunggu penjelasan wajib |
| AC-08 | 5 | `test_approval_cannot_skip_stage`: kelurahan sebelum RW menghasilkan 409 |
| AC-09 | 5 | `test_return_requires_reason`: alasan kosong menghasilkan 422 |
| AC-10 | 5 | `test_return_resubmit_restarts_rw_and_preserves_history`: snapshot baru dan histori utuh |
| AC-11 | 5 | `test_concurrent_approval_has_one_effect`: dua koneksi PostgreSQL, hanya satu event/transisi |
| AC-12 | 3 | `test_published_instrument_is_immutable_but_clone_editable` |
| AC-13 | 3,4 | `test_admin_metadata_change_renders_without_deployment` |
| AC-14 | 4 | `test_region_changes_do_not_change_frozen_participants_or_history` |
| AC-15 | 3 | `test_source_import_creates_60_drafts_and_is_idempotent`: hash/row identity/atomic rollback |
| AC-16 | 6 | `test_aggregation_null_na_and_coverage`: 5+7+null+N/A = 12, coverage 2/4 |
| AC-17 | 4,5 | `test_closed_period_and_final_submission_reject_answer_mutations` |
| AC-18 | 5 | `test_dispensation_applies_only_to_assigned_rt_and_stage` |
| AC-19 | 5 | `test_expired_dispensation_rejects_mutations` |
| AC-20 | 6 | `test_village_export_restricts_scope_and_status` |
| AC-21 | 3 | `test_publish_rejects_invalid_references_and_executable_rules` |
| AC-22 | 2 | `test_refresh_reuse_revokes_family`: sesi PILAR setelah Google OIDC |
| AC-23 | 4,7 | `test_dynamic_form_usable_at_360px`: form lengkap tanpa overflow; shell saja diuji Phase 1 |
| AC-24 | 7 | `test_backup_restore_snapshot_consistency`: restore DB staging baru dan pemeriksaan isi |
| KPI-01 | 6,7 | `test_submission_ratio_uses_frozen_participants`; usulan ≥95% |
| KPI-02 | 6,7 | `test_final_approval_ratio_uses_frozen_participants`; usulan ≥95% |
| KPI-03 | 3–5 | `test_all_required_answers_valid_at_submit`; 100% hard rules lolos |
| KPI-04 | 4–5 | `test_every_approval_has_actor_time_and_snapshot_version`; 100% event lengkap |
| KPI-05 | 3–4 | `test_supported_metadata_changes_need_no_deploy`; semua tipe/operator yang didukung |

## Keputusan dan pemeriksaan sumber

Keputusan teknis serta kebijakan terbuka dicatat di [decisions.md](decisions.md). Pemeriksaan workbook/JSON dan checksum ada di [seed-review.md](seed-review.md). Perintah yang dapat dijalankan ada di README; hasil aktual dipisahkan di [phase-1-report.md](phase-1-report.md).


## Traceability aktual Phase 2

| Requirement | Implementasi | Bukti pengujian |
|---|---|---|
| AUTH-01 Google override | services/auth.py, api/auth.py, frontend auth/client/store/Login/Callback | test_iam.py: signature RSA valid/invalid/audience/expiry/issuer, state/nonce/PKCE/callback replay/cancel, refresh CSRF/origin/rotation/reuse/logout/concurrency |
| AUTH-02 | api/users.py, administration.py, user_assignments trigger, UsersView | create/patch/disable/revoke, assignment level, multiple assignments, last admin, bootstrap one-time, assignment revoke existing session |
| WIL-01 | api/regions.py, imports.py, region_import.py, RegionsView | scoped list/detail/tree, import preview/atomicity/idempotency/scope/formula/template; Playwright preview invalid tidak dapat commit |
| WIL-02 | model/migration constraints dan trigger | duplicate parent/code, invalid parent/cycle, inactive reference rejection, inactive history retained, DELETE tidak tersedia |
| AUD-01 parsial | audit service/API, append-only trigger, AuditView | perubahan akun/wilayah/sesi dicatat, DELETE audit ditolak; jawaban/approval menunggu fase pemilik |
| AC-01 parsial | akses RT ke wilayah RT lain | read 404, mutate 403 tanpa permission; submission resource belum tersedia sampai Phase 4 |
| AC-02 prasyarat | permission dan wilayah tidak dapat dicampur lintas assignment | negative scope tests; tindakan approve sendiri belum tersedia sampai Phase 5 |
| AC-22 | family reuse/revocation termasuk request bersamaan | test_refresh_rotation_and_reuse_revokes_family, test_concurrent_refresh_one_rotation_then_family_revoked |
| AC-23 parsial | shell/login/admin responsive | Playwright 360px; form dinamis penuh menunggu Phase 4 |

Database aplikasi PostgreSQL 14.24 telah dimigrasikan dengan head 0003_session_timestamps; bootstrap administrator awal sesuai email pengguna dilakukan terpisah dari seed. Tidak ada data RT nyata. [Laporan Phase 2](phase-2-report.md) membedakan test provider terisolasi dari Google login interaktif yang belum dilakukan agen. Phase 3 dilanjutkan atas permintaan pengguna; Phase 4+ tetap ditunda.


## Traceability aktual Phase 3

| ID | Implementasi | Pengujian aktual |
|---|---|---|
| INS-01 | categories/subcategories/units/questions API + MetadataView/QuestionsView | scope kota, master aktif, versi/opsi, permission CITY_ADMIN; test_instruments.py |
| INS-02 | QuestionMetadata, QuestionVersion/Option, MetadataEditor, source provenance | tipe/config/agregasi, definisi asli, unit snapshot, review flag; test_rules.py + frontend instrument-components |
| INS-03 | interpreter rules.py, RulesEditor/ConditionEditor/OperandEditor, validate endpoint | seluruh tujuh tipe rule/operator, mismatch/ref/depth/cycle, warning explanation, Decimal sum exact; test_rules.py + test_instruments.py + instruments.spec.ts |
| INS-04 | row_version/locks, clone/publish, DB parent/child guards, snapshot | published freeze, master/bank changes leave snapshot unchanged, clone editable, concurrent publish/clone, stale version; test_instruments.py |
| INS-05 | question_import.py, import ledger/provenance, preview/commit UI | workbook/JSON 60 draft, file+row idempotency, cross-format dedup, atomic rollback, immutable source; test_instruments.py + Playwright import |
| AC-06/07 | interpreter/preview menghormati rule yang dipasang admin | contoh perbandingan ERROR/WARNING dan penjelasan; submit operasional 422 menunggu Phase 4 |
| AC-12 | immutable published dan clone | test_question_versions_are_append_only_and_published_instrument_is_frozen; DB direct mutation guards |
| AC-13 parsial | schema-driven preview | frontend menambah pertanyaan dari schema tanpa deploy; form operasional RT menunggu Phase 4 |
| AC-15 | source draft import | dua format masing-masing 60 unik, ulang/lintas format tidak duplikat, original_json/provenance |
| AC-21 | publish configuration validation | referensi tidak ada, kode bebas, tipe salah, depth/cycle ditolak sebelum save/publish |
| AUD-01 metadata | audit before/after nama, rule, referensi versi/snapshot; append-only | audit dasar Phase 2 dipertahankan; approval/jawaban tetap Phase 4–5 |

Migration development head 9515b0298513 dan 60 source draft telah diterapkan dengan akun CITY_ADMIN yang ditetapkan eksplisit oleh pengguna. Tidak ada instrumen published atau periode/entri RT otomatis. Hasil akhir ada di [phase-3-report.md](phase-3-report.md).
