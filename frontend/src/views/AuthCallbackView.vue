<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
const auth = useAuthStore()
const router = useRouter()
const error = ref('')
onMounted(async () => {
  try { await auth.completeLogin(); await router.replace('/') }
  catch (cause) { error.value = cause instanceof Error ? cause.message : 'Login tidak berhasil.' }
})
</script>
<template>
  <div class="page-intro compact"><h1>Menghubungkan akun</h1>
    <p v-if="error" role="alert" class="lead">{{ error }}</p><p v-else role="status" class="lead">Memverifikasi sesi PILAR…</p>
    <RouterLink v-if="error" class="text-link" to="/login">Kembali ke halaman masuk</RouterLink>
  </div>
</template>
