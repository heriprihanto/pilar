import { expect, test, type Page } from '@playwright/test'

const city = { id: '11111111-1111-4111-8111-111111111111', name: 'Kota pengujian', code: 'CITY' }
const category = { id: '22222222-2222-4222-8222-222222222222', owner_city_id: city.id, code: 'CAT', name: 'Kategori pengujian', active: true }
const question = { id: '33333333-3333-4333-8333-333333333333', question_id: '44444444-4444-4444-8444-444444444444',
  owner_city_id: city.id, code: 'DYNAMIC_COUNT', version: 1, category_id: category.id, subcategory_id: null,
  unit_id: null, unit_snapshot: null, question_text: 'Jumlah fasilitas uji', operational_definition: 'Definisi contoh dari metadata.',
  instructions: '', data_coordination: '', source_page: '', answer_type: 'integer', required: true,
  allow_na: true, config: { min: 0 }, aggregation_type: 'SUM', compatibility_key: '', reviewed: true, options: [] }
const instrumentId = '55555555-5555-4555-8555-555555555555'

async function setup(page: Page) {
  await page.context().addCookies([{ name: 'pilar_csrf', value: 'test-only-csrf', url: 'http://127.0.0.1:5173' }])
  await page.route('**/api/v1/**', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith('/auth/refresh')) return route.fulfill({ json: { access_token: 'test-only-access', expires_in: 900 } })
    if (path.endsWith('/auth/me')) return route.fulfill({ json: { id: 'test-city-admin', display_name: 'Administrator kota uji', active: true, assignments: [{ role_code: 'CITY_ADMIN', region_id: city.id, permissions: ['regions.read', 'instruments.manage'] }] } })
    if (path.endsWith('/metadata/cities')) return route.fulfill({ json: [city] })
    if (path.endsWith('/categories')) return route.fulfill({ json: { items: [category], total: 1 } })
    if (path.endsWith('/subcategories') || path.endsWith('/units')) return route.fulfill({ json: { items: [], total: 0 } })
    if (path.endsWith('/questions')) return route.fulfill({ json: { items: [{ id: question.question_id, owner_city_id: city.id, code: question.code, active: true, latest_version: question }], total: 1 } })
    if (path === `/api/v1/instruments/${instrumentId}`) return route.fulfill({ json: {
      id: instrumentId, owner_city_id: city.id, code: 'TEST_INSTRUMENT', version: 1, name: 'Instrumen pengujian', status: 'DRAFT', row_version: 2, published_at: null,
      questions: [{ ...question, id: 'test-instrument-question', question_version_id: question.id, category, subcategory: null, sort_order: 0 }], rules: [],
    } })
    return route.fulfill({ status: 404, json: { code: 'NOT_FOUND', message: 'Tidak ditemukan.' } })
  })
}

test('source preview remains draft and cannot commit invalid rows', async ({ page }) => {
  await setup(page)
  await page.route('**/api/v1/imports/questions/preview', (route) => route.fulfill({ json: {
    file_hash: 'a'.repeat(64), create_count: 60, unchanged_count: 0,
    errors: [{ row: 2, message: 'Nomor sumber tidak valid.' }], rows: [],
  } }))
  await page.goto('/admin/pertanyaan')
  await expect(page.getByText('Jumlah fasilitas uji', { exact: true })).toBeVisible()
  await page.getByLabel('Pilih workbook atau JSON sumber').setInputFiles({ name: 'questions.json', mimeType: 'application/json', buffer: Buffer.from('[]') })
  await expect(page.getByText('Baris 2: Nomor sumber tidak valid.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Impor sebagai draft' })).toBeDisabled()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test('dynamic preview sends zero and publishes only after confirmed API response', async ({ page }) => {
  await setup(page)
  let published = false
  await page.route(`**/api/v1/instruments/${instrumentId}/validate`, async (route) => {
    expect(route.request().postDataJSON().answers.DYNAMIC_COUNT).toEqual({ state: 'ANSWERED', value: 0 })
    await route.fulfill({ json: { publish_errors: [], configuration_errors: [], blocking: false, results: [] } })
  })
  await page.route(`**/api/v1/instruments/${instrumentId}/publish`, async (route) => {
    published = true
    await route.fulfill({ status: 409, json: { code: 'STALE_VERSION', message: 'Instrumen berubah. Muat ulang sebelum publish.' } })
  })
  await page.goto(`/admin/instrumen/${instrumentId}`)
  await expect(page.getByRole('heading', { name: 'Instrumen pengujian', exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Publish dan kunci instrumen' })).toBeDisabled()
  await page.getByLabel('Status jawaban: Jumlah fasilitas uji', { exact: true }).selectOption('ANSWERED')
  await page.getByLabel('Jawaban: Jumlah fasilitas uji', { exact: true }).fill('0')
  await page.getByRole('button', { name: 'Uji contoh jawaban' }).click()
  await expect(page.getByText('Konfigurasi memenuhi pemeriksaan publish.')).toBeVisible()
  await page.getByLabel('Saya telah memeriksa konfigurasi dan hasil uji sebelum publish.').check()
  await page.getByRole('button', { name: 'Publish dan kunci instrumen' }).click()
  await expect(page.getByRole('alert')).toContainText('Instrumen berubah.')
  await expect(page.getByText('Instrumen berhasil dipublikasikan dan terkunci.')).toHaveCount(0)
  expect(published).toBe(true)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test('rule builder stores a declarative rule and marks unsaved changes', async ({ page }) => {
  await setup(page)
  await page.goto(`/admin/instrumen/${instrumentId}`)
  await page.getByRole('button', { name: 'Tambahkan aturan', exact: true }).click()
  await expect(page.getByText('Ada perubahan lokal yang belum disimpan.', { exact: false })).toBeVisible()
  await page.getByLabel('Pesan aturan 1', { exact: true }).fill('Jumlah wajib diisi.')
  await page.getByLabel('Tipe aturan 1', { exact: true }).selectOption('MIN')
  await page.getByLabel('Nilai batas 1', { exact: true }).fill('0')
  await expect(page.getByRole('button', { name: 'Uji contoh jawaban' })).toBeDisabled()
  await expect(page.getByRole('button', { name: 'Publish dan kunci instrumen' })).toBeDisabled()
  await page.route(`**/api/v1/instruments/${instrumentId}/rules`, async (route) => {
    const payload = route.request().postDataJSON()
    expect(payload.rules[0].rule_type).toBe('MIN')
    expect(payload.rules[0].expression).toEqual({ question: question.code, value: '0' })
    await route.fulfill({ status: 422, json: { code: 'INVALID_RULES', message: 'Aturan belum berhasil disimpan.' } })
  })
  await page.getByRole('button', { name: 'Simpan aturan', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('Aturan belum berhasil disimpan.')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
