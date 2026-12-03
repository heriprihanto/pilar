<script setup lang="ts">
import { onMounted } from 'vue'
import Button from 'primevue/button'
import { useHealthStore } from '../stores/health'

const health = useHealthStore()
onMounted(() => { if (!health.result) void health.check() })
</script>

<template>
  <section class="service-panel" aria-labelledby="service-title" :aria-busy="health.loading">
    <div class="panel-heading">
      <h2 id="service-title">Ketersediaan layanan</h2>
      <span class="panel-label">PILAR</span>
    </div>
    <div role="status" aria-live="polite" class="probe-results">
      <p v-if="health.loading">Memeriksa ketersediaan layanan…</p>
      <p v-else-if="!health.result">Status layanan belum diperiksa.</p>
      <template v-else>
        <dl>
          <div><dt>Koneksi layanan</dt><dd>{{ health.result.live === 'ok' ? 'Terhubung' : 'Tidak terhubung' }}</dd></div>
          <div><dt>Kesiapan layanan</dt><dd>{{ health.result.ready === 'ok' ? 'Siap' : 'Belum siap' }}</dd></div>
        </dl>
        <p v-if="health.result.live !== 'ok' || health.result.ready !== 'ok'" class="service-error">
          Layanan belum tersedia sepenuhnya. Silakan periksa kembali beberapa saat lagi.
        </p>
        <p v-else class="service-ok">Layanan terhubung. Fitur pendataan sedang disiapkan.</p>
      </template>
    </div>
    <Button label="Periksa layanan" :loading="health.loading" :disabled="health.loading" @click="health.check" />
  </section>
</template>
