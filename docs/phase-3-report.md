# Laporan Phase 3 — Metadata, instrumen dan aturan

Phase 3 dilaksanakan atas permintaan pengguna pada 3 Desember 2026. Phase 4 (periode/entri RT) dan fase berikutnya belum dimulai.

## Hasil implementasi

- Master kategori, subkategori dan satuan; bank pertanyaan berkode permanen, opsi, definisi operasional/sumber/petunjuk, konfigurasi tipe dan agregasi, serta riwayat versi append-only.
- Metadata dimiliki kota dan dikelola CITY_ADMIN aktif untuk kota tersebut. Permission `instruments.manage` tidak otomatis diberikan kepada SUPERADMIN/validator/operator. Backend memeriksa pasangan permission dan scope setiap request; composite FK melindungi referensi lintas kota.
- Import workbook sheet **Semua Pertanyaan** dan JSON ekstraksi: preview tanpa write, laporan per baris, SHA-256, identitas kategori/nomor sumber, commit atomik dan idempotent termasuk lintas format. Lima sheet kategori tidak diimpor dua kali. File asli tetap utuh.
- Kandidat integer nonnegatif/SUM tetap **belum ditinjau**. Definisi yang menyebut Bandung/program/tanggal tidak diganti diam-diam. Publish menolak versi yang belum ditinjau; review menghasilkan versi baru, tidak menimpa sumber atau versi lama.
- Instrumen draft/version/clone, susunan satu versi per kode pertanyaan, snapshot kategori/subkategori/unit/metadata/opsi, row_version untuk mutasi, validasi konfigurasi dan publish immutable dengan actor/waktu.
- Interpreter JSON whitelist REQUIRED, MIN, MAX, RANGE, COMPARE, SUM_EQUAL, CONDITIONAL_REQUIRED; EQ/NE/LT/LTE/GT/GTE/IN/AND/OR; pembatasan ukuran/kedalaman, tipe dan referensi serta dependency cycle untuk conditional required. Tidak memakai eval/exec/SQL bebas.
- Preview metadata-driven: seluruh tipe MVP, nol/false/unanswered/N/A, alasan N/A, Decimal/string presisi, ERROR/WARNING/penjelasan wajib/not_evaluated. Contoh jawaban tidak disimpan sebagai data RT. SUM menggunakan konteks Decimal 64 digit agar angka NUMERIC 38 digit tidak dibulatkan ke presisi default Python.
- Antarmuka Indonesia untuk master, bank/review/import, daftar instrumen, builder susunan/urutan/versi, rule builder visual dengan kondisi bersarang, preview/ujicoba dan publish/clone. Perubahan lokal ditandai; publish/sukses hanya setelah API mengonfirmasi. Preview tidak memakai perubahan belum tersimpan.
- Audit konfigurasi menyimpan perubahan nama, referensi versi/snapshot kategori dan rule sebelum/sesudah. Query daftar bank dan opsi dilakukan batch, disertai test batas jumlah query.

## Database development

Migration `9515b0298513` berhasil diterapkan pada PostgreSQL 14.24 dari `.env`; Alembic check tidak menemukan drift aplikasi. PILAR mengelola **23 tabel aplikasi** dan `alembic_version`. Pemeriksaan akhir menemukan **25 tabel fisik**, termasuk `spatial_ref_sys` milik ekstensi PostGIS yang sudah terpasang. Alembic mengenali kepemilikan ekstensi melalui katalog PostgreSQL dan tidak mengelola tabel tersebut; tabel asing lain tetap diperiksa sebagai drift. Phase 3 menambah 12 tabel, satu permission dan grant CITY_ADMIN, tanpa migrasi destruktif pada database aplikasi.

Pengguna menetapkan akun pengelola CITY_ADMIN secara eksplisit. Akun tersebut telah dibuat/diberi penugasan pada satu kota aktif yang sudah tersedia; akun SUPERADMIN sebelumnya tetap terpisah. Identitas nyata hanya disimpan di database, bukan di source/seed/dokumentasi.

Workbook sumber berhasil diimpor ke database development sebagai **60 pertanyaan draft yang belum ditinjau** beserta provenance. **Tidak ada instrumen published atau aturan bisnis otomatis yang dibuat.** Tidak ada data RT/jawaban/periode yang dibuat. Administrator perlu mereview kandidat, membuat versi yang ditinjau dan menyusun instrumen secara eksplisit.

## Verifikasi

Verifikasi lokal pada 3 Desember 2026:

