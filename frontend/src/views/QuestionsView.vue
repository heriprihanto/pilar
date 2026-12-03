<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import MetadataEditor from '../components/MetadataEditor.vue'
import { api, jsonBody } from '../api/client'
import type { Page } from '../api/types'
import {
  allPages,
  answerNames,
  editableMetadata,
  emptyMetadata,
  errorMessage,
  type City,
  type Master,
  type Question,
  type QuestionDetail,
} from '../features/instruments/types'

const cities = ref<City[]>([])
const city = ref('')
const categories = ref<Master[]>([])
const subcategories = ref<Master[]>([])
const units = ref<Master[]>([])
const questions = ref<Question[]>([])
const selected = ref<QuestionDetail | null>(null)
const dialogOpen = ref(false)
const form = ref(emptyMetadata())
const manualCode = ref('')
const page = ref(1)
const total = ref(0)
const busy = ref(false)
const error = ref('')
const dialogError = ref('')
const notice = ref('')
const dialogNotice = ref('')

interface ImportResult {
  file_hash: string
  create_count: number
  unchanged_count: number
  errors: { row: number; message: string }[]
  rows: { row: number; category: string; source_number: number; question_text: string; warnings: string[] }[]
}
const filename = ref('')
const fileData = ref('')
const importResult = ref<ImportResult | null>(null)

async function perform(action: () => Promise<void>, inDialog = false) {
  busy.value = true
  error.value = ''
  notice.value = ''
  dialogError.value = ''
  dialogNotice.value = ''
  try {
    await action()
  } catch (cause) {
    const msg = errorMessage(cause)
    if (inDialog) dialogError.value = msg
    else error.value = msg
  } finally {
    busy.value = false
  }
}

async function load() {
  if (!city.value) return
  const suffix = `?owner_city_id=${city.value}`
  const [cats, subs, allUnits, data] = await Promise.all([
    allPages<Master>('/categories' + suffix),
    allPages<Master>('/subcategories' + suffix),
    allPages<Master>('/units' + suffix),
    api<Page<Question>>(`/questions${suffix}&page=${page.value}&page_size=20`),
  ])
  categories.value = cats
  subcategories.value = subs
  units.value = allUnits
  questions.value = data.items
  total.value = data.total
}

onMounted(() =>
  void perform(async () => {
    cities.value = await api<City[]>('/metadata/cities')
    city.value = cities.value[0]?.id || ''
    await load()
  }),
)

async function changeCity() {
  selected.value = null
  dialogOpen.value = false
  form.value = emptyMetadata()
  page.value = 1
  importResult.value = null
  fileData.value = ''
  await perform(load)
}

async function selectQuestion(q: Question) {
  await perform(async () => {
    selected.value = await api<QuestionDetail>(`/questions/${q.id}`)
    form.value = editableMetadata(selected.value.latest_version)
    dialogOpen.value = true
  })
}

function newQuestion() {
  selected.value = null
  form.value = emptyMetadata()
  manualCode.value = ''
  notice.value = ''
  dialogError.value = ''
  dialogNotice.value = ''
  dialogOpen.value = true
}

async function save() {
  await perform(async () => {
    const result = selected.value
      ? await api<QuestionDetail>(`/questions/${selected.value.id}/versions`, { method: 'POST', ...jsonBody(form.value) })
      : await api<QuestionDetail>('/questions', {
          method: 'POST',
          ...jsonBody({ ...form.value, owner_city_id: city.value, ...(manualCode.value ? { code: manualCode.value } : {}) }),
        })
    selected.value = result
    form.value = editableMetadata(result.latest_version)
    await load()
    dialogNotice.value = 'Versi pertanyaan berhasil disimpan. Versi sebelumnya tetap utuh.'
  }, true)
}

async function toggle() {
  if (!selected.value) return
  await perform(async () => {
    await api(`/questions/${selected.value!.id}`, { method: 'PATCH', ...jsonBody({ active: !selected.value!.active }) })
    selected.value = await api<QuestionDetail>(`/questions/${selected.value!.id}`)
    await load()
    dialogNotice.value = 'Status pertanyaan berhasil disimpan.'
  }, true)
}

async function readFile(event: Event) {
  importResult.value = null
  fileData.value = ''
  filename.value = ''
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  if (file.size > 2 * 1024 * 1024) {
    error.value = 'File maksimal 2 MB.'
    return
  }
  await perform(async () => {
    filename.value = file.name
    let binary = ''
    for (const byte of new Uint8Array(await file.arrayBuffer())) binary += String.fromCharCode(byte)
    fileData.value = btoa(binary)
    importResult.value = await api<ImportResult>('/imports/questions/preview', {
      method: 'POST',
      ...jsonBody({ owner_city_id: city.value, filename: filename.value, file_base64: fileData.value }),
    })
  })
}

