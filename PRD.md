# PILAR — Product Requirements Document

**Pendataan dan Informasi Lingkungan Antarwilayah**  
Pemerintah Kota Tegal — BAPPERIDA  
Versi 1.0 | 2 Desember 2026 | Draft spesifikasi implementasi

## 1. Tujuan dan konteks
PILAR menghimpun data kewilayahan seluruh RT Kota Tegal setiap semester, memvalidasinya melalui RW → Kelurahan → Kecamatan → BAPPERIDA, serta menyediakan rekapitulasi dan data historis untuk perencanaan pembangunan. Sistem menggantikan proses spreadsheet terpisah dengan instrumen terstandardisasi, kontrol akses wilayah dan audit trail.

### 1.1 Keputusan yang telah ditetapkan pengguna
- Nama PILAR: Pendataan dan Informasi Lingkungan Antarwilayah.
- Seluruh RT melakukan entri; RW, Kelurahan, Kecamatan dan BAPPERIDA memvalidasi secara berurutan.
- Pendataan semesteran dengan tanggal mulai dan selesai entri yang ditentukan administrator.
- BAPPERIDA mengelola kategori, subkategori, pertanyaan, definisi operasional, tipe jawaban dan aturan validasi tanpa programmer.
- Backend Python/FastAPI, database PostgreSQL, frontend VueJS.

### 1.2 Asumsi desain yang perlu dikonfirmasi
MVP menggunakan data agregat, bukan data individu atau rincian objek spasial. Validasi dilakukan per RT, koreksi dikembalikan langsung ke RT dan mengulang seluruh rantai persetujuan. Jadwal validator per jenjang, dispensasi terbatas, publikasi internal, versioning instrumen, dan akses OPD read-only merupakan rekomendasi desain. Jangan menganggap kebijakan ini sudah disahkan. Tidak ada integrasi Dukcapil, SIPD, SSO, AI, aplikasi native atau offline dalam MVP. Subdomain dan kapasitas infrastruktur belum ditetapkan.

## 2. Sasaran dan indikator keberhasilan
| ID | Indikator | Target usulan |
|---|---|---|
| KPI-01 | RT mengajukan / RT peserta | ≥95% per semester |
| KPI-02 | RT disetujui akhir / RT peserta | ≥95% |
| KPI-03 | Jawaban wajib valid saat pengajuan | 100% |
| KPI-04 | Persetujuan memiliki aktor, waktu, versi | 100% |
| KPI-05 | Perubahan instrumen tanpa deploy | 100% untuk tipe dan operator yang didukung |

## 3. Sumber data dan import awal
Workbook `Data_Entri_RT.xlsx`, sheet `Semua Pertanyaan`, memiliki 60 baris pertanyaan dan 7 kolom. Sheet kategori merupakan pengelompokan ulang; jangan mengimpor dua kali.

| Kategori | Jumlah |
|---|---:|
| Ekonomi | 5 |
| Perumahan dan Pemukiman | 29 |
| Sosial | 13 |
| Kependudukan | 9 |
| Komunitas | 4 |

Pemetaan kolom: Kategori → category; No. → source_number; Subkategori → subcategory; Pertanyaan → question_text; Definisi Operasional → operational_definition; Koordinasi Data → data_coordination; Halaman Sumber → source_page. Simpan teks asli dan provenance. File `seed/questions.json` merupakan ekstraksi sumber, bukan instrumen resmi. Semua pertanyaan diimpor sebagai draft; tipe integer nonnegatif dan SUM hanya default kandidat, wajib diperiksa. Definisi yang merujuk wilayah/program/tanggal sumber harus disesuaikan oleh BAPPERIDA, bukan diubah diam-diam. Import menyediakan preview, deteksi duplikasi, laporan baris gagal, transaksi atomik dan idempotensi berdasarkan hash file serta identitas baris. Kode pertanyaan permanen dibuat sekali dan tidak bergantung pada urutan tampilan.

