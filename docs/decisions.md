# Keputusan dan pertanyaan terbuka

## Keputusan implementasi Phase 1

| ID | Keputusan | Alasan / konsekuensi |
|---|---|---|
| ADR-001 | Modular monolith FastAPI + satu PostgreSQL + Vue SPA | Sesuai PRD/AGENTS; tanpa microservices, Redis, Celery atau Docker wajib. Folder domain kosong sampai fase pemilik. |
| ADR-002 | SQLAlchemy 2 sync, psycopg 3, Session per request | Handler DB sync; rollback saat request gagal/akhir, commit eksplisit hanya di service. Pool pre-ping dan timeout membatasi health probe. |
| ADR-003 | Alembic baseline tanpa tabel bisnis | Foundation tidak mendahului desain IAM/region Phase 2. Revision menguji jalur migrasi; tabel `alembic_version` saja. Tidak memakai create_all pada runtime/deployment. |
| ADR-004 | uv.lock dan package-lock.json; Node 22 LTS, Python ≥3.12 | CI memakai frozen install dan database test terpisah. Dependency runtime dan development dipisah. |
| ADR-005 | Health publik, semua resource bisnis belum didaftarkan | live membuktikan proses; ready menguji SELECT 1 dengan respons generik. Tidak ada resource terlindungi yang dibuka sebelum IAM. |
| ADR-006 | Base API `/api/v1`, base SPA `/`, keduanya configurable | Dev proxy Vite dan contoh Nginx memakai default tersebut; perubahan prefix harus konsisten di seluruh layer. |
| ADR-007 | Google Account menjadi metode autentikasi (konfirmasi pengguna) | Menggantikan login/password/Argon2/reset lokal pada PRD. Phase 1 tidak menyediakan login palsu. Phase 2 direncanakan OIDC authorization code + PKCE/state/nonce, backend verifikasi signature/issuer/audience/expiry/email_verified; identitas stabil dari issuer+sub, bukan email saja. |
| ADR-008 | Sesi PILAR tetap dikelola sendiri setelah Google terverifikasi (rencana Phase 2) | Permission/scope dari assignment aktif server; nonaktif/revoke harus langsung berlaku. Access singkat in-memory, refresh rotation cookie HttpOnly/Secure/SameSite dan CSRF; tidak menyimpan Google token di log/browser persistent storage. TTL 15 menit masih usulan. |
| ADR-009 | Sumber seed tidak dimodifikasi dan tidak diimpor pada Phase 1 | Definisi sumber memerlukan review BAPPERIDA; tidak mengarang tipe/SUM/rule, metadata resmi atau data RT. |
| ADR-010 | Shell operasional ringan | Tipografi sans sistem, putih/biru tua dan aksen hijau, tepi rata, fokus jelas, reduced motion. Pola marketing (hero fullscreen, shader, foto, animasi dekoratif) dari skill desain tidak diterapkan karena scope eksplisit foundation aplikasi. |

## Perlu konfirmasi sebelum fase terkait / produksi

| ID | Keputusan terbuka | Dampak / batas aman sekarang |
|---|---|---|
| OPEN-01 | Google Workspace pemerintah saja atau Gmail personal; domain allowlist; multi-domain | Phase 2: jangan otomatis memberikan akses/role dari email/domain. Rekomendasi provisioning admin/undangan dan allowlist identitas; kebijakan belum disahkan. |
| OPEN-02 | Google Cloud project, OAuth consent audience, client ID/secret dan URL callback/domain resmi | Tidak diperlukan untuk health/shell Phase 1; dibutuhkan sebelum uji integrasi Google nyata Phase 2. Secret hanya environment. Jangan menggunakan client contoh sebagai kredensial nyata. |
| OPEN-03 | Agregat MVP atau rincian individu/objek spasial | Rencana memakai agregat sebagai asumsi prototipe; data individu/GIS tidak dibangun. |
| OPEN-04 | Sumber master wilayah resmi, kode dan jumlah RT aktual | Phase 2 import perlu sumber resmi; tidak seed wilayah/akun nyata. |
| OPEN-05 | Definisi operasional, kandidat tipe, opsi, satuan, SUM dan compatibility_key | Phase 3 seluruh 60 pertanyaan draft; Bandung, Buruan SAE, BUDP dan tanggal tetap sumber sampai review resmi. |
| OPEN-06 | Validasi per RT, return ke RT lalu ulang RW, jadwal validator overlap | Spesifikasi rekomendasi PRD digunakan untuk desain; kebijakan operasional belum dianggap disahkan. |
| OPEN-07 | Dispensasi, siapa memberi, tahap, revisi lewat deadline, alasan perpanjangan | Phase 4–5 harus mengacu keputusan BAPPERIDA; tidak bypass scope atau final. |
| OPEN-08 | Koreksi setelah final/publikasi; publikasi parsial dan coverage | Tidak ada edit final; publikasi internal tidak berarti internet publik. |
| OPEN-09 | Retensi/audit, agregat kecil, akses sektoral OPD, akses publik | Tidak ada publikasi eksternal atau OPD aktif di foundation. |
| OPEN-10 | Infrastruktur/subdomain/kapasitas, target p95, RPO 24h/RTO 4h, backup destination | Nilai PRD merupakan usulan; uji beban dan restore staging/UAT sebelum produksi. |
| OPEN-11 | SSO tambahan selain Google, Dukcapil/SIPD, AI/native/offline | Tidak dalam MVP saat ini; Google adalah pengecualian pengguna terhadap asumsi tanpa SSO awal PRD. |

