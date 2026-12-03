# Database PILAR — Phase 3

Alembic adalah sumber skema. Head saat ini: `9515b0298513`; revision Phase 2: `0003_session_timestamps`; urutan migration `0001_foundation` → `4b20306f9079` → `0003_session_timestamps`. Database aplikasi dari `.env` telah terhubung dan dimigrasikan pada PostgreSQL 14.24. Integration tests menggunakan PostgreSQL 18.6 terpisah; tidak memakai SQLite. Tidak ada migration destruktif pada database aplikasi.

## Tabel yang tersedia

| Tabel | Isi dan constraint utama |
|---|---|
| `users` | UUID, email unik dinormalisasi lower-case, display_name, active, created_at/updated_at. Tidak ada password lokal karena Google Account. |
| `google_identities` | UUID, user_id FK unik, issuer+subject unik; identitas stabil Google ditautkan setelah verifikasi backend, bukan berdasarkan email di setiap login. |
| `roles` | Sembilan role PRD, UUID/kode unik; katalog immutable lewat API. |
| `permissions` | UUID/kode unik. Permission administratif dan validator terpisah. Permission submission hanya katalog untuk fase berikut, belum ada endpoint bisnis submission. |
| `role_permissions` | FK role/permission, composite PK; SUPERADMIN tidak mendapat approve. |
| `user_assignments` | UUID, FK user/role/region, active, timestamps; tuple user/role/region unik. Partial unique index melindungi assignment sistem dengan region NULL. Trigger memeriksa jenjang dan akun/wilayah aktif. |
| `regions` | UUID, self FK parent, level/code/name/active, timestamps; kode unik per parent, partial unique index kode root. Level CITY/DISTRICT/VILLAGE/RW/RT; CITY saja tanpa parent, larangan self-parent, trigger jenjang induk dan level immutable sehingga cycle tidak mungkin. |
| `refresh_sessions` | UUID, user FK, family_id, token_hash dan csrf_hash (SHA-256), expires_at/used_at/revoked_at, timestamps. Token plaintext tidak disimpan. Rotation/reuse dan revocation menggunakan transaksi dan row lock. |
| `oauth_login_attempts` | UUID, state_hash unik, nonce_hash, PKCE verifier, expiry, consumed_at, timestamps. State terikat cookie HttpOnly dan sekali pakai; verifier dibersihkan setelah dikonsumsi. |
| `login_rate_limits` | Key HMAC dari alamat koneksi (bukan IP plaintext), window_start/count/timestamps. Counter PostgreSQL atomik, batas start login 20 per lima menit. |
| `audit_logs` | UUID, actor FK opsional, action/entity/request ID, before/after JSONB, timestamp UTC. Trigger menolak UPDATE, DELETE dan TRUNCATE. Endpoint audit hanya administrator sistem. |

Selain itu ada `alembic_version` milik Alembic, sehingga total tabel yang dikelola PILAR pada akhir Phase 2 adalah 12, menjadi 24 sesudah Phase 3. Database development saat pemeriksaan akhir memiliki 25 tabel fisik karena juga memuat `spatial_ref_sys` milik ekstensi PostGIS. Tabel periode, jawaban, snapshot submission, approval, laporan dan lampiran tetap belum dibuat. Tabel instrumen/metadata ditambahkan pada Phase 3 di bawah.

```mermaid
erDiagram
    users ||--o| google_identities : identity
    users ||--o{ refresh_sessions : sessions
    users ||--o{ user_assignments : assignments
    roles ||--o{ user_assignments : role
    regions o|--o{ user_assignments : scope
    roles ||--o{ role_permissions : grants
    permissions ||--o{ role_permissions : permission
    regions o|--o{ regions : parent
    users o|--o{ audit_logs : actor
```

## Kebijakan data dan koneksi

- Semua PK domain UUID dan timestamp TIMESTAMPTZ/UTC. FK memiliki index; query session family, unique token/state, expiry serta audit created_at memiliki index.
- Session SQLAlchemy per request; service melakukan commit eksplisit. Gagal constraint menghasilkan 409 dan rollback, tanpa bocoran SQL/parameter di respons. Tidak ada create_all pada runtime.
- Kode root dan assignment dengan region NULL memakai partial unique index, bukan `NULLS NOT DISTINCT`, agar sesuai PostgreSQL 14 yang sudah tersedia. Migration kompatibilitas telah diuji ulang; percobaan awal yang gagal di server 14 rollback penuh.
- Penonaktifan wilayah ditolak jika masih memiliki anak atau assignment aktif. Nonaktifkan penugasan/anak secara eksplisit; histori dan FK tidak dihapus. Jenjang tidak dapat diubah; parent dapat dipindah hanya ke jenjang tepat dan di dalam scope pengelola.
- Tidak ada seed wilayah nyata atau data RT. Migration hanya mengisi katalog role/permission. Akun administrator awal dibuat terpisah berdasarkan email yang diberikan pengguna, tanpa menaruh email atau identitas nyata di seed/repository.
- Secret database/OAuth/session hanya `.env` lokal atau secret environment. Signing key development dibuat secara acak dan tidak ditampilkan. Backup/retensi/cleanup state autentikasi kedaluwarsa tetap masuk hardening operasional sebelum produksi.