## 4. Aktor dan otorisasi
| Role | Scope | Permission utama |
|---|---|---|
| SUPERADMIN | Sistem | Konfigurasi teknis dan akun; tidak otomatis berhak menyetujui data |
| CITY_ADMIN | Kota | Master wilayah, instrumen, periode, dispensasi, publikasi |
| CITY_VALIDATOR | Kota | Validasi akhir |
| DISTRICT_VALIDATOR | Kecamatan | Validasi RT dalam kecamatan penugasan |
| VILLAGE_VALIDATOR | Kelurahan | Validasi RT dalam kelurahan penugasan |
| RW_VALIDATOR | RW | Validasi RT dalam RW penugasan |
| RT_OPERATOR | RT | Entri, pengajuan, revisi RT sendiri |
| OPD_VIEWER | Scope yang ditugaskan | Baca data final sektoral (fase lanjutan) |
| LEADER_VIEWER | Scope yang ditugaskan | Dashboard read-only |

Gunakan RBAC + territorial scope. Pengguna dapat memiliki beberapa assignment aktif. Setiap request backend memeriksa permission, scope, status dan jadwal; jangan percaya role atau wilayah dari payload. Validator tidak mengedit jawaban. Akun nonaktif tidak dapat menggunakan sesi lama. Pisahkan admin dan validator sebagai permission berbeda.

## 5. Proses bisnis dan state machine
```mermaid
flowchart TD
 A[Admin membuat instrumen dan periode] --> B[RT mengisi draft]
 B --> C[Validasi otomatis dan submit]
 C --> D[RW]
 D --> E[Kelurahan]
 E --> F[Kecamatan]
 F --> G[BAPPERIDA]
 G --> H[Final terkunci]
 H --> I[Publikasi internal]
 D -->|Return| J[Revisi RT]
 E -->|Return| J
 F -->|Return| J
 G -->|Return| J
 J --> C
```

| Status awal | Aksi | Aktor | Status akhir |
|---|---|---|---|
| NOT_STARTED | save | RT | DRAFT |
| DRAFT / REVISION | submit | RT | SUBMITTED |
| SUBMITTED | approve | RW | APPROVED_RW |
| APPROVED_RW | approve | Kelurahan | APPROVED_KEL |
| APPROVED_KEL | approve | Kecamatan | APPROVED_KEC |
| APPROVED_KEC | approve | BAPPERIDA | APPROVED_CITY |
| SUBMITTED / APPROVED_RW / APPROVED_KEL / APPROVED_KEC | return | Validator yang sedang berwenang | REVISION |
| APPROVED_CITY | publish | CITY_ADMIN | PUBLISHED |

Aturan: satu header per RT per periode. Save draft boleh tidak lengkap, tetapi tipe/rentang yang diisi harus valid. Submit memerlukan semua hard rules lolos dan penjelasan warning yang diwajibkan. Setiap submit menghasilkan snapshot jawaban immutable dengan revision_no; persetujuan mengacu snapshot tersebut. Return wajib memiliki alasan dan dapat menunjuk pertanyaan. Revisi tidak menghapus persetujuan lama; persetujuan lama tidak berlaku untuk snapshot baru. Transisi menggunakan transaksi dan row lock/optimistic version untuk mencegah double approve. Final tidak dapat diedit; koreksi pascapublikasi memerlukan kebijakan khusus di luar MVP. Publikasi tidak berarti akses publik internet.

