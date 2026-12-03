<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Button from 'primevue/button'
import { api } from '../api/client'
import type { Page } from '../api/types'
interface Audit { id: string; action: string; entity_type: string; request_id: string; created_at: string }
const actionNames: Record<string, string> = {
  'auth.login': 'Masuk ke PILAR', 'auth.logout': 'Keluar dari PILAR',
  'auth.refresh_rejected': 'Sesi berakhir atau digunakan ulang', 'auth.revoke': 'Mencabut sesi pengguna',
  'users.bootstrap': 'Mendaftarkan administrator awal', 'users.create': 'Mendaftarkan akun', 'users.update': 'Mengubah akun',
  'assignments.create': 'Menambahkan penugasan', 'assignments.update': 'Mengubah penugasan',
  'regions.create': 'Menambahkan wilayah', 'regions.update': 'Mengubah wilayah', 'regions.import': 'Mengimpor wilayah',
  'categories.create': 'Menambahkan kategori', 'categories.update': 'Mengubah kategori',
  'subcategories.create': 'Menambahkan subkategori', 'subcategories.update': 'Mengubah subkategori',
  'units.create': 'Menambahkan satuan', 'units.update': 'Mengubah satuan',
  'questions.create': 'Menambahkan pertanyaan', 'questions.update': 'Mengubah status pertanyaan',
  'questions.version': 'Membuat versi pertanyaan', 'questions.import': 'Mengimpor draft pertanyaan',
  'instruments.create': 'Membuat instrumen draft', 'instruments.update': 'Mengubah nama instrumen',
  'instruments.questions': 'Mengubah susunan pertanyaan', 'instruments.rules': 'Mengubah aturan instrumen',
  'instruments.publish': 'Mempublikasikan instrumen', 'instruments.clone': 'Membuat clone instrumen',
}
const entityNames: Record<string, string> = { users: 'Pengguna', user_assignments: 'Penugasan', regions: 'Wilayah', categories: 'Kategori', subcategories: 'Subkategori', units: 'Satuan', questions: 'Pertanyaan', question_versions: 'Versi pertanyaan', question_import_batches: 'Impor sumber', instruments: 'Instrumen' }
const rows = ref<Audit[]>([]), page = ref(1), total = ref(0), loading = ref(false), error = ref('')
async function load(offset = 0) {
  loading.value = true; error.value = ''
  try { const result = await api<Page<Audit>>(`/audit-logs?page=${page.value + offset}&page_size=25`); page.value += offset; rows.value = result.items; total.value = result.total }
  catch (cause) { error.value = cause instanceof Error ? cause.message : 'Audit gagal dimuat.' }
  finally { loading.value = false }
}
onMounted(() => void load())
function localDate(value: string) { return new Intl.DateTimeFormat('id-ID', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Jakarta' }).format(new Date(value)) }
</script>
<template>
  <div class="page-intro compact"><p class="eyebrow">Administrasi</p><h1>Riwayat aktivitas</h1><p class="lead">Catatan akses dan perubahan konfigurasi PILAR. Waktu ditampilkan dalam WIB.</p></div>
  <p v-if="error" role="alert" class="error-message">{{ error }}</p><p v-if="loading" role="status">Memuat riwayat…</p>
  <section class="service-panel"><h2>Aktivitas terbaru</h2><p v-if="!loading && !rows.length" class="form-note">Belum ada aktivitas.</p><ul class="record-list"><li v-for="row in rows" :key="row.id"><div><strong>{{ actionNames[row.action] || row.action }}</strong><p class="record-meta">{{ entityNames[row.entity_type] || row.entity_type }} · {{ localDate(row.created_at) }}</p><p class="record-meta">ID permintaan: {{ row.request_id }}</p></div></li></ul><div class="pagination"><Button label="Sebelumnya" :disabled="loading || page === 1" @click="load(-1)" /><span>Halaman {{ page }}</span><Button label="Berikutnya" :disabled="loading || page * 25 >= total" @click="load(1)" /></div></section>
</template>
