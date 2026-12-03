import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import MetadataEditor from '../../src/components/MetadataEditor.vue'
import InstrumentPreview from '../../src/components/InstrumentPreview.vue'
import ConditionEditor from '../../src/components/ConditionEditor.vue'
import { emptyMetadata, editableMetadata, type Answer, type Condition, type InstrumentQuestion, type Metadata } from '../../src/features/instruments/types'

function question(code: string, answer_type: InstrumentQuestion['answer_type']): InstrumentQuestion {
  return { ...emptyMetadata(), id: code, question_id: code, question_version_id: code, owner_city_id: 'city',
    code, version: 1, answer_type, question_text: `Pertanyaan ${code}`, operational_definition: 'Definisi asli.',
    category: { id: 'category', name: 'Kategori', code: 'CAT' }, subcategory: null, sort_order: 0, unit_snapshot: null }
}
const global = { plugins: [PrimeVue] }

describe('metadata and dynamic preview', () => {
  it('clears review when metadata is edited and preserves the original version', async () => {
    const original = { ...emptyMetadata(), reviewed: true, question_text: 'Asli', config: { min: 0 } }
    const wrapper = mount(MetadataEditor, { props: { modelValue: original, categories: [], subcategories: [], units: [], disabled: false }, global })
    await wrapper.findAll('textarea')[0]!.setValue('Definisi berikutnya')
    const emitted = wrapper.emitted('update:modelValue')!.at(-1)![0] as Metadata
    expect(emitted.reviewed).toBe(false)
    expect(original.question_text).toBe('Asli')
    expect(original.reviewed).toBe(true)
    const cloned = editableMetadata(original)
    cloned.config.min = 5
    expect(original.config.min).toBe(0)
    wrapper.unmount()
  })

  it('keeps zero and false as explicit answers and renders new metadata without a hardcoded question', async () => {
    const q = question('COUNT', 'integer'), flag = question('FLAG', 'boolean')
    const wrapper = mount(InstrumentPreview, { props: { questions: [q, flag], modelValue: {}, disabled: false } })
    await wrapper.get('#answer-state-COUNT').setValue('ANSWERED')
    let values = wrapper.emitted('update:modelValue')!.at(-1)![0] as Record<string, Answer>
    await wrapper.setProps({ modelValue: values })
    await wrapper.get('#answer-value-COUNT').setValue('0')
    values = wrapper.emitted('update:modelValue')!.at(-1)![0] as Record<string, Answer>
    expect(values.COUNT).toEqual({ state: 'ANSWERED', value: 0 })
    await wrapper.setProps({ modelValue: values })
    await wrapper.get('#answer-state-FLAG').setValue('ANSWERED')
    values = wrapper.emitted('update:modelValue')!.at(-1)![0] as Record<string, Answer>
    await wrapper.setProps({ modelValue: values })
    await wrapper.get('#answer-value-FLAG').setValue('false')
    values = wrapper.emitted('update:modelValue')!.at(-1)![0] as Record<string, Answer>
    expect(values.FLAG?.value).toBe(false)
    await wrapper.setProps({ questions: [q, flag, question('NEW_METADATA', 'date')] })
    expect(wrapper.text()).toContain('Pertanyaan NEW_METADATA')
    wrapper.unmount()
  })

  it('does not mix an N/A state with a previous typed value', async () => {
    const q = { ...question('NA', 'integer'), allow_na: true }
    const wrapper = mount(InstrumentPreview, { props: { questions: [q], modelValue: { NA: { state: 'ANSWERED', value: 0 } }, disabled: false } })
    await wrapper.get('#answer-state-NA').setValue('NOT_APPLICABLE')
    expect(wrapper.emitted('update:modelValue')!.at(-1)![0]).toEqual({ NA: { state: 'NOT_APPLICABLE' } })
    wrapper.unmount()
  })

  it('builds nested conditions using declarative controls', async () => {
    const initial: Condition = { operator: 'EQ', left: { question: 'A' }, right: { constant: '0' } }
    const wrapper = mount(ConditionEditor, { props: { modelValue: initial, questions: [question('A', 'integer')], disabled: false }, global })
    await wrapper.findAll('select')[0]!.setValue('AND')
    const result = wrapper.emitted('update:modelValue')!.at(-1)![0] as Condition
    expect(result.operator).toBe('AND')
    expect(result.conditions).toHaveLength(2)
    expect(result.conditions![0]?.left).toEqual({ question: 'A' })
    wrapper.unmount()
  })
})