## 6. Periode dan jadwal
- Unik (year, semester), semester 1/2; referensi Jan–Jun atau Jul–Des. Tanggal referensi berbeda dari jadwal entri.
- Admin memilih instrumen published, membekukan daftar RT peserta dan hierarki wilayah pada aktivasi.
- Jadwal: ENTRY_RT, VALIDATE_RW, VALIDATE_VILLAGE, VALIDATE_DISTRICT, VALIDATE_CITY. Jadwal dapat overlap. Jadwal entri wajib; jadwal validasi per jenjang merupakan default desain usulan.
- Input tanggal lokal Asia/Jakarta; tanggal akhir inklusif sampai akhir hari. Simpan start_at dan end_exclusive_at sebagai TIMESTAMPTZ UTC; izin bila start_at <= now < end_exclusive_at. Gunakan jam server.
- Status administratif DRAFT, ACTIVE, CLOSED, PUBLISHED. Fase operasional SCHEDULED, OPEN, VALIDATION, EXPIRED dihitung dari jadwal; tidak bergantung cron untuk otorisasi.
- Setelah deadline, draft tetap tersimpan read-only. Revisi di luar jadwal memerlukan dispensasi yang eksplisit dan berbatas waktu. Dispensasi tidak mengabaikan scope atau status final.
- Admin dapat memperpanjang jadwal dengan alasan dan audit. Penutupan menolak mutasi seluruh peserta. Publikasi parsial, bila diizinkan, wajib menyatakan coverage; default hanya setelah semua peserta final atau pengecualian administratif terdokumentasi.

## 7. Functional requirements
Prioritas M = wajib MVP, S = fase berikutnya. Setiap ID harus dipetakan ke pengujian.

| ID | Prioritas | Requirement |
|---|---|---|
| AUTH-01 | M | Login, logout, ubah password, reset oleh admin, refresh token rotation |
| AUTH-02 | M | CRUD akun, aktivasi, assignment role/wilayah, revoke session |
| WIL-01 | M | CRUD tree kota/kecamatan/kelurahan/RW/RT dan import Excel |
| WIL-02 | M | Kode unik, validasi parent level, larangan cycle, nonaktif tanpa hapus histori |
| INS-01 | M | CRUD kategori/subkategori/bank pertanyaan/satuan/opsi |
| INS-02 | M | Definisi operasional, sumber, petunjuk, tipe, wajib, urutan, agregasi |
| INS-03 | M | Rule builder visual, preview dan uji aturan |
| INS-04 | M | Clone, versioning, publish instrumen immutable |
| INS-05 | M | Import workbook, preview dan laporan error |
| INS-06 | S | Conditional visibility dan indikator turunan |
| PER-01 | M | CRUD periode semester, instrumen, referensi dan jadwal |
| PER-02 | M | Aktivasi dan snapshot peserta, penutupan, audit perubahan jadwal |
| PER-03 | M | Dispensasi berbatas waktu per RT/tahapan, alasan dan pemberi izin |
| ENT-01 | M | Render formulir dinamis, navigasi kategori, definisi operasional |
| ENT-02 | M | Simpan draft, progres, nilai semester sebelumnya tanpa auto-confirm |
| ENT-03 | M | Validasi server, preview, submit, lock, revisi |
| ENT-04 | M | Riwayat data dan catatan koreksi |
| ENT-05 | S | Autosave, lampiran bukti dan foto |
| VAL-01 | M | Inbox validator, filter periode/wilayah/status, detail jawaban |
| VAL-02 | M | Approve/return berjenjang, catatan umum dan per pertanyaan |
| VAL-03 | M | Perbandingan historis kompatibel dan audit snapshot |
| DASH-01 | M | Monitoring peserta, progres entri dan validasi per jenjang |
| DASH-02 | M | Rekap per wilayah/pertanyaan, drill-down dan coverage |
| DASH-03 | M | Ekspor Excel sesuai scope, status dan periode |
| DASH-04 | S | Grafik tren, indikator turunan, PDF, peta tematik |
| AUD-01 | M | Audit aktivitas, perubahan konfigurasi, jawaban dan persetujuan |
| NOT-01 | S | Notifikasi internal deadline, return, approval |

