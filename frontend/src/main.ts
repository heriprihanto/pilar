import { createApp } from 'vue'
import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Aura from '@primeuix/themes/aura'
import { definePreset } from '@primeuix/themes'
import App from './App.vue'
import { router } from './router'
import './style.css'

const theme = definePreset(Aura, { semantic: { primary: {
  50: '{teal.50}', 100: '{teal.100}', 200: '{teal.200}', 300: '{teal.300}',
  400: '{teal.400}', 500: '{teal.500}', 600: '{teal.600}', 700: '{teal.700}',
  800: '{teal.800}', 900: '{teal.900}', 950: '{teal.950}',
} } })

createApp(App)
  .use(createPinia())
  .use(router)
  .use(PrimeVue, { theme: { preset: theme, options: { darkModeSelector: false } } })
  .mount('#app')
