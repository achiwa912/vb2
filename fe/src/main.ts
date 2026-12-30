import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import './style.css'
import { useUserStore } from '@/stores/user'
import { registerSW } from 'virtual:pwa-register'

registerSW({ immediate: true })

const app = createApp(App)

app.use(createPinia())
app.use(router)

const userStore = useUserStore()
await userStore.loadUser()

app.mount('#app')
