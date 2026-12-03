<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import { api, jsonBody } from '../api/client'
import { flattenRegions, type AssignmentRow, type Page, type RegionNode, type RegionRow, type RoleRow, type UserRow } from '../api/types'

const users = ref<UserRow[]>([])
const roles = ref<RoleRow[]>([])
const regions = ref<RegionRow[]>([])
const page = ref(1)
const total = ref(0)
const busy = ref(false)
const error = ref('')
const notice = ref('')
const dialogError = ref('')
const dialogNotice = ref('')

const createDialogOpen = ref(false)
const manageDialogOpen = ref(false)

const email = ref('')
const name = ref('')
const editedName = ref('')
const selected = ref<UserRow | null>(null)
const assignments = ref<AssignmentRow[]>([])
const roleCode = ref('')
const regionId = ref('')

const chosenRole = computed(() => roles.value.find((r) => r.code === roleCode.value))
const suitableRegions = computed(() =>
  regions.value.filter((r) => r.active && (chosenRole.value?.scope_level === 'ANY' || r.level === chosenRole.value?.scope_level)),
)
const message = (cause: unknown) => (cause instanceof Error ? cause.message : 'Permintaan tidak berhasil.')

async function loadUsers() {
  const data = await api<Page<UserRow>>(`/users?page=${page.value}&page_size=20`)
  users.value = data.items
  total.value = data.total
}

async function perform(action: () => Promise<void>, inDialog = false) {
  busy.value = true
  error.value = ''
  notice.value = ''
  dialogError.value = ''
  dialogNotice.value = ''
  try {
    await action()
  } catch (cause) {
    if (inDialog) dialogError.value = message(cause)
    else error.value = message(cause)
  } finally {
    busy.value = false
  }
}

onMounted(() =>
  void perform(async () => {
    const [roleData, regionData] = await Promise.all([api<RoleRow[]>('/roles'), api<RegionNode[]>('/regions/tree')])
    roles.value = roleData
    regions.value = flattenRegions(regionData)
    await loadUsers()
  }),
)

function openCreateDialog() {
  dialogError.value = ''
  dialogNotice.value = ''
  email.value = ''
  name.value = ''
  createDialogOpen.value = true
}

async function createUser() {
  await perform(async () => {
    await api('/users', { method: 'POST', ...jsonBody({ email: email.value, display_name: name.value }) })
    email.value = ''
    name.value = ''
    page.value = 1
    createDialogOpen.value = false
    await loadUsers()
    notice.value = 'Akun berhasil didaftarkan.'
  }, true)
}

async function selectUser(user: UserRow) {
  await perform(async () => {
    selected.value = user
    editedName.value = user.display_name
    assignments.value = await api<AssignmentRow[]>(`/users/${user.id}/assignments`)
    roleCode.value = ''
    regionId.value = ''
    manageDialogOpen.value = true
  })
}

async function updateUser(user: UserRow, payload: object, inDialog = false) {
  await perform(async () => {
    const result = await api<UserRow>(`/users/${user.id}`, { method: 'PATCH', ...jsonBody(payload) })
    if (selected.value?.id === result.id) {
      selected.value = result
      editedName.value = result.display_name
    }
    await loadUsers()
    if (inDialog) dialogNotice.value = 'Perubahan akun berhasil disimpan.'
    else notice.value = 'Perubahan akun berhasil disimpan.'
  }, inDialog)
}

async function assign() {
  if (!selected.value) return
  await perform(async () => {
    const id = selected.value!.id
    await api(`/users/${id}/assignments`, {
      method: 'POST',
      ...jsonBody({ role_code: roleCode.value, region_id: chosenRole.value?.scope_level === null ? null : regionId.value }),
    })
    assignments.value = await api<AssignmentRow[]>(`/users/${id}/assignments`)
    roleCode.value = ''
    regionId.value = ''
    dialogNotice.value = 'Penugasan berhasil ditambahkan.'
  }, true)
}

async function toggleAssignment(assignment: AssignmentRow) {
  if (!selected.value) return
  await perform(async () => {
    const id = selected.value!.id
    await api(`/users/${id}/assignments/${assignment.id}`, { method: 'PATCH', ...jsonBody({ active: !assignment.active }) })
    assignments.value = await api<AssignmentRow[]>(`/users/${id}/assignments`)
    dialogNotice.value = 'Status penugasan berhasil disimpan.'
  }, true)
}

async function revoke(user: UserRow) {
  await perform(async () => {
    await api(`/users/${user.id}/revoke-sessions`, { method: 'POST' })
    dialogNotice.value = 'Seluruh sesi akun telah dicabut.'
  }, true)
}

async function changePage(offset: number) {
  await perform(async () => {
    page.value += offset
    await loadUsers()
  })
}
</script>