## 8. Dynamic Form Engine
Frontend merender schema API, bukan daftar pertanyaan hardcoded. Bank pertanyaan memiliki kode stabil dan versi; instrumen mengikat versi pertanyaan serta snapshot kategori/subkategori, opsi, aturan dan satuan. Publish memvalidasi seluruh referensi, kompatibilitas tipe, duplikasi kode dan aturan. Instrumen published immutable; clone menghasilkan draft baru. Periode aktif tidak boleh mengganti instrumen.

| Tipe | Penyimpanan | Validasi |
|---|---|---|
| integer | BIGINT | Bilangan bulat, min/max |
| decimal, currency, percentage | NUMERIC | Presisi, min/max; percentage 0–100 |
| text, textarea | TEXT | Panjang maksimal |
| boolean | BOOLEAN | true/false eksplisit |
| single_choice, multiple_choice | JSONB | ID opsi yang sah; tanpa duplikasi |
| date | DATE | Format ISO dan rentang |
| file, image (S) | attachment reference | MIME, ukuran, otorisasi |

Jawaban memiliki answer_state: UNANSWERED, ANSWERED, NOT_APPLICABLE. Nol dan false merupakan jawaban valid, bukan kosong. N/A hanya jika metadata mengizinkan, dengan alasan bila diwajibkan. Satu nilai typed per jawaban. Gunakan Decimal backend dan string desimal pada JSON bila perlu menjaga presisi. Progres = jumlah pertanyaan wajib applicable yang terjawab valid / total wajib applicable. Jika denominator nol, tampilkan N/A.

Contoh schema:
```json
{"code":"EKO_001","answer_type":"integer","question_text":"Jumlah warung kelontong","required":true,"unit":"unit","config":{"min":0},"aggregation_type":"SUM","allow_na":false}
```

## 9. Validation Rule Engine
Administrator memilih tipe aturan, operand (pertanyaan atau konstanta), operator, pesan, severity. Simpan declarative JSONB; backend menggunakan whitelist interpreter tanpa eval/exec atau SQL bebas. Frontend menampilkan feedback, backend menjadi sumber kebenaran.

MVP: REQUIRED, MIN, MAX, RANGE, COMPARE, SUM_EQUAL, CONDITIONAL_REQUIRED. Operator EQ, NE, LT, LTE, GT, GTE, IN, AND, OR. Fase S: HISTORICAL_CHANGE, CONDITIONAL_VISIBLE, ATTACHMENT_REQUIRED. ERROR menghalangi submit; WARNING tidak menghalangi kecuali penjelasan wajib belum diisi. Operand kosong ditandai not_evaluated; required rule menangani kekosongan. Tolak referensi tidak ada, tipe tidak cocok, expression terlalu dalam, dan dependency cycle. Historical rule hanya membandingkan definisi kompatibel; baseline nol tidak dihitung sebagai persentase biasa.

```json
{"type":"COMPARE","left":{"question":"PJU_RUSAK"},"operator":"LTE","right":{"question":"PJU_TOTAL"},"severity":"ERROR","message":"PJU tidak berfungsi tidak boleh melebihi total PJU"}
```

Contoh aturan di atas harus diverifikasi terhadap instrumen resmi sebelum aktivasi. Uji rule builder dengan input contoh dan tampilkan hasil sebelum publish.

## 10. Agregasi dan analitik
Agregasi menggunakan snapshot RT pada periode dan hierarki peserta yang sama. Default laporan resmi hanya APPROVED_CITY/PUBLISHED; dashboard operasional dapat memfilter status lain dengan label sementara. Jangan mencampur data draft dengan data resmi. Null/N/A tidak dianggap nol. Tampilkan jumlah RT peserta, jumlah RT dengan jawaban valid, coverage dan tanggal data.

Metode MVP: SUM, MIN, MAX, AVG, COUNT, DISTRIBUTION, NONE. COUNT menghitung jawaban valid; count true memerlukan filter eksplisit. RATIO dan WEIGHTED_AVG fase berikutnya dengan pembilang/penyebut atau bobot terdefinisi. Persentase kota bukan rata-rata persentase RT tanpa bobot. SUM hanya untuk objek yang tidak tumpang tindih. Data historis hanya dibandingkan jika definisi, unit dan populasi kompatibel; simpan compatibility_key yang ditetapkan admin. Ekspor Excel menyertakan metadata periode, filter, coverage, definisi dan status; sanitasi formula injection.

