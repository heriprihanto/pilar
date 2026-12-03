<script setup lang="ts">
import { computed, useId } from 'vue'
import Button from 'primevue/button'
import OperandEditor from './OperandEditor.vue'
import type { Condition, InstrumentQuestion, Operand } from '../features/instruments/types'
const props = withDefaults(defineProps<{ modelValue: Condition; questions: InstrumentQuestion[]; depth?: number; disabled?: boolean }>(), { depth: 0, disabled: false })
const emit = defineEmits<{ 'update:modelValue': [value: Condition] }>()
const id = useId()
const expectedType = computed(() => props.questions.find((q) => q.code === (props.modelValue.left?.question || props.modelValue.right?.question))?.answer_type)
const operators: Record<string, string> = { EQ: 'Sama dengan', NE: 'Tidak sama dengan', LT: 'Kurang dari', LTE: 'Kurang atau sama dengan', GT: 'Lebih dari', GTE: 'Lebih atau sama dengan', IN: 'Termasuk dalam daftar' }
function comparison(): Condition { return { operator: 'EQ', left: { question: props.questions[0]?.code || '' }, right: { constant: '0' } } }
function change(event: Event) {
  const operator = (event.target as HTMLSelectElement).value
  emit('update:modelValue', operator === 'AND' || operator === 'OR' ? { operator, conditions: [comparison(), comparison()] } : { operator, left: props.modelValue.left || comparison().left, right: operator === 'IN' ? { constant: [] } : props.modelValue.right || { constant: '0' } })
}
function operand(key: 'left' | 'right', value: Operand) { emit('update:modelValue', { ...props.modelValue, [key]: value }) }
function child(index: number, value: Condition) { emit('update:modelValue', { ...props.modelValue, conditions: props.modelValue.conditions!.map((c, i) => i === index ? value : c) }) }
function add() { emit('update:modelValue', { ...props.modelValue, conditions: [...props.modelValue.conditions!, comparison()] }) }
</script>
<template>
  <fieldset class="condition-editor" :disabled="disabled"><legend>{{ depth ? 'Kondisi bagian' : 'Kondisi perbandingan' }}</legend>
    <label :for="id+'operator'">Operator kondisi</label><select :id="id+'operator'" :value="modelValue.operator" @change="change"><option v-for="(label, op) in operators" :key="op" :value="op">{{ label }}</option><option v-if="depth < 2" value="AND">Semua kondisi (AND)</option><option v-if="depth < 2" value="OR">Salah satu kondisi (OR)</option></select>
    <template v-if="modelValue.operator === 'AND' || modelValue.operator === 'OR'"><div v-for="(condition, index) in modelValue.conditions" :key="index"><ConditionEditor :model-value="condition" :questions="questions" :depth="depth + 1" :disabled="disabled" @update:model-value="child(index, $event)" /><Button v-if="modelValue.conditions!.length > 2" :label="'Hapus kondisi '+(index+1)" severity="secondary" :disabled="disabled" @click="emit('update:modelValue', { ...modelValue, conditions: modelValue.conditions!.filter((_, i) => i !== index) })" /></div><Button label="Tambahkan kondisi" severity="secondary" :disabled="disabled || modelValue.conditions!.length >= 20" @click="add" /></template>
    <div v-else class="metadata-pair"><OperandEditor :model-value="modelValue.left || {}" :questions="questions" :expected-type="expectedType" label="Operand kiri" :disabled="disabled" @update:model-value="operand('left', $event)" /><OperandEditor :model-value="modelValue.right || {}" :questions="questions" :expected-type="expectedType" label="Operand kanan" :disabled="disabled" @update:model-value="operand('right', $event)" /></div>
  </fieldset>
</template>
