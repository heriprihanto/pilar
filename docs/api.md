# Kontrak API Phase 3

Prefix default `/api/v1`, configurable melalui API_PREFIX. OpenAPI development di `/api/v1/docs` dan `/api/v1/openapi.json`; dinonaktifkan pada production. Health publik: GET `/health/live` → 200 `{"status":"ok"}` tanpa DB; GET `/health/ready` → 200 `{"status":"ready","checks":{"database":"ok"}}` atau 503. Readiness tidak memeriksa head migration; deploy tetap wajib upgrade/check.

## Autentikasi dan sesi

| Method/path | Perilaku |
|---|---|
| GET `/auth/config` | Publik, hanya boolean `google_available`; tidak membocorkan client/secret |
| GET `/auth/google/start` | 302 ke Google, state/nonce/PKCE S256 sekali pakai. Cookie state HttpOnly, expiry 10 menit. Batas 20 start/5 menit per hash koneksi, 429 jika terlampaui |
| GET `/auth/google/callback?state=...&code=...` | Consume state yang cocok cookie, tukar code server-to-server, verifikasi JWT Google; 303 ke FRONTEND_URL/auth/callback dengan cookie sesi, tanpa access/Google token pada URL |
| GET `/auth/google/callback?state=...&error=...` | Consume state valid dan kembali ke login dengan pesan batal; tidak membuat sesi |
| POST `/auth/refresh` | Cookie refresh + CSRF cookie/header + Origin; satu rotasi, JSON access_token/token_type/expires_in dan cookie baru |
| POST `/auth/logout` | Cookie + CSRF + Origin; revoke seluruh family, hapus cookie, 204 |
| GET `/auth/me` | Bearer JWT aktif; profil dan assignment/permission aktif dari server |

Signature Google memakai RS256 dengan JWKS provider tetap, issuer Google, audience client terkonfigurasi, expiry/iat dan verified email; nonce dibanding hash attempt. First-link hanya Gmail/Workspace verified dengan email yang sudah terdaftar, lalu identitas memakai issuer+sub. Akun nonaktif dan sesi/family dicabut langsung ditolak. Tidak ada endpoint password/login lokal.

Access JWT PILAR HS256 memuat sub/sid/iat/exp/iss/aud/jti, default 15 menit dan frontend menyimpannya hanya di memory. Cookie `pilar_refresh` opaque HttpOnly path API_PREFIX/auth; `pilar_csrf` dapat dibaca frontend di `/`; keduanya SameSite=Lax dan Secure pada production. POST refresh/logout memerlukan `X-CSRF-Token` yang cocok cookie dan hash session, serta Origin persis origin FRONTEND_URL. Refresh reuse/expiry/revocation menghasilkan 401 dan family dicabut; pencabutan di-commit sebelum error response. Family diperiksa seluruhnya, termasuk jika suatu row belum memiliki revoked_at akibat race. Tidak ada grace untuk refresh bersamaan dari tab berbeda.

