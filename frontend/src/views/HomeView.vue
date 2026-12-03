<script setup lang="ts">
import ServiceStatus from '../components/ServiceStatus.vue'
const stages = ['RT', 'RW', 'Kelurahan', 'Kecamatan', 'BAPPERIDA']
</script>

<template>
  <div class="page-intro">
    <p class="eyebrow">Pendataan semesteran</p>
    <h1>Pendataan lingkungan<br class="desktop-break" /> Kota Tegal</h1>
    <p class="lead">Satu tempat untuk menghimpun data lingkungan RT dan memeriksanya secara berjenjang.</p>
  </div>
  <div class="home-grid">
    <section class="preparation" aria-labelledby="preparation-title">
      <span class="status-label">Persiapan pendataan</span>
      <h2 id="preparation-title">Ruang pendataan sedang disiapkan</h2>
      <p>Periode pendataan belum tersedia. Gunakan akun Google yang telah didaftarkan administrator untuk mengakses PILAR.</p>
      <div class="process">
        <h3>Alur pendataan</h3>
        <ol aria-label="Urutan pengisian dan validasi">
          <li v-for="(stage, index) in stages" :key="stage">
            <span class="stage-index" aria-hidden="true">{{ index + 1 }}</span>
            <span>{{ stage }}</span>
          </li>
        </ol>
        <p>RT mengisi data. RW hingga BAPPERIDA memvalidasi secara berurutan.</p>
      </div>
    </section>
    <ServiceStatus />
  </div>
</template>
