<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import { api, jsonBody } from '../api/client'
import { flattenRegions, levelNames, type RegionNode, type RegionRow } from '../api/types'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const regions = ref<RegionRow[]>([])
const selected = ref<RegionRow | null>(null)
const selectedDistrictId = ref('')
const selectedVillageId = ref('')
const dialogOpen = ref(false)
const busy = ref(false)
const error = ref('')
const dialogError = ref('')
const notice = ref('')

const parentId = ref('')
const level = ref('CITY')
const code = ref('')
const name = ref('')
const editedName = ref('')
const editedCode = ref('')
const editedParent = ref('')

interface Preview {
  file_hash: string
  create_count: number
  unchanged_count: number
  errors: { row: number; message: string }[]
  rows: { row: number; path: string; name: string; action: string }[]
}
const fileData = ref('')
const preview = ref<Preview | null>(null)

const districts = computed(() => regions.value.filter((r) => r.level === 'DISTRICT'))
const villages = computed(() =>
  regions.value.filter((r) => r.level === 'VILLAGE' && (!selectedDistrictId.value || r.parent_id === selectedDistrictId.value)),
)
const hasFilter = computed(() => Boolean(selectedDistrictId.value || selectedVillageId.value))
const filteredRegions = computed(() => {
  const rootId = selectedVillageId.value || selectedDistrictId.value
  if (!rootId) return []
  const allowed = new Set<string>([rootId])
  for (const row of regions.value) {
    if (row.parent_id && allowed.has(row.parent_id)) {
      allowed.add(row.id)
    }
  }
  const result = regions.value.filter((r) => allowed.has(r.id))
  const minDepth = result[0]?.depth ?? 0
  return result.map((r) => ({ ...r, depth: Math.max(0, r.depth - minDepth) }))
})

function onDistrictChange() {
  if (selectedVillageId.value) {
    const village = regions.value.find((r) => r.id === selectedVillageId.value)
    if (village && selectedDistrictId.value && village.parent_id !== selectedDistrictId.value) {
      selectedVillageId.value = ''
    }
  }
}

function resetFilter() {
  selectedDistrictId.value = ''
  selectedVillageId.value = ''
}

function parentName(id: string | null) {
  if (!id) return '—'
  return regions.value.find((r) => r.id === id)?.name || '—'
}

async function load() {
  regions.value = flattenRegions(await api<RegionNode[]>('/regions/tree'))
}

async function perform(action: () => Promise<void>, inDialog = false) {
  busy.value = true
  error.value = ''
  dialogError.value = ''
  notice.value = ''
  try {
    await action()
  } catch (cause) {
    const msg = cause instanceof Error ? cause.message : 'Permintaan tidak berhasil.'
    if (inDialog) dialogError.value = msg
    else error.value = msg
  } finally {
    busy.value = false
  }
}

onMounted(() => void perform(load))

function openCreate() {
  selected.value = null
  dialogError.value = ''
  level.value = 'CITY'
  parentId.value = ''
  code.value = ''
  name.value = ''
  dialogOpen.value = true
}

function openEdit(region: RegionRow) {
  selected.value = region
  dialogError.value = ''
  editedName.value = region.name
  editedCode.value = region.code
  editedParent.value = region.parent_id || ''
  dialogOpen.value = true
}

async function create() {
  await perform(async () => {
    await api('/regions', {
      method: 'POST',
      ...jsonBody({ parent_id: parentId.value || null, level: level.value, code: code.value, name: name.value }),
    })
    code.value = ''
    name.value = ''
    dialogOpen.value = false
    await load()
    notice.value = 'Wilayah berhasil ditambahkan.'
  }, true)
}

async function patch(payload: object) {
  if (!selected.value) return
  await perform(async () => {
    await api(`/regions/${selected.value!.id}`, { method: 'PATCH', ...jsonBody(payload) })
    selected.value = null
    dialogOpen.value = false
    await load()
    notice.value = 'Perubahan wilayah berhasil disimpan.'
  }, true)
}

async function readFile(event: Event) {
  fileData.value = ''
  preview.value = null
  error.value = ''
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  if (file.size > 2 * 1024 * 1024) {
    error.value = 'Ukuran file maksimal 2 MB.'
    return
  }
  await perform(async () => {
    const buffer = new Uint8Array(await file.arrayBuffer())
    let binary = ''
    for (const byte of buffer) binary += String.fromCharCode(byte)
    fileData.value = btoa(binary)
    preview.value = await api<Preview>('/regions/import/preview', { method: 'POST', ...jsonBody({ file_base64: fileData.value }) })
  })
}

