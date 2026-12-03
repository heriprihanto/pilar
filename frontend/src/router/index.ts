import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import { useAuthStore } from '../stores/auth'

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/admin/metadata', component: () => import('../views/MetadataView.vue'), meta: { title: 'Master metadata', permission: 'instruments.manage' } },
    { path: '/admin/pertanyaan', component: () => import('../views/QuestionsView.vue'), meta: { title: 'Bank pertanyaan', permission: 'instruments.manage' } },
    { path: '/admin/instrumen', component: () => import('../views/InstrumentsView.vue'), meta: { title: 'Instrumen', permission: 'instruments.manage' } },
    { path: '/admin/instrumen/:id', component: () => import('../views/InstrumentEditorView.vue'), meta: { title: 'Builder instrumen', permission: 'instruments.manage' } },
    { path: '/login', component: () => import('../views/LoginView.vue'), meta: { title: 'Masuk' } },
    { path: '/auth/callback', component: () => import('../views/AuthCallbackView.vue'), meta: { title: 'Masuk' } },
    { path: '/admin/pengguna', component: () => import('../views/UsersView.vue'), meta: { title: 'Pengguna', permission: 'users.manage' } },
    { path: '/admin/wilayah', component: () => import('../views/RegionsView.vue'), meta: { title: 'Wilayah', permission: 'regions.read' } },
    { path: '/admin/audit', component: () => import('../views/AuditView.vue'), meta: { title: 'Audit', permission: 'audit.read' } },
    { path: '/', name: 'home', component: HomeView, meta: { title: 'Beranda' } },
    { path: '/status', name: 'status', component: () => import('../views/StatusView.vue'), meta: { title: 'Status layanan' } },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('../views/NotFoundView.vue'), meta: { title: 'Halaman tidak ditemukan' } },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (to.path !== '/auth/callback') await auth.initialize()
  if (to.meta.permission) {
    if (!auth.profile) return '/login'
    if (!auth.can(String(to.meta.permission))) return '/'
  }
})

router.afterEach((to) => {
  document.title = `${String(to.meta.title || 'PILAR')} — PILAR Kota Tegal`
})