Referensi implementasi: [Google OIDC](https://developers.google.com/identity/openid-connect/openid-connect), [PyJWT verification](https://pyjwt.readthedocs.io/en/stable/usage.html).

## Akun dan role

Semua endpoint berikut memerlukan `users.manage` pada assignment SUPERADMIN sistem. CITY_ADMIN/validator/operator tidak dapat mengelola akun atau meningkatkan role.

| Method/path | Input / output |
|---|---|
| GET `/users?page=1&page_size=25` | Pagination page ≥1, size 1–100; items/total/page/page_size |
| POST `/users` | `{"email":"operator@example.org","display_name":"Nama tampilan"}`; 201, email dinormalisasi/unik, active true, belum punya role |
| GET `/users/{id}` | Detail akun; tanpa credential |
| PATCH `/users/{id}` | display_name dan/atau active; inactive mencabut sesi; NULL tidak diizinkan |
| POST `/users/{id}/revoke-sessions` | Cabut seluruh sesi, 204 |
| GET `/users/{id}/assignments` | id/role_code/region_id/active |
| POST `/users/{id}/assignments` | role_code dan region_id; region NULL hanya SUPERADMIN, role lain sesuai jenjang; 201 |
| PATCH `/users/{id}/assignments/{assignment_id}` | `{"active":false}` atau true; assignment harus milik user pada URL |
| GET `/roles` | Katalog code/name/scope_level/permissions, tidak dapat diedit lewat API |

Contoh email hanya format payload, bukan akun yang di-seed. Bootstrap dilakukan CLI sekali, bukan endpoint publik. Administrator sistem aktif terakhir tidak boleh dinonaktifkan (409 LAST_ADMIN). Payload menolak field tambahan; role atau region dari payload tidak pernah menjadi identitas aktor.

## Wilayah dan import

| Method/path | Perilaku |
|---|---|
| GET `/regions?page=1&page_size=25&parent_id=...&level=...` | Daftar terfilter scope assignment dengan regions.read |
| GET `/regions/tree` | Forest children di wilayah yang diizinkan; subtree dapat mulai di jenjang assignment, bukan selalu kota |
| GET `/regions/{id}` | Detail sesuai scope; di luar scope 404 |
| POST `/regions` | regions.manage pada induk; parent_id, level, code, name; root hanya SUPERADMIN |
| PATCH `/regions/{id}` | name/code/parent_id/active; target dan parent baru harus dalam scope manage; level immutable |
| GET `/regions/import/template.xlsx` | Workbook biner terautentikasi |
| GET `/regions/import/template` | JSON file_base64 untuk download melalui client SPA terautentikasi |
| POST `/regions/import/preview` | file_base64; return file_hash/rows/errors/create_count/unchanged_count tanpa write |
| POST `/regions/import/commit` | file_base64 + file_hash preview; revalidasi permission dan seluruh baris, transaksi atomik |

Scope dihitung dari setiap pasangan permission+wilayah assignment aktif, tidak menggabungkan permission assignment A dengan wilayah assignment B. Parent/ancestor harus aktif untuk grant non-system. CITY_ADMIN tidak dapat membuat root kota atau memindah wilayah keluar scope. Tanpa permission 403; resource di luar scope 404. Inaktivasi wilayah dengan anak/assignment aktif ditolak 409; tidak ada hard-delete API.

Workbook sheet `Wilayah`, header persis `level, code, name, parent_path`. Level CITY/DISTRICT/VILLAGE/RW/RT. parent_path adalah urutan kode dari root dipisahkan `/`. Maksimal compressed 2 MB/5.000 baris/ekstraksi ZIP 20 MB/2.000 entri; formula ditolak. Baris identik menjadi unchanged, definisi berbeda pada path sama menjadi error. Semua error ditampilkan dengan nomor baris; commit menolak keseluruhan file jika satu baris invalid (422 IMPORT_FAILED). Hash berbeda 409 IMPORT_CHANGED. Unique constraints tetap melindungi import bersamaan; konflik 409 perlu preview ulang. Tidak ada import bank pertanyaan pada endpoint ini.

## Audit dan error

GET `/audit-logs?page=1&page_size=25` hanya SUPERADMIN dengan audit.read; keluaran berisi actor/entity/action/request ID/waktu UTC. Before/after disimpan untuk kebutuhan audit namun tidak dikembalikan oleh list. Audit append-only di database, tidak ada edit/delete API.

Semua respons menggunakan no-store, nosniff, X-Request-ID (UUID valid dari klien dipertahankan; lainnya diganti). Log JSON tidak menyimpan body/token/password/query string. Jalankan Uvicorn tanpa access log seperti README. CORS explicit allowlist dengan credentials, method GET/POST/PUT/PATCH/OPTIONS dan Authorization/Content-Type/X-CSRF-Token/X-Request-ID; CORS bukan otorisasi.

Envelope error: `{"code":"FORBIDDEN","message":"Anda tidak memiliki izin untuk tindakan ini.","details":[],"request_id":"UUID"}`. Status 401 unauthenticated/session invalid, 403 permission/CSRF/account, 404 di luar scope/resource, 409 constraint/status/last admin, 422 payload/workbook, 429 login limit, 503 config/health. Detail validasi tidak mengembalikan input asli; SQL/credential tidak dimasukkan respons. Endpoint periode/submission/workflow belum tersedia; kontrak instrumen Phase 3 ada di bawah.


## Metadata dan bank pertanyaan (Phase 3)

Seluruh endpoint berikut memerlukan assignment CITY_ADMIN aktif dengan `instruments.manage` pada kota pemilik. SUPERADMIN tidak otomatis memiliki permission ini. owner_city_id dari payload selalu diperiksa terhadap assignment server; referensi lintas kota juga dilindungi composite FK. Akun tanpa permission 403, resource milik kota lain 404. Master memakai soft-delete active=false; tidak ada hard-delete API.

| Method/path | Perilaku |
|---|---|
| GET `/metadata/cities` | Kota yang dapat dikelola aktor |
| GET `/categories`, `/subcategories`, `/units` | Filter owner_city_id, pagination page/page_size (maks 100), items/total/page/page_size |
| POST `/categories`, `/units` | owner_city_id, code permanen, name; 201 |
| POST `/subcategories` | Field master ditambah category_id yang aktif dan satu kota; 201 |
| PATCH `/categories/{id}`, `/subcategories/{id}`, `/units/{id}` | name dan/atau active; tidak mengubah kode/owner |
| GET `/questions` | Pagination/filter kota, kode permanen/active dan latest_version; query versi/opsi batch |
| POST `/questions` | owner_city_id, code opsional dan QuestionMetadata; kode unik otomatis bila kosong; versi 1 |
| GET `/questions/{id}` | Versi terbaru, seluruh riwayat dan source original + import filename/hash/row |
| PATCH `/questions/{id}` | active saja, bukan perubahan definisi versi |
| POST `/questions/{id}/versions` | QuestionMetadata lengkap; versi baru append-only, nomor diserialkan row lock pada question |

QuestionMetadata: category_id, subcategory_id/unit_id nullable, question_text, operational_definition, instructions/data_coordination/source_page, answer_type, required, allow_na, config, aggregation_type, compatibility_key, reviewed, options `[ {code,label} ]`. Opsi dibuat bersama versi; kode opsi menjadi identifier jawaban dalam versi tersebut. reviewed=true mencatat aktor/waktu secara server-side dan menyatakan review eksplisit; tidak diwariskan otomatis oleh editor ketika definisi diubah.

Tipe: integer, decimal, currency, percentage, text, textarea, boolean, single_choice, multiple_choice, date. Config whitelist: numeric min/max; decimal precision 1–38 dan scale 0–18; teks max_length 1–20.000; tanggal min_date/max_date ISO; na_reason_required boolean. Persentase selalu 0–100. MIN/MAX agregasi hanya numeric/date; SUM/AVG hanya numeric. Opsi wajib/unik untuk tipe pilihan dan ditolak pada tipe lain. Aggregation NONE/COUNT/DISTRIBUTION juga tersedia. Nilai desimal pada JSON memakai string untuk menjaga presisi.

## Import bank sumber

POST `/imports/questions/preview` menerima owner_city_id, filename (.xlsx/.json), file_base64. Workbook hanya membaca sheet `Semua Pertanyaan` dengan tujuh header sumber PRD; JSON memakai tujuh atribut ekstraksi yang sama. Maksimal 2 MB/5.000 baris, ZIP 20 MB/2.000 entri. Formula/teks invalid, nomor noninteger, duplicate category/source_number dan perubahan isi pada source identity yang sama menjadi error baris.

Respons: file_hash SHA-256, rows (row/category/source_number/question_text/action/warnings), errors (row/message), already_imported, create_count, unchanged_count. Preview tidak menulis. POST `/imports/questions/commit` menambah file_hash dari preview, memeriksa ulang scope/hash/seluruh baris, mengunci import per kota dan commit atomik. File sama menjadi no-op; workbook dan JSON ekuivalen tidak menggandakan source identity atau pertanyaan. Definisi sumber asli tidak ditimpa saat bank membuat versi reviewed. Sumber berbeda dengan identity sama ditolak untuk review manual, bukan update diam-diam.

Import menghasilkan kandidat integer/config min=0/SUM, required=false/reviewed=false tanpa unit/rule resmi. Ini default kandidat sesuai PRD, bukan keputusan tipe/agregasi produksi. Semua sumber harus ditinjau BAPPERIDA, terutama definisi program/wilayah/tanggal. Tidak ada data RT, instrumen atau publikasi otomatis.

## Instrumen dan versioning

| Method/path | Input / keluaran |
|---|---|
| GET `/instruments` | Pagination/filter owner_city_id |
| POST `/instruments` | owner_city_id/code/name; version 1 DRAFT, row_version 1 |
| GET `/instruments/{id}` | Identitas/status/row_version serta questions snapshot dan rules |
| PATCH `/instruments/{id}` | row_version + name; hanya DRAFT |
| PUT `/instruments/{id}/questions` | row_version + ordered question_version_ids; maksimal 500, satu versi per kode pertanyaan |
| PUT `/instruments/{id}/rules` | row_version + rules; validasi referensi/tipe/grammar/cycle sebelum menyimpan |
| POST `/instruments/{id}/validate` | answers/explanations contoh; tanpa mutasi data |
| POST `/instruments/{id}/publish` | row_version; konfigurasi valid, minimal satu versi reviewed, semua versi/master relevan aktif |
| POST `/instruments/{id}/clone` | row_version dari sumber; versi berikut kode sama sebagai DRAFT, nomor unik diserialkan |

Semua mutasi draft memakai row lock dan row_version; stale menjadi 409 STALE_VERSION. Published menolak edit/delete/penambahan child baik pada service maupun DB (409 INSTRUMENT_IMMUTABLE/DATA_CONFLICT). Snapshot kategori/subkategori/unit/teks/opsi/config/rule tetap konsisten bila master/bank berubah. Clone menyalin snapshot tanpa mengubah sumber. Hapus referensi rule dahulu jika susunan baru menghapus pertanyaannya; referensi yang rusak ditolak atomik. Publication tidak membuat periode atau akses internet publik.

## Bahasa aturan deklaratif

Setiap rule: code, rule_type, expression JSON, severity ERROR/WARNING, message, require_explanation. Kode rule unik per instrumen; maksimal 1.000 aturan. Tidak ada script, SQL bebas atau eval/exec. Ekspresi maksimal kedalaman 8/256 node. Tipe/referensi/divergensi operator diperiksa sebelum penyimpanan dan publish; dependency CONDITIONAL_REQUIRED harus acyclic.

| rule_type | expression |
|---|---|
| REQUIRED | `{"question":"CODE"}` |
| MIN / MAX | `{"question":"CODE","value":"0"}` |
| RANGE | `{"question":"CODE","min":"0","max":"100"}` |
| COMPARE | `{"left":{"question":"A"},"operator":"LTE","right":{"question":"B"}}` |
| SUM_EQUAL | `{"questions":["A","B"],"target":{"constant":"10"}}` |
| CONDITIONAL_REQUIRED | `{"question":"A","when":{"left":{"question":"B"},"operator":"EQ","right":{"constant":true}}}` |

Operand hanya `{question:code}` atau `{constant:value}`. Operator EQ/NE/LT/LTE/GT/GTE/IN; urutan LT/LTE/GT/GTE hanya numeric/date. IN memakai referensi kiri dan daftar konstanta kanan. AND/OR memakai `{operator,conditions:[...]}` (2–20 kondisi) dan dapat bersarang. Multiple-choice hanya required/validasi opsi pada MVP, tidak menjadi operand perbandingan ambigu. Literal numerik maksimal 128 digit dan eksponen absolut 1.000; SUM memakai konteks 64 digit untuk menjumlah sampai 500 nilai NUMERIC 38 digit secara tepat.

`validate` menerima contoh berikut (bukan jawaban RT yang disimpan):

```json
{
  "answers": {
    "A": {"state":"ANSWERED","value":0},
    "B": {"state":"ANSWERED","value":false},
    "C": {"state":"NOT_APPLICABLE","reason":"Tidak berlaku"}
  },
  "explanations": {"WARNING_CODE":"Sudah diverifikasi"}
}
```

UNANSWERED/N/A tidak boleh memuat value; N/A hanya bila metadata mengizinkan dan memenuhi alasan wajib. Integer besar boleh berupa string integer kanonik, selalu dibatasi BIGINT; desimal wajib string/integer, float/NaN/Infinity ditolak. Boolean hanya true/false, bukan 0/1. Pilihan harus kode sah tanpa duplikasi, date harus ISO/rentang valid.

Respons `publish_errors` terpisah dari `configuration_errors` dan results. Tiap hasil: rule_code/question_code, outcome passed/error/warning/not_evaluated, message, blocking dan explanation_required bila relevan. Operand kosong, termasuk pada logika bersarang, menghasilkan not_evaluated; metadata required tetap mengecek kekosongan. WARNING hanya menghalangi bila penjelasan wajib belum diisi; ERROR selalu menghalangi contoh tersebut. Publish memeriksa konfigurasi dan review metadata, bukan menganggap contoh jawaban sebagai data RT/submit operasional.
