<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import { api, jsonBody } from '../api/client'
import { allPages, errorMessage, type City, type Master } from '../features/instruments/types'

const cities = ref<City[]>([])
const city = ref('')
const kind = ref('categories')
const items = ref<Master[]>([])
const categories = ref<Master[]>([])
const selected = ref<Master | null>(null)
const dialogOpen = ref(false)

const code = ref('')
const name = ref('')
const parent = ref('')
const editedName = ref('')
const busy = ref(false)
const error = ref('')
const dialogError = ref('')
const notice = ref('')

const names: Record<string, string> = { categories: 'Kategori', subcategories: 'Subkategori', units: 'Satuan' }

function categoryName(id?: string) {
  if (!id) return '—'
  return categories.value.find((c) => c.id === id)?.name || '—'
}

async function perform(action: () => Promise<void>, inDialog = false) {
  busy.value = true
  error.value = ''
  dialogError.value = ''
  notice.value = ''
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
  selected.value = null
  parent.value = ''
  if (!city.value) {
    items.value = []
    return
  }
  const suffix = `?owner_city_id=${city.value}`
  const [data, cats] = await Promise.all([allPages<Master>(`/${kind.value}${suffix}`), allPages<Master>(`/categories${suffix}`)])
  items.value = data
  categories.value = cats
}

onMounted(() =>
  void perform(async () => {
    cities.value = await api<City[]>('/metadata/cities')
    city.value = cities.value[0]?.id || ''
    await load()
  }),
)

function openCreate() {
  selected.value = null
  dialogError.value = ''
  parent.value = ''
  code.value = ''
  name.value = ''
  dialogOpen.value = true
}

function openEdit(item: Master) {
  selected.value = item
  dialogError.value = ''
  editedName.value = item.name
  dialogOpen.value = true
}

async function create() {
  await perform(async () => {
    await api(`/${kind.value}`, {
      method: 'POST',
      ...jsonBody({
        owner_city_id: city.value,
        code: code.value,
        name: name.value,
        ...(kind.value === 'subcategories' ? { category_id: parent.value } : {}),
      }),
    })
    code.value = ''
    name.value = ''
    dialogOpen.value = false
    await load()
    notice.value = 'Metadata berhasil ditambahkan.'
  }, true)
}

async function patch(active?: boolean) {
  if (!selected.value) return
  await perform(async () => {
    await api(`/${kind.value}/${selected.value!.id}`, {
      method: 'PATCH',
      ...jsonBody(active === undefined ? { name: editedName.value } : { active }),
    })
    dialogOpen.value = false
    await load()
    notice.value = 'Perubahan metadata berhasil disimpan.'
  }, true)
}
</script>

<template>
  <div class="page-intro compact">
    <p class="eyebrow">Instrumen pendataan</p>
    <h1>Master metadata</h1>
    <p class="lead">Kelola kategori, subkategori, dan satuan. Snapshot instrumen published tetap mempertahankan label aslinya.</p>
  </div>

  <nav class="section-nav" aria-label="Administrasi instrumen">
    <RouterLink to="/admin/pertanyaan">Bank pertanyaan</RouterLink>
    <RouterLink to="/admin/instrumen">Daftar instrumen</RouterLink>
  </nav>

  <p v-if="error" role="alert" class="error-message">{{ error }}</p>
  <p v-if="notice" role="status" class="success-message">{{ notice }}</p>
  <p v-if="busy && !dialogOpen" role="status">Memuat atau menyimpan metadata…</p>

  <div class="filter-row">
    <div>
      <label for="metadata-city">Kota pengelola</label>
      <select id="metadata-city" v-model="city" :disabled="busy" @change="perform(load)">
        <option v-for="c in cities" :key="c.id" :value="c.id">{{ c.name }}</option>
      </select>
    </div>
    <div>
      <label for="metadata-kind">Jenis metadata</label>
      <select id="metadata-kind" v-model="kind" :disabled="busy" @change="perform(load)">
        <option v-for="(label, value) in names" :key="value" :value="value">{{ label }}</option>
      </select>
    </div>
  </div>

  <section class="service-panel">
    <div class="panel-toolbar">
      <h2>Daftar {{ names[kind]?.toLowerCase() }}</h2>
      <div class="panel-toolbar-actions">
        <Button :label="`Tambahkan ${names[kind]?.toLowerCase()}`" :disabled="busy || !city" @click="openCreate" />
      </div>
    </div>

    <div class="table-wrap">
      <DataTable :value="items" dataKey="id" stripedRows :loading="busy && !dialogOpen" tableStyle="min-width: 36rem">
        <template #empty>
          <p class="form-note">Belum ada metadata.</p>
        </template>
        <Column field="name" header="Nama metadata">
          <template #body="{ data }">
            <strong>{{ data.name }}</strong>
          </template>
        </Column>
        <Column field="code" header="Kode permanen" />
        <Column v-if="kind === 'subcategories'" field="category_id" header="Kategori induk">
          <template #body="{ data }">{{ categoryName(data.category_id) }}</template>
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
              <Button label="Kelola metadata" severity="secondary" :disabled="busy" @click="openEdit(data)" />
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
    :header="selected ? `Kelola ${selected.name}` : `Tambahkan ${names[kind]?.toLowerCase()}`"
    :style="{ width: 'min(92vw, 520px)' }"
  >
    <p v-if="dialogError" role="alert" class="error-message">{{ dialogError }}</p>

    <form v-if="!selected" class="admin-form dialog-form" @submit.prevent="create">
      <template v-if="kind === 'subcategories'">
        <label for="metadata-parent">Kategori induk</label>
        <select id="metadata-parent" v-model="parent" required :disabled="busy">
          <option disabled value="">Pilih kategori</option>
          <option v-for="c in categories.filter((c) => c.active)" :key="c.id" :value="c.id">{{ c.name }}</option>
        </select>
      </template>

      <label for="metadata-code">Kode permanen</label>
      <input id="metadata-code" v-model="code" required maxlength="64" pattern="[A-Za-z0-9_.\-]+" :disabled="busy" />

      <label for="metadata-name">Nama metadata</label>
      <input id="metadata-name" v-model="name" required :maxlength="kind === 'units' ? 100 : 200" :disabled="busy" />

      <div class="dialog-actions">
        <Button type="button" label="Batal" severity="secondary" :disabled="busy" @click="dialogOpen = false" />
        <Button type="submit" label="Tambahkan metadata" :disabled="busy || !city" />
      </div>
    </form>

    <form v-else class="admin-form dialog-form" @submit.prevent="patch()">
      <label for="metadata-edited-name">Nama metadata baru</label>
      <input
        id="metadata-edited-name"
        v-model="editedName"
        required
        :maxlength="kind === 'units' ? 100 : 200"
        :disabled="busy"
      />

      <div class="dialog-actions">
        <Button type="button" label="Batal" severity="secondary" :disabled="busy" @click="dialogOpen = false" />
        <Button
          type="button"
          :label="selected.active ? 'Nonaktifkan metadata' : 'Aktifkan metadata'"
          severity="secondary"
          :disabled="busy"
          @click="patch(!selected.active)"
        />
        <Button label="Simpan nama metadata" type="submit" :disabled="busy" />
      </div>
    </form>
  </Dialog>
</template>