## 11. Arsitektur teknis
Stack wajib: Python, FastAPI, PostgreSQL, Vue.js. Rekomendasi implementasi: Python 3.12+, SQLAlchemy 2, Pydantic 2, Alembic, psycopg 3; Vue 3 Composition API, TypeScript, Vite, Pinia, Vue Router, PrimeVue, ApexCharts; pytest, Vitest, Playwright; Nginx + Uvicorn pada Ubuntu Server. Gunakan versi stabil kompatibel dan lockfile. Modular monolith, REST JSON, satu database; tidak perlu Redis/Celery pada MVP. Pilih SQLAlchemy sync dengan request-scoped Session dan endpoint sync untuk operasi DB; jangan campur blocking DB dalam async handler. Nginx melayani SPA dan proxy `/api/v1/` ke backend. Konfigurasi base path melalui environment.

```mermaid
flowchart LR
 U[Browser RT dan validator] --> N[Nginx HTTPS]
 N --> V[Vue SPA]
 N --> A[FastAPI REST]
 A --> P[(PostgreSQL)]
 A --> L[Private attachment storage - fase S]
```

## 12. Model database
Gunakan UUID PK, FK, timestamptz, unique constraints, check constraints, index FK dan filter utama. Nama tabel berikut menjadi kontrak awal; Alembic adalah sumber skema. Semua tabel mutabel memiliki created_at/updated_at dan actor jika relevan. Jangan hard delete data yang sudah digunakan.

| Tabel | Kolom inti dan constraint |
|---|---|
| regions | id, parent_id FK self, level, code, name, active; unique parent/code; parent level valid |
| users | id, username unique, password_hash, display_name, active |
| roles / permissions | id, code unique, name |
| role_permissions | role_id, permission_id; composite PK |
| user_assignments | user_id, role_id, region_id, active; unique tuple |
| refresh_sessions | id, user_id, token_hash, family_id, expires_at, revoked_at |
| categories | id, code unique, name, active |
| subcategories | id, category_id, code, name, active; unique category/code |
| units | id, code unique, name |
| questions | id, code unique, active |
| question_versions | id, question_id, version, question_text, operational_definition, instructions, data_coordination, source_page, answer_type, unit_snapshot, required, allow_na, config JSONB, aggregation_type, compatibility_key; unique question/version |
| question_options | id, question_version_id, code, label, sort_order; unique version/code |
| instruments | id, code, version, name, status, published_at; unique code/version |
| instrument_questions | id, instrument_id, question_version_id, question_id, category_snapshot JSONB, subcategory_snapshot JSONB, sort_order; unique instrument/question_id |
| instrument_rules | id, instrument_id, code, rule_type, expression JSONB, severity, message, require_explanation; unique instrument/code |
| periods | id, year, semester, instrument_id, reference_start, reference_end, status; unique year/semester, check semester in (1,2) |
| period_schedules | id, period_id, stage, start_at, end_exclusive_at; unique period/stage, end > start |
| period_participants | id, period_id, rt_id, rw_id, village_id, district_id, region_labels JSONB; unique period/rt |
| dispensations | id, participant_id, stage, start_at, end_exclusive_at, reason, granted_by, revoked_at |
| submissions | id, participant_id unique, status, revision_no, row_version, current_snapshot_id |
| answers | id, submission_id, instrument_question_id, answer_state, value_integer, value_decimal, value_text, value_boolean, value_date, value_json, note; unique submission/question |
| submission_snapshots | id, submission_id, revision_no, submitted_by, submitted_at, answers_json JSONB, validation_json JSONB; unique submission/revision |
| approval_events | id, submission_id, snapshot_id, stage, action, actor_id, from_status, to_status, note, created_at |
| approval_comments | id, event_id, instrument_question_id nullable, comment |
| audit_logs | id, actor_id, action, entity_type, entity_id, before_json, after_json, request_id, created_at |
| attachments (S) | id, answer_id, storage_key, mime, size, checksum, uploaded_by |