Kebijakan terbuka tidak menghambat foundation. Tidak ada deployment produksi atau migrasi destruktif yang dijalankan pada lingkungan produksi.


## Keputusan implementasi Phase 2

- ADR-011: pengguna mengizinkan Phase 2 dan memberi email administrator awal. Akun tersebut diprovisikan hanya di database development; email tidak masuk source/seed. Bootstrap lain ditolak sesudah administrator pertama ada.
- ADR-012: first-link hanya email terdaftar, verified dan authoritative di Google (Gmail/Workspace). Setelah link, issuer+sub mengidentifikasi akun, bukan perubahan email. Tidak ada auto-registration/domain-to-role. Kebijakan domain khusus tetap terbuka.
- ADR-013: JWT HS256 15 menit dan refresh opaque tujuh hari adalah default development yang configurable; rotation ketat tanpa grace period. Semua request memeriksa akun/sesi/family dan assignment aktif di server. Origin persis FRONTEND_URL dan CSRF diperlukan untuk endpoint cookie. Secure cookies wajib pada production.
- ADR-014: users.manage/audit.read hanya SUPERADMIN sistem; CITY_ADMIN mengelola wilayah dalam kota penugasan. Katalog role/permission tidak dapat diedit lewat API. OPD tidak mendapat permission data sebelum fase lanjut. Hak approve pada katalog belum membuka endpoint workflow.
- ADR-015: level wilayah immutable, strict parent rank mencegah cycle; nonaktif ditolak jika ada anak/penugasan aktif. Kode root dan scope NULL dijaga partial unique index untuk PostgreSQL 14. Akun/wilayah tidak dihapus secara fisik lewat API.
- ADR-016: import wilayah memakai template sheet Wilayah, parent_path berupa path kode, JSON base64 maksimal workbook 2 MB/5.000 baris dan hasil ekstraksi ZIP 20 MB; formula ditolak. Preview tanpa write, commit revalidasi/hash/atomic dan identik menjadi no-op. Ini terpisah dari import bank pertanyaan Phase 3.
- ADR-017: state autentikasi dan login rate limit disimpan di PostgreSQL, tanpa cache eksternal. Counter login membatasi 20 start per lima menit per hash koneksi. Cleanup state kedaluwarsa/retensi operasional ditangani saat hardening, tidak memengaruhi validasi expiry request.
- ADR-018: database aplikasi PostgreSQL 14.24 yang diberikan berhasil dimigrasikan; integration tests memakai PostgreSQL 18.6 terpisah. CI matrix 14/18 disiapkan. Jangan menyebut CI atau login Google interaktif sudah sukses sebelum benar-benar dijalankan.


## Keputusan implementasi Phase 3

- ADR-019: pengguna mengizinkan Phase 3 dan menentukan akun CITY_ADMIN terpisah dari SUPERADMIN. Akun dan penugasan kota diprovisikan di database development; identitas nyata tidak ditulis ke source/seed. instruments.manage hanya CITY_ADMIN dengan kota aktif.
- ADR-020: bank pertanyaan menggunakan versi append-only dan opsi per versi. Perubahan definisi/review menghasilkan versi baru; instrumen mengikat versi dan snapshot. Tidak ada perubahan in-place pada versi published atau sumber asli.
- ADR-021: import workbook utama/JSON memakai file SHA-256 dan source identity (kategori, nomor sumber) per kota. Identik menjadi no-op termasuk lintas format; isi berbeda pada identity yang sama ditolak untuk review manual. Default integer min=0/SUM tetap kandidat unreviewed dan tidak dapat dipublish.
- ADR-022: bahasa rule memiliki grammar JSON whitelist terbatas, tipe eksplisit dan batas depth/node. Conditional-required membentuk dependency graph acyclic; constraint perbandingan/jumlah tidak menghasilkan nilai turunan. Operand kosong konsisten not_evaluated.
- ADR-023: published parent/child dibekukan dengan trigger, versi/provenance append-only, snapshot dibandingkan terhadap metadata/opsi versi saat pengikatan. Mutasi draft memakai row_version + lock; clone menyerialkan nomor versi per kode. Audit menyimpan before/after perubahan konfigurasi yang tidak dapat direkonstruksi dari versi saja.
- ADR-024: nilai desimal mempertahankan string/Decimal dan SUM berkonteks 64 digit. Integer kanonik string diterima untuk BIGINT di luar safe integer browser. Ini format transport, tidak mengubah makna nol/false/unanswered/N/A.
- ADR-025: 60 sumber sudah diimpor sebagai draft pada development di bawah akun CITY_ADMIN yang dipilih pengguna; tidak ada instrumen/rule published otomatis. Tidak ada periode, jawaban RT, snapshot submission atau approval yang dibangun pada Phase 3.
- ADR-026: pemeriksaan akhir menemukan `spatial_ref_sys` dari PostGIS yang terpasang pada database development. Alembic mengecualikan tabel dengan kepemilikan ekstensi yang dibuktikan katalog PostgreSQL, tanpa mengabaikan tabel asing lain atau menghapus ekstensi. PILAR tidak mewajibkan/memasang PostGIS; terdapat 24 tabel yang dikelola migration dan 25 tabel fisik di development.
