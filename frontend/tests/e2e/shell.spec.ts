import { expect, test } from '@playwright/test'

test('Indonesian shell, navigation, direct routes and responsive width', async ({ page }) => {
  await page.route('**/api/v1/health/*', (route) => route.fulfill({
    json: { status: route.request().url().endsWith('/live') ? 'ok' : 'ready' },
  }))
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Pendataan lingkungan')
  await expect(page.getByText('Layanan terhubung. Fitur pendataan sedang disiapkan.')).toBeVisible()
  expect(await page.locator('html').getAttribute('lang')).toBe('id')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await page.getByRole('navigation').getByRole('link', { name: 'Status layanan' }).click()
  await expect(page).toHaveURL('/status')
  await expect(page.getByRole('main')).toBeFocused()
  await page.reload()
  await expect(page.getByRole('heading', { level: 1, name: 'Status layanan' })).toBeVisible()
  await page.goto('/alamat-tidak-ada')
  await expect(page.getByRole('heading', { name: 'Alamat ini belum tersedia' })).toBeVisible()
  await page.getByRole('link', { name: 'Kembali ke beranda' }).click()
  await expect(page).toHaveURL('/')
})

test('failure and retry reflect actual server responses', async ({ page }) => {
  let ready = false
  await page.route('**/api/v1/health/*', (route) => {
    const live = route.request().url().endsWith('/live')
    return route.fulfill({ status: live || ready ? 200 : 503, json: { status: live ? 'ok' : 'ready' } })
  })
  await page.goto('/status')
  await expect(page.getByText('Belum siap', { exact: true })).toBeVisible()
  ready = true
  await page.getByRole('button', { name: 'Periksa layanan' }).click()
  await expect(page.getByText('Siap', { exact: true })).toBeVisible()
})

test('loading is announced and keyboard skip link works', async ({ page }) => {
  await page.route('**/api/v1/health/*', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 700))
    await route.fulfill({ json: { status: route.request().url().endsWith('/live') ? 'ok' : 'ready' } })
  })
  await page.goto('/')
  await expect(page.getByRole('status')).toContainText('Memeriksa ketersediaan layanan')
  await expect(page.getByRole('button', { name: 'Periksa layanan' })).toBeDisabled()
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Lewati ke konten utama' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('main')).toBeFocused()
})