Constraint tambahan: jawaban ANSWERED harus memiliki tepat satu kolom nilai yang sesuai tipe; UNANSWERED/N/A tidak memiliki nilai. Pastikan instrument_question berasal dari instrumen periode terkait melalui service dan FK komposit bila memungkinkan. Snapshot immutable; approval event menunjuk snapshot yang aktif saat aksi. Indeks submissions(status, participant_id), participants(period_id, district_id/village_id/rw_id), answers(instrument_question_id), approval_events(submission_id, created_at). Simpan snapshot kategori dan label wilayah untuk mencegah perubahan master merusak histori.

## 13. REST API contract
Prefix `/api/v1`. JSON, pagination `page`, `page_size` (maks 100), filter eksplisit. HTTP 401 unauthenticated, 403 forbidden, 404 resource tidak ditemukan/di luar scope sesuai kebijakan, 409 konflik status/version, 422 input/rule invalid, 429 rate limit. Error terstruktur `{"code":"VALIDATION_FAILED","message":"...","details":[{"question_code":"...","rule_code":"..."}],"request_id":"..."}`.

| Method | Endpoint | Fungsi |
|---|---|---|
| POST | /auth/login, /auth/refresh, /auth/logout | Sesi |
| GET | /auth/me | Profil, assignment, permission |
| POST | /auth/change-password | Ubah password |
| GET/POST/PATCH | /users, /users/{id} | Pengguna |
| GET/POST/PATCH | /regions, /regions/{id} | Wilayah |
| GET | /regions/tree | Tree sesuai scope |
| GET/POST/PATCH | /categories, /subcategories, /units, /questions | Master |
| POST | /questions/{id}/versions | Versi pertanyaan |
| POST | /imports/questions/preview | Preview workbook |
| POST | /imports/questions/commit | Commit preview |
| GET/POST/PATCH | /instruments, /instruments/{id} | Instrumen draft |
| POST | /instruments/{id}/clone | Clone |
| PUT | /instruments/{id}/questions | Susunan pertanyaan |
| PUT | /instruments/{id}/rules | Konfigurasi aturan |
| POST | /instruments/{id}/validate | Uji konfigurasi |
| POST | /instruments/{id}/publish | Freeze instrumen |
| GET/POST/PATCH | /periods, /periods/{id} | Periode |
| PUT | /periods/{id}/schedules | Jadwal |
| POST | /periods/{id}/activate | Snapshot peserta |
| POST | /periods/{id}/close | Penutupan |
| POST | /periods/{id}/publish | Publikasi internal |
| POST | /periods/{id}/dispensations | Dispensasi |
| GET | /submissions | Daftar sesuai scope |
| GET | /submissions/{id} | Detail, status, allowed_actions |
| GET | /submissions/{id}/form | Schema dan jawaban |
| PUT | /submissions/{id}/answers | Batch save draft |
| POST | /submissions/{id}/validate | Evaluasi aturan |
| POST | /submissions/{id}/submit | Snapshot dan pengajuan |
| POST | /submissions/{id}/approve | Persetujuan tahap aktif |
| POST | /submissions/{id}/return | Koreksi |
| GET | /submissions/{id}/history | Snapshot dan audit |
| GET | /monitoring/progress | Progres |
| GET | /reports/aggregation | Rekap |
| GET | /reports/export.xlsx | Excel |
| GET | /audit-logs | Audit sesuai permission |
| GET | /health/live, /health/ready | Health checks |

