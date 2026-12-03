<script setup lang="ts">
import Button from 'primevue/button'
import ConditionEditor from './ConditionEditor.vue'
import OperandEditor from './OperandEditor.vue'
import type { Rule, InstrumentQuestion, Condition, Operand } from '../features/instruments/types'
const props = defineProps<{ modelValue: Rule[]; questions: InstrumentQuestion[]; disabled: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: Rule[]] }>()
const types: Record<string, string> = { REQUIRED: 'Jawaban wajib', MIN: 'Batas minimum', MAX: 'Batas maksimum', RANGE: 'Rentang nilai', COMPARE: 'Perbandingan', SUM_EQUAL: 'Jumlah sama dengan target', CONDITIONAL_REQUIRED: 'Wajib berdasarkan kondisi' }
function text(event: Event) { return (event.target as HTMLInputElement).value }
function patch(index: number, values: Partial<Rule>) { emit('update:modelValue', props.modelValue.map((r, i) => i === index ? { ...r, ...values } : r)) }
function expression(index: number, values: Record<string, unknown>) { patch(index, { expression: { ...props.modelValue[index]!.expression, ...values } }) }
function comparison(): Condition { return { left: { question: props.questions[0]?.code || '' }, operator: 'EQ', right: { constant: '0' } } }
function initial(kind: string): Record<string, unknown> {
  const q = props.questions[0]?.code || ''
  if (kind === 'COMPARE') return { ...comparison() }
  if (kind === 'SUM_EQUAL') return { questions: [], target: { constant: '0' } }
  if (kind === 'CONDITIONAL_REQUIRED') return { question: q, when: comparison() }
  if (kind === 'RANGE') return { question: q, min: '0', max: '0' }
  if (kind === 'MIN' || kind === 'MAX') return { question: q, value: '0' }
  return { question: q }
}
function add() { emit('update:modelValue', [...props.modelValue, { code: 'RULE_'+crypto.randomUUID().slice(0,8), rule_type: 'REQUIRED', expression: initial('REQUIRED'), severity: 'ERROR', message: '', require_explanation: false }]) }
function sources(index: number, code: string, event: Event) {
  const selected = (props.modelValue[index]!.expression.questions as string[]) || []
  expression(index, { questions: (event.target as HTMLInputElement).checked ? [...selected, code] : selected.filter((c) => c !== code) })
}
</script>
<template>
  <div class="rules-editor"><p v-if="!modelValue.length" class="form-note">Belum ada aturan tambahan. Tidak ada aturan sumber yang diaktifkan otomatis.</p>
    <fieldset v-for="(rule, index) in modelValue" :key="index" class="rule-editor" :disabled="disabled"><legend>Aturan {{ index + 1 }}</legend>
      <div class="metadata-pair"><div><label :for="'rule-code-'+index">Kode aturan {{ index + 1 }}</label><input :id="'rule-code-'+index" :value="rule.code" maxlength="64" required pattern="[A-Za-z0-9_.\-]+" @input="patch(index, { code: text($event) })" /></div><div><label :for="'rule-type-'+index">Tipe aturan {{ index + 1 }}</label><select :id="'rule-type-'+index" :value="rule.rule_type" @change="patch(index, { rule_type: text($event), expression: initial(text($event)) })"><option v-for="(label, key) in types" :key="key" :value="key">{{ label }}</option></select></div></div>
      <template v-if="rule.rule_type === 'COMPARE'"><ConditionEditor :model-value="rule.expression as unknown as Condition" :questions="questions" :disabled="disabled" @update:model-value="patch(index, { expression: { ...$event } })" /></template>
      <template v-else-if="rule.rule_type === 'SUM_EQUAL'"><fieldset class="source-questions"><legend>Pertanyaan yang dijumlahkan</legend><label v-for="q in questions.filter((q) => ['integer','decimal','currency','percentage'].includes(q.answer_type))" :key="q.code" class="check-label"><input type="checkbox" :checked="(rule.expression.questions as string[]).includes(q.code)" @change="sources(index, q.code, $event)" />{{ q.question_text }}</label></fieldset><OperandEditor :model-value="rule.expression.target as Operand" :questions="questions" label="Target jumlah" :disabled="disabled" @update:model-value="expression(index, { target: $event })" /></template>
      <template v-else><label :for="'rule-question-'+index">Pertanyaan target {{ index + 1 }}</label><select :id="'rule-question-'+index" :value="rule.expression.question as string" required @change="expression(index, { question: text($event) })"><option v-for="q in questions" :key="q.code" :value="q.code">{{ q.code }} · {{ q.question_text }}</option></select>
        <template v-if="rule.rule_type === 'MIN' || rule.rule_type === 'MAX'"><label :for="'rule-value-'+index">Nilai batas {{ index + 1 }}</label><input :id="'rule-value-'+index" :value="rule.expression.value as string" inputmode="decimal" required @input="expression(index, { value: text($event) })" /></template>
        <div v-if="rule.rule_type === 'RANGE'" class="metadata-pair"><div><label :for="'rule-min-'+index">Minimum aturan {{ index + 1 }}</label><input :id="'rule-min-'+index" :value="rule.expression.min as string" inputmode="decimal" required @input="expression(index, { min: text($event) })" /></div><div><label :for="'rule-max-'+index">Maksimum aturan {{ index + 1 }}</label><input :id="'rule-max-'+index" :value="rule.expression.max as string" inputmode="decimal" required @input="expression(index, { max: text($event) })" /></div></div>
        <ConditionEditor v-if="rule.rule_type === 'CONDITIONAL_REQUIRED'" :model-value="rule.expression.when as Condition" :questions="questions" :disabled="disabled" @update:model-value="expression(index, { when: $event })" />
      </template>
      <label :for="'rule-message-'+index">Pesan aturan {{ index + 1 }}</label><input :id="'rule-message-'+index" :value="rule.message" required maxlength="1000" @input="patch(index, { message: text($event) })" />
      <label :for="'rule-severity-'+index">Dampak aturan {{ index + 1 }}</label><select :id="'rule-severity-'+index" :value="rule.severity" @change="patch(index, { severity: text($event) as 'ERROR' | 'WARNING' })"><option value="ERROR">Error — menghalangi pengajuan</option><option value="WARNING">Peringatan — perlu diperiksa</option></select>
      <label class="check-label"><input type="checkbox" :checked="rule.require_explanation" @change="patch(index, { require_explanation: ($event.target as HTMLInputElement).checked })" /> Penjelasan wajib jika aturan tidak lolos</label>
      <Button :label="'Hapus aturan '+(index+1)" severity="secondary" :disabled="disabled" @click="emit('update:modelValue', modelValue.filter((_, i) => i !== index))" />
    </fieldset>
    <Button label="Tambahkan aturan" severity="secondary" :disabled="disabled || !questions.length || modelValue.length >= 1000" @click="add" />
  </div>
</template>
