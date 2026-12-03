import { expect, test, type Page } from '@playwright/test'

const admin = { id: '11111111-1111-4111-8111-111111111111', email: 'admin@example.org', display_name: 'Administrator uji', active: true,
  assignments: [{ role_code: 'SUPERADMIN', region_id: null, permissions: ['users.manage', 'regions.read', 'regions.manage', 'audit.read'] }] }
const city = { id: '22222222-2222-4222-8222-222222222222', parent_id: null, level: 'CITY', code: 'CITY', name: 'Kota pengujian', active: true, children: [] }

async function authenticated(page: Page) {
  await page.context().addCookies([{ name: 'pilar_csrf', value: 'test-only-csrf', url: 'http://127.0.0.1:5173' }])
  await page.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url())
    if (url.pathname.endsWith('/auth/refresh')) return route.fulfill({ json: { access_token: 'test-only-access', expires_in: 900 } })
    if (url.pathname.endsWith('/auth/me')) return route.fulfill({ json: admin })
    if (url.pathname.endsWith('/health/live')) return route.fulfill({ json: { status: 'ok' } })
    if (url.pathname.endsWith('/health/ready')) return route.fulfill({ json: { status: 'ready' } })
    if (url.pathname.endsWith('/roles')) return route.fulfill({ json: [{ code: 'RT_OPERATOR', name: 'Operator RT', scope_level: 'RT', permissions: ['regions.read'] }] })
    if (url.pathname.endsWith('/regions/tree')) return route.fulfill({ json: [city] })
    if (url.pathname.endsWith('/users')) return route.fulfill({ json: { items: [admin], total: 1, page: 1, page_size: 20 } })
    return route.fulfill({ status: 404, json: { code: 'NOT_FOUND', message: 'Tidak ditemukan.' } })
  })
}

test('protected navigation redirects to Google login for an anonymous visitor', async ({ page }) => {
  await page.route('**/api/v1/auth/config', (route) => route.fulfill({ json: { google_available: true } }))
  await page.goto('/admin/pengguna')
  await expect(page).toHaveURL('/login')
  await expect(page.getByRole('link', { name: 'Masuk dengan Google' })).toHaveAttribute('href', '/api/v1/auth/google/start')
})

test('account creation waits for server confirmation and preserves input on failure', async ({ page }) => {
  await authenticated(page)
  let finish!: () => void
  await page.route('**/api/v1/users', async (route) => {
    if (route.request().method() !== 'POST') return route.fallback()
    await new Promise<void>((resolve) => { finish = resolve })
    await route.fulfill({ status: 409, json: { code: 'DATA_CONFLICT', message: 'Email sudah terdaftar.' } })
  })
  await page.goto('/admin/pengguna')
  await page.getByRole('button', { name: 'Tambah akun', exact: true }).click()
  await page.getByLabel('Email Google', { exact: true }).fill('new-user@example.org')
  await page.getByLabel('Nama tampilan', { exact: true }).fill('Pengguna uji')
  const submitted = page.waitForRequest((request) => request.url().endsWith('/users') && request.method() === 'POST')
  await page.getByRole('button', { name: 'Daftarkan akun', exact: true }).click()
  await submitted
  await expect(page.getByRole('button', { name: 'Daftarkan akun', exact: true })).toBeDisabled()
  await expect(page.getByText('Akun berhasil didaftarkan.')).toHaveCount(0)
  await expect.poll(() => typeof finish).toBe('function')
  finish()
  await expect(page.getByRole('alert')).toContainText('Email sudah terdaftar.')
  await expect(page.getByLabel('Email Google', { exact: true })).toHaveValue('new-user@example.org')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test('invalid Excel preview blocks committing all rows', async ({ page }) => {
  await authenticated(page)
  await page.route('**/api/v1/regions/import/preview', (route) => route.fulfill({ json: {
    file_hash: 'a'.repeat(64), create_count: 0, unchanged_count: 0,
    rows: [], errors: [{ row: 2, message: 'Jenjang induk tidak sesuai.' }],
  } }))
  await page.goto('/admin/wilayah')
  await expect(page.getByText('Pilih kecamatan atau kelurahan terlebih dahulu untuk menampilkan data wilayah.')).toBeVisible()
  await page.getByLabel('Pilih workbook wilayah (.xlsx)').setInputFiles({ name: 'test.xlsx', mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', buffer: Buffer.from('mocked-workbook') })
  await expect(page.getByText('Baris 2: Jenjang induk tidak sesuai.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Impor wilayah', exact: true })).toBeDisabled()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