Detail endpoint master memakai resource ID pada PATCH. Gunakan row_version pada setiap mutasi submission; stale version menghasilkan 409. Idempotency key untuk submit/approve/return; retry tidak membuat event ganda. Scope dihitung dari assignment server. OpenAPI otomatis menjadi kontrak frontend.

## 14. UI/UX dan navigasi
Mobile-first untuk RT/RW; desktop untuk admin. Bahasa Indonesia, format tanggal lokal, label jelas, navigasi kategori, status dan deadline selalu terlihat. Form harus mempertahankan draft ketika berpindah kategori, menampilkan loading/error/empty state dan konfirmasi sebelum submit/return. Jangan tampilkan sukses sebelum server mengonfirmasi.

| Halaman | Route usulan | Isi |
|---|---|---|
| Login | /login | Kredensial |
| Dashboard | /dashboard | Periode aktif, progres, tugas |
| Entri RT | /pendataan/:id | Kategori, field dinamis, nilai lalu, save/submit |
| Riwayat | /riwayat | Periode dan snapshot |
| Inbox validasi | /validasi | Filter, antrean |
| Detail validasi | /validasi/:id | Jawaban, warning, catatan, approve/return |
| Master wilayah | /admin/wilayah | Tree dan import |
| Pengguna | /admin/pengguna | Role dan scope |
| Bank pertanyaan | /admin/pertanyaan | Metadata dan versi |
| Form builder | /admin/instrumen/:id | Susunan, preview, rule builder |
| Periode | /admin/periode | Jadwal, aktivasi, dispensasi |
| Monitoring | /monitoring | Funnel dan drill-down |
| Rekap | /laporan | Filter, coverage, ekspor |
| Audit | /admin/audit | Riwayat tindakan |

Gunakan keyboard navigation, label input, kontras WCAG AA sebagai target, pesan kesalahan dekat field. Hindari tabel horizontal besar pada smartphone.

## 15. Non-functional requirements dan keamanan
- Target usulan kapasitas uji: 2.000 RT, 150 pertanyaan, 10 tahun, 200 concurrent sessions; bukan angka aktual Kota Tegal. Uji beban sebelum produksi.
- Target p95 API CRUD < 500 ms, dashboard < 2 detik pada beban uji; ekspor besar dapat streaming atau job fase lanjut. Pagination dan query set-based, hindari N+1.
- HTTPS, Argon2id password hash, access JWT singkat (usulan 15 menit), refresh token rotation dalam cookie HttpOnly Secure SameSite, access token in-memory, CSRF protection untuk endpoint cookie, CORS allowlist. Rate limit login, generic login error, revoke session saat reset password.
- Semua query parameterized; validasi upload dan ukuran; tidak ada executable rule; audit tidak menyimpan password/token. Batasi akses log dan data sosial sensitif; agregat kecil dapat mengungkap individu, publikasi eksternal memerlukan kebijakan terpisah.
- Backup PostgreSQL harian terenkripsi, uji restore berkala; target usulan RPO 24 jam/RTO 4 jam. Retensi sesuai kebijakan pemerintah daerah, belum ditetapkan.
- Structured logging, request ID, readiness check, monitoring error dan disk. Secret melalui environment; jangan commit .env.
- Migrasi Alembic diuji pada staging, backup sebelum migrasi produksi; tidak menggunakan create_all sebagai deployment migration.