async function commitImport() {
  if (!importResult.value) return
  await perform(async () => {
    const result = await api<ImportResult>('/imports/questions/commit', {
      method: 'POST',
      ...jsonBody({
        owner_city_id: city.value,
        filename: filename.value,
        file_base64: fileData.value,
        file_hash: importResult.value!.file_hash,
      }),
    })
    importResult.value = null
    fileData.value = ''
    page.value = 1
    await load()
    notice.value = `${result.create_count} draft baru disimpan; ${result.unchanged_count} baris sudah sesuai. Tidak ada instrumen yang dipublikasikan.`
  })
}

async function nextPage(offset: number) {
  await perform(async () => {
    page.value += offset
    await load()
  })
}
</script>

<template>
  <div class="page-intro compact">
    <p class="eyebrow">Instrumen pendataan</p>
    <h1>Bank pertanyaan</h1>
    <p class="lead">Simpan definisi, tipe jawaban, dan opsi sebagai versi. Tinjau setiap kandidat sumber sebelum digunakan untuk publish.</p>
  </div>

  <nav class="section-nav" aria-label="Administrasi instrumen">
    <RouterLink to="/admin/metadata">Master metadata</RouterLink>
    <RouterLink to="/admin/instrumen">Daftar instrumen</RouterLink>
  </nav>

  <p v-if="error" role="alert" class="error-message">{{ error }}</p>
  <p v-if="notice" role="status" class="success-message">{{ notice }}</p>
  <p v-if="busy && !dialogOpen" role="status">Memuat atau menyimpan pertanyaan…</p>

  <div class="filter-row">
    <div>
      <label for="questions-city">Kota pengelola</label>
      <select id="questions-city" v-model="city" :disabled="busy" @change="changeCity">
        <option v-for="c in cities" :key="c.id" :value="c.id">{{ c.name }}</option>
      </select>
    </div>
  </div>

  <section class="service-panel">
    <div class="panel-toolbar">
      <h2>Daftar pertanyaan</h2>
      <div class="panel-toolbar-actions">
        <Button label="Buat pertanyaan baru" :disabled="busy || !city" @click="newQuestion" />
      </div>
    </div>

    <div class="table-wrap">
      <DataTable :value="questions" dataKey="id" stripedRows :loading="busy && !dialogOpen" tableStyle="min-width: 48rem">
        <template #empty>
          <p class="form-note">Belum ada pertanyaan. Impor sumber atau tambahkan metadata baru.</p>
        </template>
        <Column field="latest_version.question_text" header="Pertanyaan">
          <template #body="{ data }">
            <strong>{{ data.latest_version.question_text }}</strong>
            <span class="table-cell-sub">{{ data.code }}</span>
          </template>
        </Column>
        <Column field="latest_version.answer_type" header="Tipe jawaban">
          <template #body="{ data }">{{ answerNames[data.latest_version.answer_type as keyof typeof answerNames] }}</template>
        </Column>
        <Column field="latest_version.version" header="Versi">
          <template #body="{ data }">v{{ data.latest_version.version }}</template>
        </Column>
        <Column field="latest_version.reviewed" header="Tinjauan">
          <template #body="{ data }">
            <span class="status-pill" :class="data.latest_version.reviewed ? 'is-active' : 'is-warning'">
              {{ data.latest_version.reviewed ? 'Ditinjau' : 'Kandidat draft' }}
            </span>
          </template>
        </Column>
        <Column field="active" header="Status">
          <template #body="{ data }">
            <span class="status-pill" :class="data.active ? 'is-active' : 'is-inactive'">
              {{ data.active ? 'Aktif' : 'Tidak aktif' }}
            </span>
          </template>
        </Column>
        <Column header="Aksi">
          <template #body="{ data }">
            <div class="table-actions">
              <Button label="Tinjau pertanyaan" severity="secondary" :disabled="busy" @click="selectQuestion(data)" />
            </div>
          </template>
        </Column>
      </DataTable>
    </div>

    <div class="pagination">
      <Button label="Sebelumnya" severity="secondary" :disabled="busy || page === 1" @click="nextPage(-1)" />
      <span>Halaman {{ page }}</span>
      <Button label="Berikutnya" severity="secondary" :disabled="busy || page * 20 >= total" @click="nextPage(1)" />
    </div>
  </section>

  <section class="service-panel selection-panel">
    <h2>Impor sumber sebagai draft</h2>
    <p class="form-note">
      Workbook hanya memakai sheet Semua Pertanyaan; sheet kategori tidak diimpor ulang. Definisi asli tetap disimpan. Kandidat integer nonnegatif/SUM wajib ditinjau, terutama referensi Bandung, program, dan tanggal sumber.
    </p>
    <label class="file-label" for="question-source">Pilih workbook atau JSON sumber</label>
    <input id="question-source" type="file" accept=".xlsx,.json" :disabled="busy || !city" @change="readFile" />
    <div v-if="importResult" class="import-preview">
      <p role="status">{{ importResult.create_count }} draft baru, {{ importResult.unchanged_count }} baris identik.</p>
      <ul v-if="importResult.errors.length" class="error-message">
        <li v-for="item in importResult.errors" :key="item.row">Baris {{ item.row }}: {{ item.message }}</li>
      </ul>
      <ul class="record-list">
        <li v-for="row in importResult.rows.slice(0, 10)" :key="row.row">
          <strong>{{ row.category }} · {{ row.source_number }}</strong>
          <p>{{ row.question_text }}</p>
          <p v-for="warning in row.warnings" :key="warning" class="form-note">{{ warning }}</p>
        </li>
      </ul>
      <p v-if="importResult.rows.length > 10" class="form-note">Menampilkan 10 dari {{ importResult.rows.length }} baris valid. Semua baris diperiksa backend.</p>
      <Button label="Impor sebagai draft" :disabled="busy || importResult.errors.length > 0" @click="commitImport" />
    </div>
  </section>

  <Dialog
    v-model:visible="dialogOpen"
    modal
    :draggable="false"
    :closable="!busy"
    :header="selected ? 'Buat versi pertanyaan berikutnya' : 'Pertanyaan baru'"
    :style="{ width: 'min(94vw, 840px)' }"
  >
    <p v-if="dialogError" role="alert" class="error-message">{{ dialogError }}</p>
    <p v-if="dialogNotice" role="status" class="success-message">{{ dialogNotice }}</p>
    <p v-if="selected" class="form-note">Kode permanen {{ selected.code }}. Versi baru mempertahankan seluruh versi lama.</p>

    <details v-if="selected?.source" class="source-detail">
      <summary>Definisi sumber asli</summary>
      <dl>
        <div v-for="(value, key) in selected.source.original" :key="key">
          <dt>{{ key }}</dt>
          <dd>{{ value }}</dd>
        </div>
      </dl>
      <p v-for="source in selected.source.imports || []" :key="source.file_hash" class="record-meta">
        {{ source.filename }} · baris {{ source.row_number }} · SHA-256 {{ source.file_hash }}
      </p>
    </details>

    <form class="admin-form dialog-form" @submit.prevent="save">
      <template v-if="!selected">
        <label for="manual-question-code">Kode permanen (opsional)</label>
        <input id="manual-question-code" v-model="manualCode" maxlength="64" pattern="[A-Za-z0-9_.\-]+" :disabled="busy" />
        <p class="form-note">Kosongkan untuk kode unik otomatis yang tidak bergantung urutan tampilan.</p>
      </template>

      <MetadataEditor v-model="form" :categories="categories" :subcategories="subcategories" :units="units" :disabled="busy" />

      <div class="dialog-actions">
        <Button type="button" label="Tutup" severity="secondary" :disabled="busy" @click="dialogOpen = false" />
        <Button
          v-if="selected"
          type="button"
          :label="selected.active ? 'Nonaktifkan pertanyaan' : 'Aktifkan pertanyaan'"
          severity="secondary"
          :disabled="busy"
          @click="toggle"
        />
        <Button type="submit" :label="selected ? 'Simpan versi baru' : 'Simpan pertanyaan'" :disabled="busy || !city" />
      </div>
    </form>

    <template v-if="selected">
      <hr class="dialog-divider" />
      <h3 class="section-subtitle" style="margin-top: 0">Riwayat versi</h3>
      <ul class="record-list">
        <li v-for="version in selected.versions" :key="version.id">
          <strong>Versi {{ version.version }} · {{ version.reviewed ? 'Ditinjau' : 'Kandidat draft' }}</strong>
          <p>{{ version.question_text }}</p>
          <details>
            <summary>Lihat definisi versi</summary>
            <p>{{ version.operational_definition }}</p>
            <p>{{ answerNames[version.answer_type] }} · {{ version.aggregation_type }}</p>
          </details>
        </li>
      </ul>
    </template>
  </Dialog>
</template>
