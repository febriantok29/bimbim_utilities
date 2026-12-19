import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import Tooltip from 'primevue/tooltip'
import { createApp } from 'vue'
import App from './App.vue'
import { startAppearance } from './appearance'
import { router } from './router'
import './styles/main.css'
import { preset } from './theme'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(PrimeVue, { theme: { preset, options: { darkModeSelector: '.app-dark', cssLayer: false } }, ripple: true })
app.use(ToastService)
app.directive('tooltip', Tooltip)
startAppearance()
app.mount('#app')
