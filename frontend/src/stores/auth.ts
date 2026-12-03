import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { api, clearAccess, csrfCookie, refreshAccess } from '../api/client'

export interface Assignment { role_code: string; region_id: string | null; permissions: string[] }
export interface Profile { id: string; email: string; display_name: string; active: boolean; assignments: Assignment[] }

export const useAuthStore = defineStore('auth', () => {
  const profile = ref<Profile | null>(null)
  const initialized = ref(false)
  let pending: Promise<void> | null = null
  const permissions = computed(() => new Set(profile.value?.assignments.flatMap((a) => a.permissions) || []))
  function can(permission: string) { return permissions.value.has(permission) }
  function clear() { profile.value = null; clearAccess() }
  async function completeLogin() {
    await refreshAccess()
    profile.value = await api<Profile>('/auth/me')
    initialized.value = true
  }
  async function initialize() {
    if (initialized.value) return
    if (!pending) pending = (async () => {
      if (csrfCookie()) {
        try { await completeLogin() } catch { clear() }
      }
      initialized.value = true
    })().finally(() => { pending = null })
    await pending
  }
  async function logout() {
    await api('/auth/logout', { method: 'POST' })
    clear()
  }
  return { profile, initialized, permissions, can, clear, initialize, completeLogin, logout }
})