<template>
  <div class="page-intro compact">
    <p class="eyebrow">Administrasi</p>
    <h1>Pengguna dan penugasan</h1>
    <p class="lead">Daftarkan akun Google, tetapkan role dan wilayah, serta kelola sesi pengguna.</p>
  </div>

  <p v-if="error" role="alert" class="error-message">{{ error }}</p>
  <p v-if="notice" role="status" class="success-message">{{ notice }}</p>
  <p v-if="busy && !createDialogOpen && !manageDialogOpen" role="status">Memproses permintaan…</p>

  <section class="service-panel" aria-labelledby="users-title">
    <div class="panel-toolbar">
      <h2 id="users-title">Daftar pengguna</h2>
      <div class="panel-toolbar-actions">
        <Button label="Tambah akun" :disabled="busy" @click="openCreateDialog" />
      </div>
    </div>

    <div class="table-wrap">
      <DataTable
        :value="users"
        dataKey="id"
        stripedRows
        :loading="busy && !createDialogOpen && !manageDialogOpen"
        tableStyle="min-width: 40rem"
      >
        <template #empty>
          <p class="form-note">Belum ada pengguna.</p>
        </template>
        <Column field="display_name" header="Nama tampilan">
          <template #body="{ data }">
            <strong>{{ data.display_name }}</strong>
          </template>
        </Column>
        <Column field="email" header="Email Google" />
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
              <Button label="Kelola akun" severity="secondary" :disabled="busy" @click="selectUser(data)" />
              <Button
                :label="data.active ? 'Nonaktifkan akun' : 'Aktifkan akun'"
                severity="secondary"
                :disabled="busy"
                @click="updateUser(data, { active: !data.active })"
              />
            </div>
          </template>
        </Column>
      </DataTable>
    </div>

    <div class="pagination">
      <Button label="Sebelumnya" severity="secondary" :disabled="busy || page === 1" @click="changePage(-1)" />
      <span>Halaman {{ page }}</span>
      <Button label="Berikutnya" severity="secondary" :disabled="busy || page * 20 >= total" @click="changePage(1)" />
    </div>
  </section>

  <Dialog
    v-model:visible="createDialogOpen"
    modal
    :draggable="false"
    :closable="!busy"
    header="Daftarkan akun"
    :style="{ width: 'min(92vw, 520px)' }"
  >
    <p v-if="dialogError" role="alert" class="error-message">{{ dialogError }}</p>
    <form class="admin-form dialog-form" @submit.prevent="createUser">
      <label for="user-email">Email Google</label>
      <input id="user-email" v-model="email" type="email" maxlength="320" required :disabled="busy" autocomplete="off" />

      <label for="user-name">Nama tampilan</label>
      <input id="user-name" v-model="name" maxlength="200" required :disabled="busy" />

      <div class="dialog-actions">
        <Button type="button" label="Batal" severity="secondary" :disabled="busy" @click="createDialogOpen = false" />
        <Button type="submit" label="Daftarkan akun" :disabled="busy" />
      </div>
    </form>
  </Dialog>

  <Dialog
    v-model:visible="manageDialogOpen"
    modal
    :draggable="false"
    :closable="!busy"
    :header="selected ? `Kelola ${selected.display_name}` : 'Kelola pengguna'"
    :style="{ width: 'min(94vw, 720px)' }"
  >
    <template v-if="selected">
      <p v-if="dialogError" role="alert" class="error-message">{{ dialogError }}</p>
      <p v-if="dialogNotice" role="status" class="success-message">{{ dialogNotice }}</p>

      <form class="admin-form dialog-form" @submit.prevent="updateUser(selected!, { display_name: editedName }, true)">
        <label for="edited-name">Nama tampilan</label>
        <input id="edited-name" v-model="editedName" required maxlength="200" :disabled="busy" />
        <div class="row-actions">
          <Button label="Simpan nama" type="submit" :disabled="busy" />
          <Button type="button" label="Cabut seluruh sesi" severity="secondary" :disabled="busy" @click="revoke(selected)" />
        </div>
      </form>

      <hr class="dialog-divider" />

      <h3 class="section-subtitle" style="margin-top: 0">Penugasan role dan wilayah</h3>
      <div class="table-wrap" style="margin: 16px 0">
        <DataTable :value="assignments" dataKey="id" stripedRows tableStyle="min-width: 30rem">
          <template #empty>
            <p class="form-note">Belum ada penugasan. Akun hanya dapat melihat profilnya.</p>
          </template>
          <Column field="role_code" header="Role">
            <template #body="{ data }">{{ roles.find((r) => r.code === data.role_code)?.name || data.role_code }}</template>
          </Column>
          <Column field="region_id" header="Wilayah">
            <template #body="{ data }">{{ regions.find((r) => r.id === data.region_id)?.name || 'Sistem' }}</template>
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
                <Button
                  :label="data.active ? 'Nonaktifkan penugasan' : 'Aktifkan penugasan'"
                  severity="secondary"
                  :disabled="busy"
                  @click="toggleAssignment(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </div>

      <form class="admin-form" @submit.prevent="assign">
        <label for="assignment-role">Role</label>
        <select id="assignment-role" v-model="roleCode" required :disabled="busy" @change="regionId = ''">
          <option disabled value="">Pilih role</option>
          <option v-for="role in roles" :key="role.code" :value="role.code">{{ role.name }}</option>
        </select>

        <template v-if="chosenRole?.scope_level">
          <label for="assignment-region">Wilayah penugasan</label>
          <select id="assignment-region" v-model="regionId" required :disabled="busy">
            <option disabled value="">Pilih wilayah sesuai jenjang</option>
            <option v-for="region in suitableRegions" :key="region.id" :value="region.id">
              {{ region.code }} · {{ region.name }}
            </option>
          </select>
        </template>

        <p v-if="roleCode === 'SUPERADMIN'" class="form-note">
          Administrator sistem mengelola akun dan konfigurasi; hak validasi data diberikan melalui penugasan validator terpisah.
        </p>

        <div class="dialog-actions">
          <Button type="button" label="Tutup" severity="secondary" :disabled="busy" @click="manageDialogOpen = false" />
          <Button label="Tambahkan penugasan" type="submit" :disabled="busy || !selected.active" />
        </div>
      </form>
    </template>
  </Dialog>
</template>
