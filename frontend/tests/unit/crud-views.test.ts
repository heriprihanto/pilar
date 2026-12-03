import { describe, expect, it, vi, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import RegionsView from '../../src/views/RegionsView.vue'
import UsersView from '../../src/views/UsersView.vue'
import MetadataView from '../../src/views/MetadataView.vue'
import QuestionsView from '../../src/views/QuestionsView.vue'
import InstrumentsView from '../../src/views/InstrumentsView.vue'
import { useAuthStore } from '../../src/stores/auth'
import { api } from '../../src/api/client'

vi.mock('../../src/api/client', () => ({
  api: vi.fn(),
  jsonBody: (body: unknown) => ({ body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } }),
}))

const mockPush = vi.fn()
vi.mock('vue-router', () => ({
  useRouter: () => ({ push: mockPush }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

const globalConfig = {
  plugins: [PrimeVue],
  stubs: {
    teleport: true,
    RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
  },
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.resetAllMocks()
})

describe('CRUD views with DataTable and Dialog', () => {
  it('renders RegionsView DataTable and opens Dialog on Tambah/Kelola', async () => {
    const auth = useAuthStore()
    auth.profile = {
      id: 'u1',
      email: 'admin@example.org',
      display_name: 'Admin',
      active: true,
      assignments: [{ role_code: 'SUPERADMIN', region_id: null, permissions: ['regions.read', 'regions.manage'] }],
    }
    vi.mocked(api).mockResolvedValue([
      {
        id: 'c1',
        parent_id: null,
        level: 'CITY',
        code: 'TEGAL',
        name: 'Kota Tegal',
        active: true,
        children: [
          {
            id: 'd1',
            parent_id: 'c1',
            level: 'DISTRICT',
            code: '337601',
            name: 'Tegal Barat',
            active: true,
            children: [
              {
                id: 'v1',
                parent_id: 'd1',
                level: 'VILLAGE',
                code: '3376011001',
                name: 'Pesurungan Kidul',
                active: true,
                children: [],
              },
            ],
          },
        ],
      },
    ])

    const wrapper = mount(RegionsView, { global: globalConfig })
    await flushPromises()

    expect(wrapper.find('.p-datatable').exists()).toBe(true)
    expect(wrapper.text()).toContain('Pilih kecamatan atau kelurahan terlebih dahulu untuk menampilkan data wilayah.')
    expect(wrapper.find('tbody').text()).not.toContain('Pesurungan Kidul')
    expect(wrapper.find('#region-code').exists()).toBe(false)

    await wrapper.get('#filter-district').setValue('d1')
    await flushPromises()
    expect(wrapper.find('tbody').text()).toContain('Tegal Barat')
    expect(wrapper.find('tbody').text()).toContain('Pesurungan Kidul')

    await wrapper.get('.panel-toolbar button').trigger('click')
    await flushPromises()
    expect(wrapper.find('#region-code').exists()).toBe(true)
    wrapper.unmount()
  })

  it('renders UsersView DataTable and keeps create Dialog open with error on failure', async () => {
    vi.mocked(api).mockImplementation(async (path: string, init?: RequestInit) => {
      if (path === '/roles') return [{ code: 'RT_OPERATOR', name: 'Operator RT', scope_level: 'RT', permissions: [] }]
      if (path === '/regions/tree') return []
      if (path.startsWith('/users?') || path === '/users?page=1&page_size=20') {
        return { items: [{ id: 'u1', email: 'a@example.org', display_name: 'Pengguna Satu', active: true }], total: 1, page: 1, page_size: 20 }
      }
      if (path === '/users' && init?.method === 'POST') {
        throw new Error('Email sudah terdaftar.')
      }
      return {}
    })

    const wrapper = mount(UsersView, { global: globalConfig })
    await flushPromises()

    expect(wrapper.find('.p-datatable').exists()).toBe(true)
    expect(wrapper.text()).toContain('Pengguna Satu')
    expect(wrapper.find('#user-email').exists()).toBe(false)

    await wrapper.get('.panel-toolbar button').trigger('click')
    await flushPromises()
    await wrapper.get('#user-email').setValue('dup@example.org')
    await wrapper.get('#user-name').setValue('Duplikat')
    await wrapper.get('form.dialog-form').trigger('submit')
    await flushPromises()

    expect(wrapper.find('[role="alert"]').text()).toContain('Email sudah terdaftar.')
    expect((wrapper.get('#user-email').element as HTMLInputElement).value).toBe('dup@example.org')
    wrapper.unmount()
  })

  it('renders MetadataView DataTable and opens Dialog for creating metadata', async () => {
    vi.mocked(api).mockImplementation(async (path: string) => {
      if (path === '/metadata/cities') return [{ id: 'c1', name: 'Kota Tegal', code: 'TEGAL' }]
      if (path.startsWith('/categories')) {
        return { items: [{ id: 'cat1', owner_city_id: 'c1', code: 'AIR', name: 'Air Bersih', active: true }], total: 1, page: 1, page_size: 100 }
      }
      return { items: [], total: 0, page: 1, page_size: 100 }
    })

    const wrapper = mount(MetadataView, { global: globalConfig })
    await flushPromises()

    expect(wrapper.find('.p-datatable').exists()).toBe(true)
    expect(wrapper.text()).toContain('Air Bersih')
    expect(wrapper.find('#metadata-code').exists()).toBe(false)

    await wrapper.get('.panel-toolbar button').trigger('click')
    await flushPromises()
    expect(wrapper.find('#metadata-code').exists()).toBe(true)
    wrapper.unmount()
  })

  it('renders QuestionsView DataTable and opens Dialog on Buat pertanyaan baru', async () => {
    const qVersion = {
      id: 'qv1',
      question_id: 'q1',
      owner_city_id: 'c1',
      code: 'Q_SAMPLE',
      version: 1,
      category_id: 'cat1',
      subcategory_id: null,
      unit_id: null,
      unit_snapshot: null,
      question_text: 'Jumlah TPS aktif',
      operational_definition: 'Definisi',
      instructions: '',
      data_coordination: '',
      source_page: '',
      answer_type: 'integer',
      required: true,
      allow_na: true,
      config: {},
      aggregation_type: 'SUM',
      compatibility_key: '',
      reviewed: false,
      options: [],
    }
    vi.mocked(api).mockImplementation(async (path: string) => {
      if (path === '/metadata/cities') return [{ id: 'c1', name: 'Kota Tegal', code: 'TEGAL' }]
      if (path.startsWith('/questions?')) {
        return { items: [{ id: 'q1', owner_city_id: 'c1', code: 'Q_SAMPLE', active: true, latest_version: qVersion }], total: 1, page: 1, page_size: 20 }
      }
      return { items: [], total: 0, page: 1, page_size: 100 }
    })

    const wrapper = mount(QuestionsView, { global: globalConfig })
    await flushPromises()

    expect(wrapper.find('.p-datatable').exists()).toBe(true)
    expect(wrapper.text()).toContain('Jumlah TPS aktif')
    expect(wrapper.find('#manual-question-code').exists()).toBe(false)

    await wrapper.get('.panel-toolbar button').trigger('click')
    await flushPromises()
    expect(wrapper.find('#manual-question-code').exists()).toBe(true)
    wrapper.unmount()
  })

  it('renders InstrumentsView DataTable and opens Dialog on Buat instrumen baru', async () => {
    vi.mocked(api).mockImplementation(async (path: string) => {
      if (path === '/metadata/cities') return [{ id: 'c1', name: 'Kota Tegal', code: 'TEGAL' }]
      if (path.startsWith('/instruments?')) {
        return {
          items: [{ id: 'i1', owner_city_id: 'c1', code: 'INST_2026', version: 1, name: 'Instrumen Lingkungan 2026', status: 'DRAFT', row_version: 1, published_at: null }],
          total: 1,
          page: 1,
          page_size: 20,
        }
      }
      return {}
    })

    const wrapper = mount(InstrumentsView, { global: globalConfig })
    await flushPromises()

    expect(wrapper.find('.p-datatable').exists()).toBe(true)
    expect(wrapper.text()).toContain('Instrumen Lingkungan 2026')
    expect(wrapper.find('#instrument-code').exists()).toBe(false)

    await wrapper.get('.panel-toolbar button').trigger('click')
    await flushPromises()
    expect(wrapper.find('#instrument-code').exists()).toBe(true)
    wrapper.unmount()
  })
})
