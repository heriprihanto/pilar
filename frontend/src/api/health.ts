export type ProbeState = 'ok' | 'unavailable'

export interface HealthResult {
  live: ProbeState
  ready: ProbeState
}

const baseUrl = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')

async function probe(path: string, expectedStatus: string): Promise<ProbeState> {
  try {
    const response = await fetch(`${baseUrl}/health/${path}`, {
      signal: AbortSignal.timeout(6000), cache: 'no-store',
      headers: { Accept: 'application/json' },
    })
    if (!response.ok) return 'unavailable'
    const body: unknown = await response.json()
    if (typeof body !== 'object' || body === null || !('status' in body)) return 'unavailable'
    return body.status === expectedStatus ? 'ok' : 'unavailable'
  } catch {
    return 'unavailable'
  }
}

export async function fetchHealth(): Promise<HealthResult> {
  const [live, ready] = await Promise.all([probe('live', 'ok'), probe('ready', 'ready')])
  return { live, ready }
}
