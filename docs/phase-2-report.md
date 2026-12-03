# Laporan Phase 2 — IAM Google dan wilayah

Phase 2 dilanjutkan atas permintaan pengguna sesudah foundation. Phase 3+ tidak diimplementasikan.

## Hasil

- Koneksi `.env` PILAR berhasil, database aplikasi PostgreSQL 14.24 berhasil dimigrasikan sampai `0003_session_timestamps`, dan Alembic check tidak menemukan drift.
- Sebelas tabel Phase 2 ditambah `alembic_version`, sembilan role, sembilan permission dan relasinya tersedia; lihat [database.md](database.md). Tidak ada tabel instrumen/entri/workflow fase berikutnya.
- Akun Google yang diberikan pengguna telah diprovisikan menjadi administrator sistem awal, dengan satu penugasan SUPERADMIN. Email tidak ditulis ke seed/source/dokumentasi. Belum ada wilayah/RT nyata yang diimpor.
- Google OIDC authorization code + PKCE S256, state terikat cookie, nonce, verifikasi JWT RS256/issuer/audience/expiry/verified email; issuer+sub ditautkan pada akun yang sudah terdaftar. Tidak ada password lokal atau pendaftaran otomatis.
- Sesi PILAR: access JWT singkat di memory frontend, refresh opaque/hash dalam DB, rotation, family revocation/reuse detection, CSRF+Origin, cookie HttpOnly/Secure production/SameSite, pencabutan sesi dan akun nonaktif ditolak pada setiap request.
- RBAC per assignment dan scope wilayah server-side, dukungan beberapa assignment, pemisahan admin/validator; akun tanpa izin ditolak. SUPERADMIN tidak otomatis menyetujui data.
- API/UI akun, aktivasi, penugasan, revoke session, role catalog, wilayah/tree, edit/nonaktif, template/preview/commit Excel atomik/idempotent dan audit append-only. Navigasi admin mengikuti profil server; backend tetap sumber otorisasi.
- Log/login rate limiting atomik di PostgreSQL tanpa Redis; request ID dan error terstruktur tetap digunakan. Bootstrap sekali pakai dan perlindungan administrator terakhir tersedia.

## Verifikasi

Hasil aktual 2 Desember 2026 (Asia/Jakarta). Suite memakai PostgreSQL nyata terpisah, bukan database aplikasi untuk test destruktif. Verifikasi Google memakai signature RSA nyata dengan respons provider/JWKS terisolasi; login interaktif ke Google menggunakan akun pengguna belum dilakukan oleh agen.

| Pemeriksaan | Hasil |
|---|---|
| Ruff check dan format | Lulus, 41 file Python |
| pytest Python 3.14.9 + PostgreSQL 18.6 test | **62 passed**, tanpa skip, satu warning dependency |
| pytest Python 3.12.16 terisolasi + PostgreSQL 18.6 test | **62 passed**, tanpa skip, satu warning dependency |
| Migration upgrade/check/roundtrip pada DB test | Lulus, head 0003_session_timestamps, tanpa drift |
| Migration/check pada DB aplikasi PostgreSQL 14.24 | Lulus, 12 tabel fisik termasuk alembic_version, tanpa drift |
| Bootstrap sesuai akun Google dari pengguna | Satu akun dan satu assignment SUPERADMIN aktif, tanpa wilayah/RT contoh |
| ESLint/typecheck/build frontend | Lulus |
| Vitest | **11 passed**, empat file |
| Playwright Chrome lokal | **12 passed**, desktop dan 360×800; API di-mock untuk skenario deterministik |
| Smoke HTTP database development tanpa mock | live/ready 200; users/regions anonymous 401; Google start 302 ke accounts.google.com, PKCE S256, callback benar, tanpa client secret pada URL |
| Smoke browser login tanpa mock | redirect anonymous/login tersedia, tanpa page error/overflow pada 1440, 1024, 768, 390 dan 360px; screenshot desktop/mobile diperiksa |

Runtime frontend lokal Node 26.13.0/npm 12.2.2; Node 22 CI belum dijalankan. Test keluarga sesi mencakup reuse dan dua refresh bersamaan lewat koneksi PostgreSQL terpisah, beserta pemeriksaan family yang sudah dicabut meskipun row baru belum ditandai sendiri. Test hierarki mencakup duplicate, parent/cycle, active references dan nonaktif tanpa penghapusan histori. Google consent interaktif tetap perlu dilakukan pengguna dengan akun terdaftar; keberhasilan redirect bukan bukti token exchange ke provider nyata.

Penyelesaian pemeriksaan pada 3 Desember 2026: build/typecheck, ESLint, 11 test Vitest, serta Ruff check/format kembali lulus. Koneksi database, head migration dan assignment administrator awal diverifikasi ulang secara read-only dan tetap valid. Build final diperiksa pada desktop 1440px dan mobile 360px tanpa overflow; kontras tombol sekunder 6,92:1 dan tombol utama 6,35:1, melampaui target AA untuk teks biasa. Screenshot admin menggunakan data sintetis, tidak membuat sesi palsu pada database aplikasi.

Perbaikan yang ditemukan: dua ekspektasi test 404 diselaraskan dengan kebijakan 403 untuk permission yang tidak dimiliki; client ID pada test JWT dilengkapi; selector Playwright preview dibuat exact; constraint NULL yang awalnya hanya kompatibel PostgreSQL 15+ diganti partial unique index untuk server 14; family revocation memeriksa seluruh family agar tidak dapat dilewati oleh row baru akibat race. Pemeriksaan visual juga memperbaiki kontras tombol sekunder dan menyelaraskan tepi header/konten.

## Batas

- Kredensial Google tersedia di environment, tetapi validitas client secret/consent screen dan kecocokan Authorized redirect URI memerlukan login interaktif pengguna. Tidak mengklaim login Google nyata berhasil hanya dari unit/integration test.
- First-link mendukung akun Gmail atau Workspace verified (`hd`) yang telah diprovisikan. Akun Google dengan email pihak ketiga non-Workspace belum didukung. Restriksi domain pemerintah tunggal masih keputusan kebijakan; tidak ada domain yang diberi role otomatis.
- Data wilayah resmi belum tersedia; import hanya dapat dilakukan menggunakan template dan sumber resmi yang diberikan administrator. File seed pertanyaan tetap utuh dan tidak diimpor; pekerjaan instrumen milik Phase 3.
- Audit Phase 2 mencakup identitas/akun/penugasan/wilayah/sesi. Audit jawaban/approval dan AC-02 approve lintas RW menunggu endpoint workflow Phase 5; tidak dinyatakan selesai sekarang.
- CI matrix Python 3.12/3.14 dan PostgreSQL 14/18 disiapkan, belum dijalankan di GitHub. Tidak ada deployment produksi, UAT, load test atau backup restore produksi.
- Warning development Starlette TestClient/httpx masih ada; test tetap lulus. Cleanup state autentikasi kedaluwarsa, retensi, HTTPS/operasional dan pengujian beban tetap menjadi bagian hardening sebelum produksi.

Dokumen terkait: [README](../README.md), [API](api.md), [rencana/traceability](implementation-plan.md), [keputusan](decisions.md).
