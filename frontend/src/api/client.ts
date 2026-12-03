export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public details: Record<string, unknown>[] = []) { super(message) }
}

export const apiBase = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
let accessToken = ''
let expiresAt = 0
let pendingRefresh: Promise<void> | null = null

export function clearAccess() { accessToken = ''; expiresAt = 0 }
export function csrfCookie() {
  return document.cookie.split('; ').find((row) => row.startsWith('pilar_csrf='))?.split('=')[1] || ''
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  if (options.body) headers.set('Content-Type', 'application/json')
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
  if (path === '/auth/refresh' || path === '/auth/logout') headers.set('X-CSRF-Token', csrfCookie())
  let response: Response
  try {
    response = await fetch(apiBase + path, { ...options, headers, credentials: 'include', signal: AbortSignal.timeout(15000) })
  } catch { throw new ApiError(0, 'NETWORK_ERROR', 'Layanan tidak dapat dihubungi. Periksa koneksi Anda.') }
  if (!response.ok) {
    const error = await response.json().catch(() => ({})) as { code?: string; message?: string; details?: Record<string, unknown>[] }
    throw new ApiError(response.status, error.code || 'REQUEST_FAILED', error.message || 'Permintaan tidak berhasil.', Array.isArray(error.details) ? error.details : [])
  }
  return response.status === 204 ? undefined as T : response.json() as Promise<T>
}

export function refreshAccess(): Promise<void> {
  if (!pendingRefresh) {
    pendingRefresh = request<{ access_token: string; expires_in: number }>('/auth/refresh', { method: 'POST' })
      .then((result) => { accessToken = result.access_token; expiresAt = Date.now() + result.expires_in * 1000 })
      .catch((error: unknown) => { clearAccess(); throw error })
      .finally(() => { pendingRefresh = null })
  }
  return pendingRefresh
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  if (accessToken && expiresAt <= Date.now() + 30000 && !path.startsWith('/auth/')) await refreshAccess()
  try { return await request<T>(path, options) }
  catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      clearAccess()
      window.dispatchEvent(new Event('pilar-session-ended'))
    }
    throw error
  }
}

export function jsonBody(value: unknown): RequestInit { return { body: JSON.stringify(value) } }