## 16. Acceptance criteria dan test plan
| ID | Skenario | Hasil yang diharapkan |
|---|---|---|
| AC-01 | RT A membaca/mengubah RT B | Ditolak backend |
| AC-02 | RW di luar scope approve | Ditolak tanpa perubahan |
| AC-03 | Save sebelum start atau tepat end_exclusive | Ditolak; batas waktu konsisten |
| AC-04 | Draft belum lengkap | Save berhasil; submit ditolak |
| AC-05 | Nilai 0 dan false | Dianggap jawaban sah |
| AC-06 | PJU rusak > total pada rule aktif | Submit 422 dengan pesan field |
| AC-07 | Warning dengan penjelasan wajib kosong | Submit ditolak sampai penjelasan ada |
| AC-08 | Kelurahan approve sebelum RW | 409, status tidak berubah |
| AC-09 | Return tanpa alasan | 422 |
| AC-10 | Return dari kecamatan, RT revisi dan submit | Snapshot baru, kembali ke RW; histori lama utuh |
| AC-11 | Dua approve simultan | Satu transisi/event sah, lainnya konflik/idempotent |
| AC-12 | Edit instrumen published | Ditolak; clone bisa diedit |
| AC-13 | Tambah pertanyaan lewat admin | Form baru tampil tanpa deploy |
| AC-14 | Ubah master wilayah setelah periode aktif | Histori dan coverage periode lama tetap |
| AC-15 | Import workbook sumber | 60 draft unik; pengulangan tidak menduplikasi |
| AC-16 | Agregasi 5, 7, null, N/A | SUM 12, coverage 2/4 |
| AC-17 | Periode CLOSED atau data final | Semua mutasi jawaban ditolak |
| AC-18 | Dispensasi aktif untuk RT A | Hanya RT A dan tahap yang ditentukan dapat akses sesuai status |
| AC-19 | Dispensasi kedaluwarsa | Mutasi kembali ditolak |
| AC-20 | Ekspor oleh kelurahan | Hanya wilayah dan status yang diizinkan |
| AC-21 | Rule referensi tidak valid atau kode bebas | Publish ditolak |
| AC-22 | Refresh token dipakai ulang | Token family dicabut |
| AC-23 | Form pada viewport 360px | Dapat diisi tanpa scroll horizontal utama |
| AC-24 | Backup dipulihkan pada staging | Data dan snapshot dapat dibaca konsisten |

Unit test rule engine, state machine, aggregation; integration test dengan PostgreSQL asli untuk constraint, transaction dan concurrency; E2E login RT → submit → seluruh validator → publikasi → laporan. Uji negatif otorisasi pada setiap endpoint. CI menjalankan lint, typecheck, migration smoke test, unit/integration dan build frontend.

## 17. Roadmap implementasi
1. Foundation: repository, environment, PostgreSQL, Alembic, health checks, CI, Vue shell.
2. IAM dan wilayah: akun, RBAC, scope, tree, import master, security tests.
3. Instrumen: bank pertanyaan, import sumber, versioning, rule builder dan preview.
4. Periode dan entri: jadwal, peserta, form renderer, typed answers, draft, submit.
5. Workflow: inbox, approve/return, snapshot, dispensasi, audit, concurrency tests.
6. Dashboard dan laporan: coverage, agregasi, drill-down, Excel.
7. Hardening dan UAT: security review, load test, backup restore, mobile UX, deployment.
8. Fase lanjutan: notifikasi, lampiran, indikator turunan, GIS, data objek setelah persetujuan.

Setiap fase harus memiliki migration, API contract, UI, test dan dokumentasi yang dapat dijalankan. Jangan mengerjakan semua fase dalam satu perubahan besar.

## 18. Definition of Done
Requirement dan acceptance criteria terpenuhi; tidak ada hardcoded data produksi; migration dapat dijalankan dari database kosong; lint/typecheck/test/build lulus; akses lintas wilayah ditolak; dokumentasi setup dan deployment tersedia; UAT oleh perwakilan RT, RW, kelurahan, kecamatan, BAPPERIDA selesai sebelum produksi.

## 19. Keputusan terbuka sebelum produksi
Granularitas data objek; sumber master wilayah resmi dan jumlah RT aktual; definisi operasional final dan aturan agregasi; kebijakan jadwal validator dan dispensasi; prosedur koreksi setelah final; publikasi parsial; retensi data dan akses OPD; target kapasitas server; SSO dan subdomain. Gunakan asumsi MVP di atas untuk prototipe, tetapi jangan mengaktifkan kebijakan produksi tanpa konfirmasi BAPPERIDA.
