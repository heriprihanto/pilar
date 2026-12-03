<script setup lang="ts">
import type { Answer, InstrumentQuestion } from '../features/instruments/types'
const props = defineProps<{ questions: InstrumentQuestion[]; modelValue: Record<string, Answer>; disabled: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: Record<string, Answer>] }>()
function answer(q: InstrumentQuestion): Answer { return props.modelValue[q.code] || { state: 'UNANSWERED' } }
function set(q: InstrumentQuestion, value: Answer) { emit('update:modelValue', { ...props.modelValue, [q.code]: value }) }
function state(q: InstrumentQuestion, event: Event) { const next = (event.target as HTMLSelectElement).value as Answer['state']; set(q, next === 'ANSWERED' ? { state: next } : { state: next }) }
function input(q: InstrumentQuestion, event: Event) {
  const raw = (event.target as HTMLInputElement).value
  if (q.answer_type === 'boolean' && raw === '') { set(q, { state: 'UNANSWERED' }); return }
  const value = q.answer_type === 'boolean' ? raw === 'true' : q.answer_type === 'integer' && raw !== '' && Number.isSafeInteger(Number(raw)) ? Number(raw) : raw
  set(q, { state: 'ANSWERED', value })
}
function multi(q: InstrumentQuestion, code: string, event: Event) {
  const values = (Array.isArray(answer(q).value) ? answer(q).value : []) as string[]
  set(q, { state: 'ANSWERED', value: (event.target as HTMLInputElement).checked ? [...values, code] : values.filter((v) => v !== code) })
}
</script>
<template>
  <div class="instrument-preview"><p class="form-note">Jawaban di sini hanya contoh uji, bukan data RT. Nol dan Tidak (false) merupakan jawaban yang sah.</p>
    <fieldset v-for="q in questions" :key="q.code" class="preview-question" :disabled="disabled"><legend>{{ q.question_text }}{{ q.required ? ' *' : '' }}</legend><p class="record-meta">{{ q.category.name }}<template v-if="q.subcategory"> · {{ q.subcategory.name }}</template> · {{ q.code }}</p><details><summary>Definisi operasional dan petunjuk</summary><p>{{ q.operational_definition }}</p><p v-if="q.instructions">{{ q.instructions }}</p><p v-if="q.unit_snapshot" class="form-note">Satuan: {{ q.unit_snapshot.name }}</p></details>
      <label :for="'answer-state-'+q.code">Status jawaban: {{ q.question_text }}</label><select :id="'answer-state-'+q.code" :value="answer(q).state" @change="state(q, $event)"><option value="UNANSWERED">Belum dijawab</option><option value="ANSWERED">Diisi</option><option v-if="q.allow_na" value="NOT_APPLICABLE">Tidak berlaku (N/A)</option></select>
      <template v-if="answer(q).state === 'NOT_APPLICABLE'"><label :for="'answer-reason-'+q.code">Alasan N/A: {{ q.question_text }}</label><input :id="'answer-reason-'+q.code" :value="answer(q).reason || ''" maxlength="2000" @input="set(q, { state: 'NOT_APPLICABLE', reason: ($event.target as HTMLInputElement).value })" /></template>
      <template v-if="answer(q).state === 'ANSWERED'">
        <fieldset v-if="q.answer_type === 'multiple_choice'" class="preview-options"><legend>Pilihan: {{ q.question_text }}</legend><label v-for="option in q.options" :key="option.code" class="check-label"><input type="checkbox" :checked="Array.isArray(answer(q).value) && (answer(q).value as string[]).includes(option.code)" @change="multi(q, option.code, $event)" />{{ option.label }}</label></fieldset>
        <template v-else-if="q.answer_type === 'single_choice' || q.answer_type === 'boolean'"><label :for="'answer-value-'+q.code">Jawaban: {{ q.question_text }}</label><select :id="'answer-value-'+q.code" :value="answer(q).value === undefined ? '' : String(answer(q).value)" @change="input(q, $event)"><option value="" disabled>Pilih jawaban</option><template v-if="q.answer_type === 'boolean'"><option value="true">Ya</option><option value="false">Tidak</option></template><option v-for="option in q.options" v-else :key="option.code" :value="option.code">{{ option.label }}</option></select></template>
        <template v-else><label :for="'answer-value-'+q.code">Jawaban: {{ q.question_text }}</label><textarea v-if="q.answer_type === 'textarea'" :id="'answer-value-'+q.code" :value="answer(q).value as string || ''" rows="3" @input="input(q, $event)" /><input v-else :id="'answer-value-'+q.code" :value="answer(q).value ?? ''" :type="q.answer_type === 'date' ? 'date' : 'text'" :inputmode="['integer','decimal','currency','percentage'].includes(q.answer_type) ? 'decimal' : 'text'" @input="input(q, $event)" /></template>
      </template>
    </fieldset>
  </div>
</template>
