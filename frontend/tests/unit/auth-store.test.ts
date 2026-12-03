import { beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from '../../src/stores/auth'
import { api, clearAccess, csrfCookie, refreshAccess } from '../../src/api/client'

vi.mock('../../src/api/client', () => ({ api: vi.fn(), clearAccess: vi.fn(), csrfCookie: vi.fn(), refreshAccess: vi.fn() }))
beforeEach(() => { setActivePinia(createPinia()); vi.resetAllMocks() })

it('does not attempt refresh without a session cookie', async () => {
  vi.mocked(csrfCookie).mockReturnValue('')
  const store = useAuthStore()
  await store.initialize()
  expect(refreshAccess).not.toHaveBeenCalled()
  expect(store.profile).toBeNull()
  expect(store.can('users.manage')).toBe(false)
})

it('loads permission from the server after a confirmed refresh', async () => {
  vi.mocked(refreshAccess).mockResolvedValue()
  vi.mocked(api).mockResolvedValue({ id: 'test-user', display_name: 'Uji', assignments: [{ role_code: 'RT_OPERATOR', permissions: ['regions.read'], region_id: 'test-rt' }] })
  const store = useAuthStore()
  await store.completeLogin()
  expect(store.can('regions.read')).toBe(true)
  expect(store.can('users.manage')).toBe(false)
})

it('keeps the profile until logout is confirmed', async () => {
  const store = useAuthStore()
  store.profile = { id: 'test-user', email: 'user@example.org', display_name: 'Uji', active: true, assignments: [] }
  vi.mocked(api).mockRejectedValue(new Error('Tidak terhubung'))
  await expect(store.logout()).rejects.toThrow('Tidak terhubung')
  expect(store.profile?.id).toBe('test-user')
  vi.mocked(api).mockResolvedValue(undefined)
  await store.logout()
  expect(store.profile).toBeNull()
  expect(clearAccess).toHaveBeenCalled()
})