## Perintah

Dari root proyek, dengan `.env` terkonfigurasi:

```bash
cd backend
uv sync --frozen
uv run alembic upgrade head
uv run alembic current
uv run alembic check
```

Bootstrap hanya jika belum ada administrator sistem, menggunakan email nyata yang ditentukan operator (jangan simpan email di source):

```bash
cd backend
read -r -p 'Email Google administrator: ' PILAR_ADMIN_EMAIL
uv run python -m app.cli bootstrap-admin --email "$PILAR_ADMIN_EMAIL" --name 'Administrator PILAR'
unset PILAR_ADMIN_EMAIL
```

Bootstrap menolak pengulangan. Administrator aktif berikutnya ditambahkan melalui UI/API. Sistem mencegah penonaktifan akun/penugasan administrator sistem aktif terakhir. Jangan menghapus record langsung dari database untuk melewati kontrol tersebut.


## Tambahan Phase 3

Migration `9515b0298513` menambah 12 tabel berikut; total menjadi 23 tabel aplikasi dan satu tabel Alembic pada database development. Tabel milik ekstensi PostgreSQL dikenali melalui `pg_depend` dan dikecualikan dari autogenerate/check; tabel asing tanpa kepemilikan ekstensi tetap terdeteksi. PostGIS bukan dependency aplikasi PILAR dan tidak diinstal oleh migration. Tidak ada tabel entri/periode/workflow yang dibuat lebih awal.

| Tabel | Isi dan constraint |
|---|---|
| categories | owner_city_id, kode unik global, nama/active/timestamps; unique id+city untuk FK komposit |
| subcategories | owner_city_id/category FK komposit, kode unik per kategori, nama/active/timestamps |
| units | owner_city_id, kode unik, nama/active/timestamps |
| questions | owner_city_id, kode permanen unik, active/timestamps; tidak bergantung urutan sumber |
| question_versions | question/category/subcategory/unit dengan FK komposit sesuai kota, nomor versi unik per pertanyaan, definisi/tipe/config/agregasi/unit snapshot/compatibility/review actor+waktu; append-only |
| question_options | FK version, kode opsi unik per versi, label/urutan; UPDATE/DELETE ditolak, INSERT tambahan ditolak bila versi sudah dipakai instrumen |
| instruments | owner_city_id, code/version unik, draft/published, row_version, created_by/published_by/published_at; published immutable |
| instrument_questions | FK instrument+city dan version+question+city, satu pertanyaan dan satu urutan per instrumen, snapshot metadata/kategori/subkategori; parent row lock dan immutable setelah publish |
| instrument_rules | kode unik per instrumen, tipe whitelist, expression JSONB, severity/message/explanation; immutable setelah publish |
| question_import_batches | owner_city_id/file_hash unik, filename/import actor/waktu; append-only |
| question_sources | owner_city_id/row_identity unik, question FK komposit, tujuh atribut sumber asli JSONB; append-only |
| question_import_rows | batch/source FK, nomor baris, tuple batch/source unik; guard kota konsisten dan append-only |

```mermaid
erDiagram
    regions ||--o{ categories : city
    categories ||--o{ subcategories : groups
    regions ||--o{ questions : owner
    questions ||--o{ question_versions : versions
    units o|--o{ question_versions : unit_snapshot
    categories ||--o{ question_versions : category
    question_versions ||--o{ question_options : options
    instruments ||--o{ instrument_questions : frozen_questions
    question_versions ||--o{ instrument_questions : binds_version
    instruments ||--o{ instrument_rules : frozen_rules
    question_import_batches ||--o{ question_import_rows : provenance
    question_sources ||--o{ question_import_rows : source_identity
    questions ||--o{ question_sources : original
```

Kepemilikan kota dan kode pertanyaan immutable di DB. Published parent dan child menolak INSERT/UPDATE/DELETE yang mengubah versi itu; snapshot harus sesuai versi/opsi yang direferensikan. Kategori/subkategori/unit master dapat diubah namanya tanpa mengubah snapshot historis. Bank versi lama tidak ditimpa; metadata yang direview menghasilkan versi baru.

Database development sudah memuat 60 kandidat sumber unreviewed dan penugasan CITY_ADMIN sesuai akun yang ditetapkan pengguna; tidak ada email nyata di seed/source. Tidak ada instrumen published atau rule otomatis. Pengujian downgrade dan concurrency hanya pada DB test terpisah.
