import { beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import ServiceStatus from '../../src/components/ServiceStatus.vue'
import { fetchHealth } from '../../src/api/health'

vi.mock('../../src/api/health', () => ({ fetchHealth: vi.fn() }))
beforeEach(() => setActivePinia(createPinia()))

it('renders an API-confirmed unavailable state and allows retry', async () => {
  vi.mocked(fetchHealth).mockResolvedValue({ live: 'ok', ready: 'unavailable' })
  const wrapper = mount(ServiceStatus, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  expect(wrapper.text()).toContain('Belum siap')
  expect(wrapper.text()).toContain('Silakan periksa kembali')
  vi.mocked(fetchHealth).mockResolvedValue({ live: 'ok', ready: 'ok' })
  await wrapper.get('button').trigger('click')
  await flushPromises()
  expect(wrapper.text()).toContain('Layanan terhubung.')
  expect(wrapper.text()).not.toContain('Belum siap')
  wrapper.unmount()
})
