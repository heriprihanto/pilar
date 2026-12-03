<script setup lang="ts">
import { useId } from 'vue'
import Button from 'primevue/button'
import { answerNames, aggregationNames, type Metadata, type Master, type AnswerType, type Option } from '../features/instruments/types'
const props = defineProps<{ modelValue: Metadata; categories: Master[]; subcategories: Master[]; units: Master[]; disabled: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: Metadata] }>()
const prefix = useId()
function change(key: keyof Metadata, value: unknown) { emit('update:modelValue', { ...props.modelValue, reviewed: false, [key]: value }) }
function text(event: Event) { return (event.target as HTMLInputElement).value }
function config(key: string, value: string | boolean) {
  const next = { ...props.modelValue.config }
  if (value === '') delete next[key]
  else next[key] = ['precision', 'scale', 'max_length'].includes(key) ? Number(value) : value
  change('config', next)
}
function answerType(event: Event) { emit('update:modelValue', { ...props.modelValue, answer_type: text(event) as AnswerType, config: {}, options: [], aggregation_type: 'NONE', reviewed: false }) }
function option(index: number, key: keyof Option, value: string) { change('options', props.modelValue.options.map((o, i) => i === index ? { ...o, [key]: value } : o)) }
function checked(event: Event) { return (event.target as HTMLInputElement).checked }
function addOption() { change('options', [...props.modelValue.options, { code: 'OPT_'+crypto.randomUUID().slice(0,8), label: '' }]) }
</script>
<template>
  <fieldset class="metadata-fields" :disabled="disabled">
    <legend>Definisi dan tipe jawaban</legend>
    <label :for="prefix+'category'">Kategori</label><select :id="prefix+'category'" :value="modelValue.category_id" required @change="emit('update:modelValue', { ...modelValue, category_id: text($event), subcategory_id: null, reviewed: false })"><option value="" disabled>Pilih kategori</option><option v-for="item in categories.filter((c) => c.active)" :key="item.id" :value="item.id">{{ item.name }}</option></select>
    <label :for="prefix+'subcategory'">Subkategori</label><select :id="prefix+'subcategory'" :value="modelValue.subcategory_id || ''" @change="change('subcategory_id', text($event) || null)"><option value="">Tanpa subkategori</option><option v-for="item in subcategories.filter((c) => c.active && c.category_id === modelValue.category_id)" :key="item.id" :value="item.id">{{ item.name }}</option></select>
    <label :for="prefix+'question'">Teks pertanyaan</label><textarea :id="prefix+'question'" :value="modelValue.question_text" required maxlength="10000" rows="2" @input="change('question_text', text($event))" />
    <label :for="prefix+'definition'">Definisi operasional</label><textarea :id="prefix+'definition'" :value="modelValue.operational_definition" required maxlength="20000" rows="4" @input="change('operational_definition', text($event))" />
    <label :for="prefix+'instructions'">Petunjuk pengisian</label><textarea :id="prefix+'instructions'" :value="modelValue.instructions" maxlength="10000" rows="2" @input="change('instructions', text($event))" />
    <label :for="prefix+'coordination'">Koordinasi data</label><input :id="prefix+'coordination'" :value="modelValue.data_coordination" maxlength="5000" @input="change('data_coordination', text($event))" />
    <label :for="prefix+'page'">Halaman sumber</label><input :id="prefix+'page'" :value="modelValue.source_page" maxlength="100" @input="change('source_page', text($event))" />
    <label :for="prefix+'type'">Tipe jawaban</label><select :id="prefix+'type'" :value="modelValue.answer_type" @change="answerType"><option v-for="(name, kind) in answerNames" :key="kind" :value="kind">{{ name }}</option></select>
    <label :for="prefix+'unit'">Satuan</label><select :id="prefix+'unit'" :value="modelValue.unit_id || ''" @change="change('unit_id', text($event) || null)"><option value="">Tanpa satuan</option><option v-for="item in units.filter((u) => u.active)" :key="item.id" :value="item.id">{{ item.name }}</option></select>
    <div v-if="['integer','decimal','currency','percentage'].includes(modelValue.answer_type)" class="metadata-pair">
      <div><label :for="prefix+'min'">Batas minimum</label><input :id="prefix+'min'" :value="modelValue.config.min ?? ''" inputmode="decimal" @input="config('min', text($event))" /></div>
      <div><label :for="prefix+'max'">Batas maksimum</label><input :id="prefix+'max'" :value="modelValue.config.max ?? ''" inputmode="decimal" @input="config('max', text($event))" /></div>
    </div>
    <div v-if="['decimal','currency','percentage'].includes(modelValue.answer_type)" class="metadata-pair">
      <div><label :for="prefix+'precision'">Presisi total digit (1–38)</label><input :id="prefix+'precision'" :value="modelValue.config.precision ?? ''" type="number" min="1" max="38" @input="config('precision', text($event))" /></div>
      <div><label :for="prefix+'scale'">Digit desimal (0–18)</label><input :id="prefix+'scale'" :value="modelValue.config.scale ?? ''" type="number" min="0" max="18" @input="config('scale', text($event))" /></div>
    </div>
    <template v-if="['text','textarea'].includes(modelValue.answer_type)"><label :for="prefix+'length'">Panjang maksimum teks</label><input :id="prefix+'length'" :value="modelValue.config.max_length ?? ''" type="number" min="1" max="20000" @input="config('max_length', text($event))" /></template>
    <div v-if="modelValue.answer_type === 'date'" class="metadata-pair"><div><label :for="prefix+'date-min'">Tanggal minimum</label><input :id="prefix+'date-min'" :value="modelValue.config.min_date ?? ''" type="date" @input="config('min_date', text($event))" /></div><div><label :for="prefix+'date-max'">Tanggal maksimum</label><input :id="prefix+'date-max'" :value="modelValue.config.max_date ?? ''" type="date" @input="config('max_date', text($event))" /></div></div>
    <fieldset v-if="['single_choice','multiple_choice'].includes(modelValue.answer_type)" class="option-editor"><legend>Opsi jawaban</legend>
      <div v-for="(item, index) in modelValue.options" :key="index" class="option-row"><label :for="prefix+'option-code-'+index">Kode opsi {{ index + 1 }}</label><input :id="prefix+'option-code-'+index" :value="item.code" required maxlength="64" @input="option(index, 'code', text($event))" /><label :for="prefix+'option-label-'+index">Label opsi {{ index + 1 }}</label><input :id="prefix+'option-label-'+index" :value="item.label" required maxlength="500" @input="option(index, 'label', text($event))" /><Button :label="'Hapus opsi '+(index+1)" severity="secondary" @click="change('options', modelValue.options.filter((_, i) => i !== index))" /></div>
      <Button label="Tambahkan opsi" severity="secondary" @click="addOption" />
    </fieldset>
    <label :for="prefix+'aggregation'">Metode agregasi</label><select :id="prefix+'aggregation'" :value="modelValue.aggregation_type" @change="change('aggregation_type', text($event))"><option v-for="(name, key) in aggregationNames" :key="key" :value="key">{{ name }}</option></select>
    <label :for="prefix+'compatibility'">Kunci kompatibilitas historis</label><input :id="prefix+'compatibility'" :value="modelValue.compatibility_key" maxlength="150" @input="change('compatibility_key', text($event))" /><p class="form-note">Isi hanya bila definisi, satuan, dan populasi dapat dibandingkan. Kunci kosong tidak menyatakan kompatibilitas.</p>
    <label class="check-label"><input type="checkbox" :checked="modelValue.required" @change="change('required', checked($event))" /> Jawaban wajib</label>
    <label class="check-label"><input type="checkbox" :checked="modelValue.allow_na" @change="change('allow_na', checked($event))" /> Izinkan tidak berlaku (N/A)</label>
    <label v-if="modelValue.allow_na" class="check-label"><input type="checkbox" :checked="modelValue.config.na_reason_required === true" @change="config('na_reason_required', checked($event))" /> Alasan N/A wajib</label>
    <label class="check-label review-check"><input type="checkbox" :checked="modelValue.reviewed" @change="emit('update:modelValue', { ...modelValue, reviewed: checked($event) })" /> Saya telah meninjau definisi, tipe, opsi, dan metode agregasi untuk versi ini.</label>
    <p v-if="!modelValue.reviewed" class="form-note">Versi belum ditinjau dapat disimpan sebagai draft bank, tetapi tidak dapat dipakai untuk publish instrumen.</p>
  </fieldset>
</template>