async function commitImport() {
  if (!preview.value) return
  await perform(async () => {
    const result = await api<Preview>('/regions/import/commit', {
      method: 'POST',
      ...jsonBody({ file_base64: fileData.value, file_hash: preview.value!.file_hash }),
    })
    preview.value = null
    fileData.value = ''
    await load()
    notice.value = `${result.create_count} wilayah berhasil diimpor.`
  })
}

async function downloadTemplate() {
  await perform(async () => {
    // The template is protected; use the shared client to obtain an authenticated download below.
    const content = await api<{ file_base64: string }>('/regions/import/template')
    const bytes = Uint8Array.from(atob(content.file_base64), (c) => c.charCodeAt(0))
    const url = URL.createObjectURL(new Blob([bytes], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'template-wilayah.xlsx'
    link.click()
    URL.revokeObjectURL(url)
  })
}
</script>

<template>
  <div class="page-intro compact">
    <p class="eyebrow">Administrasi wilayah</p>
    <h1>Master wilayah</h1>
    <p class="lead">Hierarki kota, kecamatan, kelurahan, RW, dan RT sesuai penugasan Anda.</p>
  </div>

  <p v-if="error" role="alert" class="error-message">{{ error }}</p>
  <p v-if="notice" role="status" class="success-message">{{ notice }}</p>
  <p v-if="busy && !dialogOpen" role="status">Memproses permintaan…</p>

  <section class="service-panel">
    <div class="panel-toolbar">
      <h2>Hierarki wilayah</h2>
      <div v-if="auth.can('regions.manage')" class="panel-toolbar-actions">
        <Button label="Tambahkan wilayah" :disabled="busy" @click="openCreate" />
      </div>
    </div>

    <div class="filter-row">
      <div>
        <label for="filter-district">Kecamatan</label>
        <select id="filter-district" v-model="selectedDistrictId" :disabled="busy" @change="onDistrictChange">
          <option value="">Pilih kecamatan…</option>
          <option v-for="d in districts" :key="d.id" :value="d.id">{{ d.name }}</option>
        </select>
      </div>
      <div>
        <label for="filter-village">Kelurahan</label>
        <select id="filter-village" v-model="selectedVillageId" :disabled="busy">
          <option value="">{{ selectedDistrictId ? 'Semua kelurahan di kecamatan ini' : 'Pilih kelurahan…' }}</option>
          <option v-for="v in villages" :key="v.id" :value="v.id">{{ v.name }}</option>
        </select>
      </div>
      <Button v-if="hasFilter" label="Reset filter" severity="secondary" :disabled="busy" @click="resetFilter" />
    </div>

    <div class="table-wrap">
      <DataTable :value="filteredRegions" dataKey="id" stripedRows :loading="busy && !dialogOpen" tableStyle="min-width: 42rem">
        <template #empty>
          <p class="form-note">
            {{
              hasFilter
                ? 'Belum ada wilayah yang tersedia untuk filter ini.'
                : 'Pilih kecamatan atau kelurahan terlebih dahulu untuk menampilkan data wilayah.'
            }}
          </p>
        </template>
        <Column field="name" header="Nama wilayah">
          <template #body="{ data }">
            <span class="region-depth-label" :style="{ paddingInlineStart: `${data.depth * 14}px` }">
              <strong>{{ data.name }}</strong>
            </span>
          </template>
        </Column>
        <Column field="level" header="Jenjang">
          <template #body="{ data }">{{ levelNames[data.level] || data.level }}</template>
        </Column>
        <Column field="code" header="Kode" />
        <Column field="parent_id" header="Induk">
          <template #body="{ data }">{{ parentName(data.parent_id) }}</template>
        </Column>
        <Column field="active" header="Status">
          <template #body="{ data }">
            <span class="status-pill" :class="data.active ? 'is-active' : 'is-inactive'">
              {{ data.active ? 'Aktif' : 'Tidak aktif' }}
            </span>
          </template>
        </Column>
        <Column v-if="auth.can('regions.manage')" header="Aksi">
          <template #body="{ data }">
            <div class="table-actions">
              <Button label="Kelola wilayah" severity="secondary" :disabled="busy" @click="openEdit(data)" />
            </div>
          </template>
        </Column>
      </DataTable>
    </div>
  </section>

  <Dialog
    v-model:visible="dialogOpen"
    modal
    :draggable="false"
    :closable="!busy"
    :header="selected ? `Kelola ${selected.name}` : 'Tambahkan wilayah'"
    :style="{ width: 'min(92vw, 560px)' }"
  >
    <p v-if="dialogError" role="alert" class="error-message">{{ dialogError }}</p>

    <form v-if="!selected" class="admin-form dialog-form" @submit.prevent="create">
      <label for="region-level">Jenjang</label>
      <select id="region-level" v-model="level" :disabled="busy">
        <option value="CITY">Kota</option>
        <option value="DISTRICT">Kecamatan</option>
        <option value="VILLAGE">Kelurahan</option>
        <option value="RW">RW</option>
        <option value="RT">RT</option>
      </select>

      <label for="region-parent">Induk wilayah</label>
      <select id="region-parent" v-model="parentId" :disabled="busy">
        <option value="">Tanpa induk (kota)</option>
        <option v-for="region in regions.filter((r) => r.active)" :key="region.id" :value="region.id">
          {{ levelNames[region.level] || region.level }} · {{ region.name }}
        </option>
      </select>

      <label for="region-code">Kode wilayah</label>
      <input id="region-code" v-model="code" required maxlength="64" pattern="[A-Za-z0-9_.\-]+" :disabled="busy" />

      <label for="region-name">Nama wilayah</label>
      <input id="region-name" v-model="name" required maxlength="200" :disabled="busy" />

      <div class="dialog-actions">
        <Button type="button" label="Batal" severity="secondary" :disabled="busy" @click="dialogOpen = false" />
        <Button type="submit" label="Simpan wilayah" :disabled="busy" />
      </div>
    </form>

    <form
      v-else
      class="admin-form dialog-form"
      @submit.prevent="patch({ name: editedName, code: editedCode, parent_id: editedParent || null })"
    >
      <label for="edit-region-name">Nama wilayah</label>
      <input id="edit-region-name" v-model="editedName" required maxlength="200" :disabled="busy" />

      <label for="edit-region-code">Kode wilayah</label>
      <input id="edit-region-code" v-model="editedCode" required maxlength="64" :disabled="busy" />

      <label for="edit-region-parent">Induk wilayah</label>
      <select id="edit-region-parent" v-model="editedParent" :disabled="busy">
        <option value="">Tanpa induk</option>
        <option v-for="region in regions.filter((r) => r.id !== selected?.id)" :key="region.id" :value="region.id">
          {{ levelNames[region.level] || region.level }} · {{ region.name }}
        </option>
      </select>

      <p class="form-note">Wilayah tidak dihapus. Untuk menonaktifkan, tangani penugasan dan wilayah anak aktif terlebih dahulu.</p>

      <div class="dialog-actions">
        <Button type="button" label="Batal" severity="secondary" :disabled="busy" @click="dialogOpen = false" />
        <Button
          type="button"
          :label="selected.active ? 'Nonaktifkan wilayah' : 'Aktifkan wilayah'"
          severity="secondary"
          :disabled="busy"
          @click="patch({ active: !selected.active })"
        />
        <Button type="submit" label="Simpan perubahan" :disabled="busy" />
      </div>
    </form>
  </Dialog>

  <section v-if="auth.can('regions.manage')" class="service-panel selection-panel">
    <h2>Impor wilayah dari Excel</h2>
    <p class="form-note">Gunakan sheet Wilayah pada template. Kolom parent_path berisi urutan kode induk dipisahkan garis miring. File maksimal 2 MB dan 5.000 baris.</p>
    <div class="row-actions">
      <Button label="Unduh template" severity="secondary" :disabled="busy" @click="downloadTemplate" />
    </div>
    <label class="file-label" for="region-workbook">Pilih workbook wilayah (.xlsx)</label>
    <input id="region-workbook" type="file" accept=".xlsx" :disabled="busy" @change="readFile" />
    <div v-if="preview" class="import-preview">
      <p role="status">{{ preview.create_count }} wilayah baru, {{ preview.unchanged_count }} wilayah sudah sesuai.</p>
      <ul v-if="preview.errors.length" class="error-message">
        <li v-for="item in preview.errors" :key="item.row">Baris {{ item.row }}: {{ item.message }}</li>
      </ul>
      <ul class="record-list">
        <li v-for="row in preview.rows.slice(0, 30)" :key="row.row">
          <span>Baris {{ row.row }} · {{ row.path }} · {{ row.name }}</span>
          <span>{{ row.action === 'create' ? 'Baru' : 'Tetap' }}</span>
        </li>
      </ul>
      <p v-if="preview.rows.length > 30" class="form-note">Menampilkan 30 dari {{ preview.rows.length }} baris valid.</p>
      <Button label="Impor wilayah" :disabled="busy || preview.errors.length > 0" @click="commitImport" />
    </div>
  </section>
</template>
