<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'
import Button from 'primevue/button'
import RulesEditor from '../components/RulesEditor.vue'
import InstrumentPreview from '../components/InstrumentPreview.vue'
import { api, jsonBody } from '../api/client'
import { allPages, errorMessage, type Answer, type InstrumentDetail, type InstrumentQuestion, type PreviewResult, type Question, type QuestionDetail, type QuestionVersion, type Rule } from '../features/instruments/types'
const route = useRoute(), router = useRouter()
const detail = ref<InstrumentDetail | null>(null), bank = ref<Question[]>([])
const busy = ref(false), error = ref(''), notice = ref(''), name = ref('')
const chosenIds = ref<string[]>([]), choices = ref<Record<string, string>>({}), versions = ref<Record<string, QuestionVersion[]>>({})
const rules = ref<Rule[]>([]), answers = ref<Record<string, Answer>>({}), explanations = ref<Record<string, string>>({})
const result = ref<PreviewResult | null>(null), publishConfirmed = ref(false)
const published = computed(() => detail.value?.status === 'PUBLISHED')
const questionsDirty = computed(() => JSON.stringify(chosenIds.value) !== JSON.stringify(detail.value?.questions.map((q) => q.question_version_id) || []))
const rulesDirty = computed(() => JSON.stringify(rules.value) !== JSON.stringify(detail.value?.rules || []))
const dirty = computed(() => !!detail.value && (questionsDirty.value || rulesDirty.value || name.value !== detail.value.name))
watch([answers, explanations], () => { result.value = null; publishConfirmed.value = false }, { deep: true })
watch(dirty, (value) => { if (value) { result.value = null; publishConfirmed.value = false } })
const selectedQuestions = computed(() => chosenIds.value.map((id) => {
  const known = Object.values(versions.value).flat().find((v) => v.id === id)
  return known || detail.value?.questions.find((q) => q.question_version_id === id)
}).filter((v): v is QuestionVersion => !!v))
const outcomeNames: Record<string, string> = { passed: 'Lolos', error: 'Error', warning: 'Peringatan', not_evaluated: 'Belum dievaluasi' }
const cleanClone = <T,>(value: T): T => JSON.parse(JSON.stringify(value)) as T
function accept(item: InstrumentDetail) {
  detail.value = item; name.value = item.name; chosenIds.value = item.questions.map((q) => q.question_version_id); rules.value = cleanClone(item.rules)
  for (const q of item.questions) { choices.value[q.question_id] = q.question_version_id; const all = versions.value[q.question_id] || []; if (!all.some((v) => v.id === q.question_version_id)) versions.value[q.question_id] = [...all, { ...q, id: q.question_version_id }] }
  result.value = null; publishConfirmed.value = false
}
async function perform(action: () => Promise<void>) { busy.value = true; error.value = ''; notice.value = ''; try { await action() } catch (cause) { error.value = errorMessage(cause) } finally { busy.value = false } }
async function load() {
  const item = await api<InstrumentDetail>(`/instruments/${String(route.params.id)}`)
  bank.value = await allPages<Question>(`/questions?owner_city_id=${item.owner_city_id}`)
  versions.value = {}; choices.value = {}
  for (const q of bank.value) { versions.value[q.id] = [q.latest_version]; choices.value[q.id] = q.latest_version.id }
  accept(item)
}
onMounted(() => void perform(load))
onBeforeRouteLeave(() => !dirty.value || window.confirm('Ada perubahan instrumen yang belum disimpan. Tinggalkan halaman?'))
onBeforeRouteUpdate(() => !dirty.value || window.confirm('Ada perubahan instrumen yang belum disimpan. Tinggalkan halaman?'))
function toggle(question: Question, event: Event) {
  const allIds = new Set((versions.value[question.id] || []).map((v) => v.id))
  chosenIds.value = chosenIds.value.filter((id) => !allIds.has(id))
  if ((event.target as HTMLInputElement).checked) chosenIds.value.push(choices.value[question.id] || question.latest_version.id)
  result.value = null
}
function isSelected(q: Question) { return chosenIds.value.some((id) => (versions.value[q.id] || []).some((v) => v.id === id)) }
function chooseVersion(q: Question, event: Event) {
  const next = (event.target as HTMLSelectElement).value, old = choices.value[q.id]
  chosenIds.value = chosenIds.value.map((id) => id === old ? next : id); choices.value[q.id] = next; result.value = null
}
async function allVersions(q: Question) { await perform(async () => { versions.value[q.id] = (await api<QuestionDetail>(`/questions/${q.id}`)).versions }) }
function move(index: number, offset: number) { const ids = [...chosenIds.value]; const other = index + offset; [ids[index], ids[other]] = [ids[other]!, ids[index]!]; chosenIds.value = ids; result.value = null }
async function saveQuestions() { if (!detail.value) return; await perform(async () => {
  const localRules = cleanClone(rules.value)
  const item = await api<InstrumentDetail>(`/instruments/${detail.value!.id}/questions`, { method: 'PUT', ...jsonBody({ row_version: detail.value!.row_version, question_version_ids: chosenIds.value }) })
  const localName = name.value; accept(item); rules.value = localRules; name.value = localName; notice.value = 'Susunan pertanyaan berhasil disimpan.'
}) }
async function saveRules() { if (!detail.value) return; await perform(async () => {
  const localIds = [...chosenIds.value], localName = name.value
  const item = await api<InstrumentDetail>(`/instruments/${detail.value!.id}/rules`, { method: 'PUT', ...jsonBody({ row_version: detail.value!.row_version, rules: rules.value }) })
  accept(item); chosenIds.value = localIds; name.value = localName; notice.value = 'Aturan berhasil disimpan.'
}) }
async function saveName() { if (!detail.value) return; await perform(async () => {
  const localIds = [...chosenIds.value], localRules = cleanClone(rules.value)
  const item = await api<InstrumentDetail>(`/instruments/${detail.value!.id}`, { method: 'PATCH', ...jsonBody({ row_version: detail.value!.row_version, name: name.value }) })
  accept(item); chosenIds.value = localIds; rules.value = localRules; notice.value = 'Nama instrumen berhasil disimpan.'
}) }
async function test() { if (!detail.value) return; await perform(async () => {
  result.value = await api<PreviewResult>(`/instruments/${detail.value!.id}/validate`, { method: 'POST', ...jsonBody({ answers: answers.value, explanations: explanations.value }) })
  publishConfirmed.value = false
}) }
async function publish() { if (!detail.value) return; await perform(async () => {
  accept(await api<InstrumentDetail>(`/instruments/${detail.value!.id}/publish`, { method: 'POST', ...jsonBody({ row_version: detail.value!.row_version }) }))
  notice.value = 'Instrumen berhasil dipublikasikan dan terkunci.'
}) }
async function clone() { if (!detail.value) return; await perform(async () => {
  const item = await api<InstrumentDetail>(`/instruments/${detail.value!.id}/clone`, { method: 'POST', ...jsonBody({ row_version: detail.value!.row_version }) })
  await router.push(`/admin/instrumen/${item.id}`)
}) }
function previewQuestions(): InstrumentQuestion[] { return detail.value?.questions || [] }
</script>
<template>
  <nav class="section-nav" aria-label="Administrasi instrumen"><RouterLink to="/admin/instrumen">Daftar instrumen</RouterLink><RouterLink to="/admin/pertanyaan">Bank pertanyaan</RouterLink><RouterLink to="/admin/metadata">Master metadata</RouterLink></nav>
  <p v-if="error" role="alert" class="error-message">{{ error }}</p><p v-if="notice" role="status" class="success-message">{{ notice }}</p><p v-if="busy" role="status">Memproses instrumen…</p>
  <template v-if="detail"><div class="page-intro compact"><p class="eyebrow">{{ detail.code }} · versi {{ detail.version }} · {{ published ? 'Published — terkunci' : 'Draft' }}</p><h1>{{ detail.name }}</h1><p class="lead">{{ published ? 'Snapshot pertanyaan dan aturan tidak dapat diubah. Buat clone untuk versi berikutnya.' : 'Simpan susunan dan aturan sebelum menguji atau mempublikasikan instrumen.' }}</p></div>
    <p v-if="dirty" role="status" class="unsaved-message">Ada perubahan lokal yang belum disimpan. Preview dan publish memakai data yang sudah dikonfirmasi server.</p>
    <div class="row-actions"><Button label="Muat ulang instrumen" severity="secondary" :disabled="busy || dirty" @click="perform(load)" /><Button label="Clone menjadi draft" severity="secondary" :disabled="busy || dirty" @click="clone" /></div>
    <section v-if="!published" class="service-panel selection-panel"><h2>Nama instrumen</h2><form class="admin-form" @submit.prevent="saveName"><label for="edit-instrument-name">Nama instrumen</label><input id="edit-instrument-name" v-model="name" required maxlength="200" :disabled="busy" /><Button type="submit" label="Simpan nama instrumen" :disabled="busy || name === detail.name" /></form></section>
    <section v-if="!published" class="service-panel selection-panel"><h2>Susunan versi pertanyaan</h2><p class="form-note">Pilih satu versi per kode pertanyaan. Perubahan bank tidak otomatis mengganti versi yang sudah dipilih.</p>
      <ul class="record-list"><li v-for="q in bank.filter((q) => q.active || isSelected(q))" :key="q.id"><label class="check-label"><input type="checkbox" :checked="isSelected(q)" :disabled="busy || !q.active" @change="toggle(q, $event)" />{{ q.latest_version.question_text }}</label><p class="record-meta">{{ q.code }}</p><label :for="'version-'+q.id">Versi untuk {{ q.latest_version.question_text }}</label><select :id="'version-'+q.id" :value="choices[q.id]" :disabled="busy" @change="chooseVersion(q, $event)"><option v-for="version in versions[q.id] || []" :key="version.id" :value="version.id">Versi {{ version.version }} · {{ version.reviewed ? 'Ditinjau' : 'Kandidat draft' }}</option></select><Button label="Muat riwayat versi" severity="secondary" :disabled="busy" @click="allVersions(q)" /></li></ul>
      <h3>Urutan terpilih</h3><p v-if="!selectedQuestions.length" class="form-note">Belum ada pertanyaan terpilih.</p><ol class="record-list"><li v-for="(q, index) in selectedQuestions" :key="q.id"><strong>{{ q.question_text }}</strong><p class="record-meta">{{ q.code }} · versi {{ q.version }}</p><div class="row-actions"><Button :label="'Naikkan pertanyaan '+(index+1)" severity="secondary" :disabled="busy || index === 0" @click="move(index, -1)" /><Button :label="'Turunkan pertanyaan '+(index+1)" severity="secondary" :disabled="busy || index === selectedQuestions.length - 1" @click="move(index, 1)" /></div></li></ol>
      <Button label="Simpan susunan pertanyaan" :disabled="busy || !questionsDirty" @click="saveQuestions" />
    </section>
    <section class="service-panel selection-panel"><h2>Aturan validasi</h2><form @submit.prevent="saveRules"><RulesEditor v-model="rules" :questions="previewQuestions()" :disabled="busy || published" /><Button v-if="!published" label="Simpan aturan" type="submit" :disabled="busy || !rulesDirty" /></form><p v-if="questionsDirty" class="form-note">Editor aturan memakai susunan tersimpan. Hapus referensi aturan sebelum menghapus pertanyaannya dari susunan.</p></section>
    <section class="service-panel selection-panel"><h2>Preview dan uji contoh</h2><InstrumentPreview v-model="answers" :questions="previewQuestions()" :disabled="busy || dirty" />
      <div v-for="r in detail.rules.filter((r) => r.require_explanation)" :key="r.code" class="explanation-field"><label :for="'explanation-'+r.code">Penjelasan contoh untuk {{ r.code }}</label><textarea :id="'explanation-'+r.code" v-model="explanations[r.code]" maxlength="2000" rows="2" :disabled="busy || dirty" /></div>
      <Button label="Uji contoh jawaban" :disabled="busy || dirty" @click="test" />
      <div v-if="result" class="preview-results" aria-live="polite"><h3>Hasil pemeriksaan</h3><p>{{ result.blocking ? 'Contoh jawaban masih memiliki penghalang.' : 'Contoh jawaban tidak memiliki penghalang.' }}</p><ul v-if="result.publish_errors.length" class="error-message"><li v-for="(item, i) in result.publish_errors" :key="i">{{ item.question_code || item.rule_code }} {{ item.message }}</li></ul><p v-else class="success-message">Konfigurasi memenuhi pemeriksaan publish.</p><ul class="record-list"><li v-for="(item, index) in result.results" :key="index"><strong>{{ outcomeNames[item.outcome] || item.outcome }} · {{ item.question_code || item.rule_code }}</strong><p>{{ item.message }}</p><p v-if="item.explanation_required">Penjelasan contoh masih wajib diisi.</p></li></ul></div>
    </section>
    <section v-if="!published" class="service-panel selection-panel"><h2>Publish instrumen</h2><p class="form-note">Publish membekukan pertanyaan, kategori, opsi, satuan dan aturan. Hasil ini belum mengaktifkan periode pendataan atau membuka akses publik internet.</p><label class="check-label"><input v-model="publishConfirmed" type="checkbox" :disabled="busy || dirty || !result || result.publish_errors.length > 0" /> Saya telah memeriksa konfigurasi dan hasil uji sebelum publish.</label><Button label="Publish dan kunci instrumen" :disabled="busy || dirty || !result || result.publish_errors.length > 0 || !publishConfirmed" @click="publish" /></section>
  </template>
</template>
