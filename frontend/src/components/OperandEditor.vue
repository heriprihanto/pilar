<script setup lang="ts">
import { computed, useId } from 'vue'
import type { Operand, InstrumentQuestion } from '../features/instruments/types'
const props = defineProps<{ modelValue: Operand; questions: InstrumentQuestion[]; label: string; disabled?: boolean; expectedType?: string }>()
const emit = defineEmits<{ 'update:modelValue': [value: Operand] }>()
const id = useId()
const mode = computed(() => 'question' in props.modelValue ? 'question' : Array.isArray(props.modelValue.constant) ? 'list' : typeof props.modelValue.constant === 'boolean' ? 'boolean' : 'constant')
function text(event: Event) { return (event.target as HTMLInputElement).value }
function selectMode(event: Event) {
  const next = text(event)
  emit('update:modelValue', next === 'question' ? { question: props.questions[0]?.code || '' } : { constant: next === 'list' ? [] : next === 'boolean' ? false : '' })
}
function list(event: Event) {
  const values = text(event).split('\n').map((v) => v.trim()).filter(Boolean)
  emit('update:modelValue', { constant: props.expectedType === 'boolean' ? values.map((v) => v === 'true' ? true : v === 'false' ? false : v) : values })
}
</script>
<template>
  <fieldset class="operand-editor" :disabled="disabled"><legend>{{ label }}</legend>
    <label :for="id+'mode'">Sumber {{ label.toLowerCase() }}</label><select :id="id+'mode'" :value="mode" @change="selectMode"><option value="question">Pertanyaan</option><option value="constant">Konstanta angka / teks / tanggal</option><option value="boolean">Konstanta Ya / Tidak</option><option value="list">Daftar konstanta (IN)</option></select>
    <template v-if="mode === 'question'"><label :for="id+'question'">Pertanyaan {{ label.toLowerCase() }}</label><select :id="id+'question'" :value="modelValue.question" required @change="emit('update:modelValue', { question: text($event) })"><option v-for="q in questions" :key="q.code" :value="q.code">{{ q.code }} · {{ q.question_text }}</option></select></template>
    <template v-else-if="mode === 'boolean'"><label :for="id+'boolean'">Nilai {{ label.toLowerCase() }}</label><select :id="id+'boolean'" :value="String(modelValue.constant)" @change="emit('update:modelValue', { constant: text($event) === 'true' })"><option value="true">Ya (true)</option><option value="false">Tidak (false)</option></select></template>
    <template v-else-if="mode === 'list'"><label :for="id+'list'">Daftar {{ label.toLowerCase() }} (satu nilai per baris)</label><textarea :id="id+'list'" :value="(modelValue.constant as (string | number | boolean)[]).join('\n')" rows="3" required @input="list" /><p v-if="expectedType === 'boolean'" class="form-note">Gunakan true atau false untuk nilai Ya / Tidak.</p></template>
    <template v-else><label :for="id+'value'">Nilai {{ label.toLowerCase() }}</label><input :id="id+'value'" :value="modelValue.constant as string" required @input="emit('update:modelValue', { constant: text($event) })" /><p class="form-note">Desimal memakai titik; tanggal YYYY-MM-DD. Tipe diperiksa terhadap pertanyaan oleh backend.</p></template>
  </fieldset>
</template>
