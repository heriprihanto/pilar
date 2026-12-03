<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import { api, jsonBody } from '../api/client'
import type { Page } from '../api/types'
import { errorMessage, type City, type Instrument } from '../features/instruments/types'

const router = useRouter()
const cities = ref<City[]>([])
const city = ref('')
const items = ref<Instrument[]>([])
const busy = ref(false)
const error = ref('')
const dialogError = ref('')
const dialogOpen = ref(false)
const page = ref(1)
const total = ref(0)
const code = ref('')
const name = ref('')

async function perform(action: () => Promise<void>, inDialog = false) {
  busy.value = true
  error.value = ''
  dialogError.value = ''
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
  const result = await api<Page<Instrument>>(`/instruments?owner_city_id=${city.value}&page=${page.value}&page_size=20`)
  items.value = result.items
  total.value = result.total
}

onMounted(() =>
  void perform(async () => {
    cities.value = await api<City[]>('/metadata/cities')
    city.value = cities.value[0]?.id || ''
    await load()
  }),
)

function openCreate() {
  dialogError.value = ''
  code.value = ''
  name.value = ''
  dialogOpen.value = true
}

async function create() {
  await perform(async () => {
    const item = await api<Instrument>('/instruments', {
      method: 'POST',
      ...jsonBody({ owner_city_id: city.value, code: code.value, name: name.value }),
    })
    dialogOpen.value = false
    await router.push(`/admin/instrumen/${item.id}`)
  }, true)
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
    <h1>Daftar instrumen</h1>
    <p class="lead">Susun versi pertanyaan dan aturan, uji contoh jawaban, lalu publish instrumen yang sudah ditinjau.</p>
  </div>

  <nav class="section-nav" aria-label="Administrasi instrumen">
    <RouterLink to="/admin/pertanyaan">Bank pertanyaan</RouterLink>
    <RouterLink to="/admin/metadata">Master metadata</RouterLink>
  </nav>

  <p v-if="error" role="alert" class="error-message">{{ error }}</p>
  <p v-if="busy && !dialogOpen" role="status">Memuat atau menyimpan instrumen…</p>

  <div class="filter-row">
    <div>
      <label for="instruments-city">Kota pengelola</label>
      <select id="instruments-city" v-model="city" :disabled="busy" @change="page = 1; perform(load)">
        <option v-for="c in cities" :key="c.id" :value="c.id">{{ c.name }}</option>
      </select>
    </div>
  </div>

  <section class="service-panel">
    <div class="panel-toolbar">
      <h2>Versi instrumen</h2>
      <div class="panel-toolbar-actions">
        <Button label="Buat instrumen baru" :disabled="busy || !city" @click="openCreate" />
      </div>
    </div>

    <div class="table-wrap">
      <DataTable :value="items" dataKey="id" stripedRows :loading="busy && !dialogOpen" tableStyle="min-width: 40rem">
        <template #empty>
          <p class="form-note">Belum ada instrumen.</p>
        </template>
        <Column field="name" header="Nama instrumen">
          <template #body="{ data }">
            <strong>{{ data.name }}</strong>
          </template>
        </Column>
        <Column field="code" header="Kode permanen" />
        <Column field="version" header="Versi">
          <template #body="{ data }">v{{ data.version }}</template>
        </Column>
        <Column field="status" header="Status">
          <template #body="{ data }">
            <span class="status-pill" :class="data.status === 'PUBLISHED' ? 'is-active' : 'is-warning'">
              {{ data.status === 'PUBLISHED' ? 'Published — terkunci' : 'Draft' }}
            </span>
          </template>
        </Column>
        <Column header="Aksi">
          <template #body="{ data }">
            <div class="table-actions">
              <RouterLink class="text-link" style="margin-top: 0; padding: 6px 0" :to="`/admin/instrumen/${data.id}`">
                {{ data.status === 'PUBLISHED' ? 'Lihat instrumen' : 'Kelola instrumen' }}
              </RouterLink>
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

  <Dialog
    v-model:visible="dialogOpen"
    modal
    :draggable="false"
    :closable="!busy"
    header="Instrumen baru"
    :style="{ width: 'min(92vw, 520px)' }"
  >
    <p v-if="dialogError" role="alert" class="error-message">{{ dialogError }}</p>
    <form class="admin-form dialog-form" @submit.prevent="create">
      <label for="instrument-code">Kode instrumen permanen</label>
      <input id="instrument-code" v-model="code" required maxlength="64" pattern="[A-Za-z0-9_.\-]+" :disabled="busy" />

      <label for="instrument-name">Nama instrumen</label>
      <input id="instrument-name" v-model="name" required maxlength="200" :disabled="busy" />

      <div class="dialog-actions">
        <Button type="button" label="Batal" severity="secondary" :disabled="busy" @click="dialogOpen = false" />
        <Button label="Buat instrumen draft" type="submit" :disabled="busy || !city" />
      </div>
    </form>
  </Dialog>
</template>