| Pemeriksaan | Hasil aktual |
|---|---|
| pytest Python 3.14.9 + PostgreSQL 18.6 test | **109 passed**, tanpa skip |
| pytest Python 3.12.16 + PostgreSQL 18.6 test | **109 passed**, tanpa skip |
| Ruff lint dan format | Lulus, 50 file terformat |
| ESLint dan TypeScript | Lulus |
| Vitest | **20 passed**, 6 file |
| Build Vite | Lulus |
| Playwright Chrome lokal | **18 passed**, desktop dan mobile 360px, API sintetis |
| QA bank/dialog review dan rule builder kondisi bersarang | Lulus pada lebar 1440, 1024, 768, 390 dan 360px; tanpa overflow horizontal utama atau page error |
| Alembic check database aplikasi | Lulus; tabel ekstensi dikecualikan berdasarkan kepemilikan PostgreSQL |
| Pemeriksaan data development | 60 pertanyaan/versi belum ditinjau, satu assignment CITY_ADMIN aktif, nol instrumen published dan nol rule |
| Integritas sumber | SHA-256 kedua berkas tetap sama dengan [provenance](seed-review.md) |

Pengujian memakai database PostgreSQL terpisah, bukan SQLite atau database aplikasi untuk downgrade/concurrency. Suite memverifikasi migration dari kosong/roundtrip, scope lintas kota, transaksi/idempotensi import, stale version, append-only, guard database, snapshot historis setelah master nonaktif dan publish/clone simultan. Perubahan antarmuka tabel/dialog yang sudah ada tetap dipertahankan dan tercakup regresi.

Peringatan dependency yang teramati: deprecation Starlette TestClient/httpx, serta Pydantic `UnsupportedFieldAttributeWarning` saat skenario konkurensi. Tidak ada test gagal; peringatan tidak disembunyikan. Playwright juga mencetak peringatan environment NO_COLOR/FORCE_COLOR. Ini bukan hasil load test atau UAT dan GitHub Actions belum dijalankan.

Login Google interaktif dengan akun CITY_ADMIN tidak dilakukan oleh agen; bila consent screen Google masih Testing, akun pengelola harus diizinkan pada daftar test users oleh pemilik Google Cloud. Perintah instalasi/jalankan/pengujian tersedia di [README](../README.md).

## Batas dan keputusan

- INS-01–INS-05 tercakup; INS-06 (conditional visibility/indikator turunan) tetap fase lanjut. Runtime periode/entri/submission/approval belum tersedia.
- Pertanyaan diubah dengan membuat versi baru, bukan PATCH versi lama. Opsi baru dibuat bersama versi; UPDATE/DELETE opsi ditolak, penambahan opsi pada versi yang telah direferensikan instrumen juga ditolak di DB.
- Kode kategori/satuan/pertanyaan global unik sesuai kontrak PRD; metadata tetap hanya terlihat di kota pemilik. Kode tidak dihasilkan dari nomor urut sumber/tampilan.
- Cycle check berlaku untuk dependency CONDITIONAL_REQUIRED. COMPARE/SUM_EQUAL merupakan constraint, bukan perhitungan indikator turunan; pasangan perbandingan tidak dianggap dependency terarah yang menciptakan cycle semu.
- Ekspresi maksimal kedalaman 8 dan 256 node; editor visual membatasi nesting logika agar sesuai batas server. Instrumen maksimal 500 pertanyaan/1.000 aturan, opsi maksimal 500 per versi. Workbook maksimal 2 MB/5.000 baris dan ekstraksi ZIP 20 MB. Ini batas teknis, bukan angka resmi kapasitas RT.
- Numerik JSON pecahan memakai string, bukan float. Integer di luar safe integer JavaScript dapat dikirim sebagai string integer kanonik dan tetap divalidasi terhadap BIGINT. Literal interpreter dibatasi 128 digit dan eksponen absolut 1.000.
- Clone dan publish memakai transaksi/row lock; clone juga menyerialkan pemilihan nomor versi per kode. Dua publish simultan menghasilkan satu transisi/event; dua clone menghasilkan nomor versi unik.
- Tidak ada publication to internet atau aktivasi periode otomatis. Kebijakan definisi resmi, agregasi, compatibility_key dan operasi produksi tetap membutuhkan keputusan BAPPERIDA.

Lihat [rencana/traceability](implementation-plan.md), [database](database.md), [kontrak API](api.md), [keputusan](decisions.md), dan [README](../README.md).
