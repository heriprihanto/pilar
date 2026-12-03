<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api, apiBase } from '../api/client'
const available = ref(false)
const loading = ref(true)
const error = ref('')
const route = useRoute()
onMounted(async () => {
  try { available.value = (await api<{ google_available: boolean }>('/auth/config')).google_available }
  catch (cause) { error.value = cause instanceof Error ? cause.message : 'Layanan tidak dapat dihubungi.' }
  finally { loading.value = false }
})
</script>
<template>
  <div class="page-intro compact"><p class="eyebrow">Akses PILAR</p><h1>Masuk ke PILAR</h1><p class="lead">Gunakan akun Google yang telah didaftarkan administrator.</p></div>
  <section class="service-panel login-panel" :aria-busy="loading">
    <p v-if="route.query.error === 'google_cancelled'" role="status" class="form-note">Proses masuk dibatalkan. Silakan coba kembali.</p>
    <p v-if="loading" role="status">Memeriksa layanan login…</p>
    <p v-else-if="error" role="alert">{{ error }}</p>
    <a v-else-if="available" class="primary-link" :href="apiBase + '/auth/google/start'">Masuk dengan Google</a>
    <p v-else role="status">Login Google belum tersedia. Hubungi administrator untuk menyiapkan akses.</p>
    <p class="form-note">Akun Google tidak otomatis memperoleh hak akses. Role dan wilayah ditetapkan oleh administrator PILAR.</p>
  </section>
</template>
