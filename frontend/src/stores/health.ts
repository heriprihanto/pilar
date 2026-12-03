import { defineStore } from 'pinia'
import { ref } from 'vue'
import { fetchHealth, type HealthResult } from '../api/health'

export const useHealthStore = defineStore('health', () => {
  const loading = ref(false)
  const result = ref<HealthResult | null>(null)

  async function check() {
    if (loading.value) return
    loading.value = true
    try {
      result.value = await fetchHealth()
    } finally {
      loading.value = false
    }
  }

  return { loading, result, check }
})
