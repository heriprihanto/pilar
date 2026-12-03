<script setup lang="ts">
import ServiceStatus from '../components/ServiceStatus.vue'
</script>
<template>
  <div class="page-intro compact">
    <p class="eyebrow">PILAR Kota Tegal</p>
    <h1>Status layanan</h1>
    <p class="lead">Periksa koneksi dan kesiapan layanan sebelum menggunakan PILAR.</p>
  </div>
  <div class="status-container"><ServiceStatus /></div>
</template>
