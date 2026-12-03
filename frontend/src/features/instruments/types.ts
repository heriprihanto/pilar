import { api, ApiError } from '../../api/client'
import type { Page } from '../../api/types'

export interface City { id: string; name: string; code: string }
export interface Master { id: string; owner_city_id: string; code: string; name: string; active: boolean; category_id?: string }
export type AnswerType = 'integer' | 'decimal' | 'currency' | 'percentage' | 'text' | 'textarea' | 'boolean' | 'single_choice' | 'multiple_choice' | 'date'
export interface Option { code: string; label: string }
export interface Metadata {
  category_id: string; subcategory_id: string | null; unit_id: string | null;
  question_text: string; operational_definition: string; instructions: string;
  data_coordination: string; source_page: string; answer_type: AnswerType;
  required: boolean; allow_na: boolean; config: Record<string, string | number | boolean>;
  aggregation_type: string; compatibility_key: string; reviewed: boolean; options: Option[];
}
export interface QuestionVersion extends Metadata { id: string; question_id: string; owner_city_id: string; code: string; version: number; unit_snapshot: { code: string; name: string } | null }
export interface Question { id: string; owner_city_id: string; code: string; active: boolean; latest_version: QuestionVersion }
export interface SourceImport { file_hash: string; filename: string; row_number: number }
export interface QuestionDetail extends Question { versions: QuestionVersion[]; source: { original: Record<string, unknown>; row_identity: string; imports?: SourceImport[] } | null }
export interface Operand { question?: string; constant?: string | number | boolean | (string | number | boolean)[] }
export interface Condition { operator: string; left?: Operand; right?: Operand; conditions?: Condition[] }
export interface Rule {
  code: string; rule_type: string; expression: Record<string, unknown>;
  severity: 'ERROR' | 'WARNING'; message: string; require_explanation: boolean;
}
export interface InstrumentQuestion extends QuestionVersion { question_version_id: string; category: { id: string; name: string; code: string }; subcategory: { id: string; name: string; code: string } | null; sort_order: number }
export interface Instrument { id: string; owner_city_id: string; code: string; version: number; name: string; status: 'DRAFT' | 'PUBLISHED'; row_version: number; published_at: string | null }
export interface InstrumentDetail extends Instrument { questions: InstrumentQuestion[]; rules: Rule[] }
export interface Answer { state: 'UNANSWERED' | 'ANSWERED' | 'NOT_APPLICABLE'; value?: unknown; reason?: string }
export interface PreviewResult { publish_errors: { question_code?: string; rule_code?: string; message: string }[]; configuration_errors: { message: string }[]; blocking: boolean; results: { rule_code: string; question_code?: string; outcome: string; message: string; blocking: boolean; explanation_required?: boolean }[] }
export const answerNames: Record<AnswerType, string> = { integer: 'Bilangan bulat', decimal: 'Desimal', currency: 'Mata uang', percentage: 'Persentase', text: 'Teks singkat', textarea: 'Teks panjang', boolean: 'Ya / Tidak', single_choice: 'Pilihan tunggal', multiple_choice: 'Pilihan jamak', date: 'Tanggal' }
export const aggregationNames: Record<string, string> = { NONE: 'Tidak diagregasi', SUM: 'Jumlah (SUM)', AVG: 'Rata-rata (AVG)', MIN: 'Minimum', MAX: 'Maksimum', COUNT: 'Jumlah jawaban valid', DISTRIBUTION: 'Distribusi' }
export function emptyMetadata(): Metadata { return { category_id: '', subcategory_id: null, unit_id: null, question_text: '', operational_definition: '', instructions: '', data_coordination: '', source_page: '', answer_type: 'integer', required: false, allow_na: false, config: {}, aggregation_type: 'NONE', compatibility_key: '', reviewed: false, options: [] } }
export function editableMetadata(value: Metadata): Metadata {
  const result = emptyMetadata()
  for (const key of Object.keys(result)) Object.assign(result, { [key]: JSON.parse(JSON.stringify(value[key as keyof Metadata])) })
  result.reviewed = false
  return result
}
export async function allPages<T>(path: string): Promise<T[]> {
  const items: T[] = []
  for (let page = 1; page <= 100; page++) {
    const result = await api<Page<T>>(`${path}${path.includes('?') ? '&' : '?'}page=${page}&page_size=100`)
    items.push(...result.items)
    if (items.length >= result.total || result.items.length === 0) return items
  }
  throw new Error('Daftar terlalu besar. Gunakan filter kota.')
}
export function errorMessage(cause: unknown) {
  if (cause instanceof ApiError && cause.details.length) {
    return cause.message + ' ' + cause.details.map((d) => [d.question_code || d.rule_code || '', d.message || ''].filter(Boolean).join(': ')).join(' ')
  }
  return cause instanceof Error ? cause.message : 'Permintaan belum berhasil.'
}
