import { afterEach, describe, expect, it, vi } from 'vitest'
import { fetchHealth } from '../../src/api/health'

afterEach(() => vi.unstubAllGlobals())

describe('health API', () => {
  it('requires a confirmed response for both probes', async () => {
    const fetch = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ status: 'ok' })))
      .mockResolvedValueOnce(new Response(JSON.stringify({ status: 'ready' })))
    vi.stubGlobal('fetch', fetch)
    expect(await fetchHealth()).toEqual({ live: 'ok', ready: 'ok' })
    expect(fetch.mock.calls[0]?.[0]).toBe('/api/v1/health/live')
    expect(fetch.mock.calls[1]?.[0]).toBe('/api/v1/health/ready')
  })

  it('keeps live available when readiness fails', async () => {
    vi.stubGlobal('fetch', vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ status: 'ok' })))
      .mockResolvedValueOnce(new Response('{}', { status: 503 })))
    expect(await fetchHealth()).toEqual({ live: 'ok', ready: 'unavailable' })
  })

  it.each(['network', 'html', 'invalid-contract'])('handles %s without reporting success', async (kind) => {
    const fetch = vi.fn()
    if (kind === 'network') fetch.mockRejectedValue(new TypeError('Failed to fetch'))
    else if (kind === 'html') fetch.mockImplementation(async () => new Response('<html>SPA</html>'))
    else fetch.mockImplementation(async () => new Response(JSON.stringify({ status: 'unknown' })))
    vi.stubGlobal('fetch', fetch)
    expect(await fetchHealth()).toEqual({ live: 'unavailable', ready: 'unavailable' })
  })
})
