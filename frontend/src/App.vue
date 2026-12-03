<script setup lang="ts">
import { nextTick, watch, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import { useAuthStore } from './stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const sessionError = ref('')
const signingOut = ref(false)
function sessionEnded() { auth.clear(); sessionError.value = 'Sesi berakhir. Silakan masuk kembali.'; void router.replace('/login') }
async function logout() {
  signingOut.value = true
  try { await auth.logout(); sessionError.value = ''; await router.replace('/login') }
  catch (error) { sessionError.value = error instanceof Error ? error.message : 'Keluar belum berhasil.' }
  finally { signingOut.value = false }
}
onMounted(() => window.addEventListener('pilar-session-ended', sessionEnded))
onUnmounted(() => window.removeEventListener('pilar-session-ended', sessionEnded))
watch(() => route.path, async () => {
  await nextTick()
  document.querySelector<HTMLElement>('#main-content')?.focus()
})
</script>

<template>
  <a class="skip-link" href="#main-content">Lewati ke konten utama</a>
  <header class="site-header">
    <div class="header-inner">
      <RouterLink class="brand" to="/" aria-label="PILAR — Beranda">
        <span class="brand-name">PILAR<span class="brand-mark" aria-hidden="true">.</span></span>
        <span class="brand-context">BAPPERIDA · KOTA TEGAL</span>
      </RouterLink>
      <nav aria-label="Navigasi utama">
        <RouterLink to="/" exact-active-class="active">Beranda</RouterLink>
        <RouterLink to="/status" exact-active-class="active">Status layanan</RouterLink>
        <RouterLink v-if="auth.can('regions.read')" to="/admin/wilayah" exact-active-class="active">Wilayah</RouterLink>
        <RouterLink v-if="auth.can('users.manage')" to="/admin/pengguna" exact-active-class="active">Pengguna</RouterLink>
        <RouterLink v-if="auth.can('instruments.manage')" to="/admin/pertanyaan" exact-active-class="active">Pertanyaan</RouterLink>
        <RouterLink v-if="auth.can('instruments.manage')" to="/admin/instrumen" exact-active-class="active">Instrumen</RouterLink>
        <RouterLink v-if="auth.can('audit.read')" to="/admin/audit" exact-active-class="active">Audit</RouterLink>
        <Button v-if="auth.profile" label="Keluar" :loading="signingOut" :disabled="signingOut" @click="logout" />
        <RouterLink v-else to="/login" exact-active-class="active">Masuk</RouterLink>
      </nav>
    </div>
  </header>
  <main id="main-content" tabindex="-1" class="page-content">
    <p v-if="sessionError" role="alert" class="error-message">{{ sessionError }}</p>
    <p v-if="auth.profile" class="signed-in">{{ auth.profile.display_name }}</p>
    <RouterView :key="route.path" />
  </main>
  <footer class="site-footer">
    <span>Pendataan dan Informasi Lingkungan Antarwilayah</span>
    <span>Pemerintah Kota Tegal</span>
  </footer>
</template>
