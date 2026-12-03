# Pemeriksaan sumber seed

Pemeriksaan dilakukan 2 Desember 2026, tanpa mengubah file sumber dan tanpa import ke database. Seluruh nilai tujuh kolom pada 60 baris sheet `Semua Pertanyaan` cocok dengan JSON (angka nomor/halaman dinormalisasi menjadi integer hanya untuk perbandingan). Lima sheet kategori mengulang tepat seluruh baris sheet utama.

| Kategori | Baris |
|---|---:|
| Ekonomi | 5 |
| Perumahan dan Pemukiman | 29 |
| Sosial | 13 |
| Kependudukan | 9 |
| Komunitas | 4 |

Identitas sumber `(category, source_number)` unik 60/60; source_number sendiri berulang. JSON hanya ekstraksi sumber, tidak memuat tipe resmi, kode stabil, required, satuan atau rule yang disahkan.

Temuan untuk review BAPPERIDA:

- Ekonomi #4 dan Kependudukan #2 menyebut Kota Bandung. Jangan mengganti otomatis menjadi Tegal.
- Sejumlah definisi menyebut 1 Oktober 2026 dan kelahiran 2025–2026; tidak boleh otomatis dipakai sebagai referensi semua semester.
- Komunitas #1 menyebut Buruan SAE; sanitasi menyebut BUDP; koordinasi memakai istilah Gaslah/RBM; kesesuaian lokal perlu diperiksa.
- Sumber Air Bersih Utama mencantumkan opsi 1–5, sehingga integer nonnegatif/SUM untuk seluruh bank tidak dapat dianggap benar. Keberadaan sarana pengolahan sampah juga perlu pemeriksaan tipe/agregasi.
- Batas lebar PJU/PJL/gang dan kemungkinan objek saling tumpang tindih perlu review sebelum SUM atau rule perbandingan diaktifkan.
- Tidak ada data RT aktual yang dihasilkan atau disimpulkan dari bank pertanyaan.

## Provenance

| File | SHA-256 |
|---|---|
| `seed/questions.json` | `40a6087c05921de17b4f92bad0ebc3ed420ef5447e3fb61852b5af69f638ce14` |
| `seed/Data_Entri_RT.xlsx` | `8158c6450164ba1fb56d5bac9eeb9071df78c620cd8b3a6aec697879fa841ee2` |

Pada pemeriksaan awal, import atomik/idempotent merupakan pekerjaan Phase 3 dan belum tersedia. Pada 3 Desember 2026, Phase 3 telah mengimplementasikan INS-05/AC-15 dan mengimpor workbook sebagai 60 draft belum ditinjau ke development; pengulangan dan lintas format diuji idempotent. Kedua berkas sumber dan checksum di atas tetap utuh. Lihat [laporan Phase 3](phase-3-report.md).
