import createClient, { type Middleware } from 'openapi-fetch'
import type { paths } from '@/types/api'
import router from '@/router/index.ts'
import { useUserStore } from '@/stores/user'
import { getCsrf } from '@/utils/utils'

const TIMEOUT_MS = 15_000
const SLOW_TIMEOUT_MS = 120_000

const isSlowPath = (url: string) =>
  /\/api\/import(csv)?(\/|$|\?)/.test(url)

const fetchWithTimeout: typeof fetch = async (input, init = {}) => {
  const url =
    typeof input === 'string' ? input
      : input instanceof URL ? input.href
      : input.url

  const ms = isSlowPath(url) ? SLOW_TIMEOUT_MS : TIMEOUT_MS
  
  const ctrl = new AbortController()
  const timer = setTimeout(
    () => ctrl.abort(new DOMException('timeout', 'TimeoutError')),
    ms,
  )
  const caller = init.signal
  if (caller) {
    if (caller.aborted) ctrl.abort(caller.reason)
    else caller.addEventListener('abort', () => ctrl.abort(caller.reason), { once: true })
  }
  try {
    return await fetch(input, { ...init, signal: ctrl.signal })
  } finally {
    clearTimeout(timer)
  }
}

export const client = createClient<paths>({
  baseUrl: import.meta.env.VITE_API_BASE_URL,
  credentials: "include",
  fetch: fetchWithTimeout,
})

const authMiddleware: Middleware = {
  onRequest({ request }) {
    if (!['PUT', 'POST', 'PATCH', 'DELETE'].includes(request.method)) return request
    const csrf = getCsrf()
    if (csrf) {
      request.headers.set('X-CSRF-TOKEN', csrf)
      // csrf is added for /logout, too, but will do no harm.
    } else {
      request.headers.delete('X-CSRF-TOKEN')
    }
    return request
  },
  
  async onResponse({ response }) {
    if (response.status === 401) {
      const userStore = useUserStore()
      userStore.unsetUser()
      router.push({ path: '/login', query: { redirect: router.currentRoute.value.fullPath } })
    }
    return response
  },
}

client.use(authMiddleware)
