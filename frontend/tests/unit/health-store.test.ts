import { beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useHealthStore } from '../../src/stores/health'
import { fetchHealth, type HealthResult } from '../../src/api/health'

vi.mock('../../src/api/health', () => ({ fetchHealth: vi.fn() }))
beforeEach(() => setActivePinia(createPinia()))

it('prevents concurrent probes and waits for the API before displaying ready', async () => {
  let resolve!: (result: HealthResult) => void
  vi.mocked(fetchHealth).mockReturnValue(new Promise((done) => { resolve = done }))
  const store = useHealthStore()
  const first = store.check()
  await store.check()
  expect(store.loading).toBe(true)
  expect(store.result).toBeNull()
  expect(fetchHealth).toHaveBeenCalledTimes(1)
  resolve({ live: 'ok', ready: 'ok' })
  await first
  expect(store.loading).toBe(false)
  expect(store.result?.ready).toBe('ok')
})

it('clears loading if the API unexpectedly throws', async () => {
  vi.mocked(fetchHealth).mockRejectedValue(new Error('unexpected'))
  const store = useHealthStore()
  await expect(store.check()).rejects.toThrow('unexpected')
  expect(store.loading).toBe(false)
  expect(store.result).toBeNull()
})
