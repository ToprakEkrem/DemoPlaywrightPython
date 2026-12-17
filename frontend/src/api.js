// Thin API client. Every failure becomes an ApiError with a `kind`, so the UI can
// tell a validation problem (client) apart from an outage (network/timeout/server).

export const API_TIMEOUT_MS = 3000

export class ApiError extends Error {
  constructor(message, { status = 0, kind = 'client', detail = null } = {}) {
    super(message)
    this.status = status
    this.kind = kind // 'client' | 'auth' | 'conflict' | 'server' | 'network' | 'timeout'
    this.detail = detail
  }

  get isOutage() {
    return ['server', 'network', 'timeout'].includes(this.kind)
  }
}

function messageFrom(data, status) {
  const detail = data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        const msg = String(d.msg || '').replace(/^Value error, /, '')
        const field = d.loc?.length > 1 ? d.loc[d.loc.length - 1] : null
        return field && typeof field === 'string' ? `${field}: ${msg}` : msg
      })
      .join('\n')
  }
  return `Request failed (HTTP ${status})`
}

function kindFor(status) {
  if (status === 401) return 'auth'
  if (status === 409) return 'conflict'
  if (status >= 500) return 'server'
  return 'client'
}

export async function request(path, { method = 'GET', body, token } = {}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), API_TIMEOUT_MS)
  let res
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers: {
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    })
  } catch (err) {
    if (err.name === 'AbortError') {
      throw new ApiError('The server is taking too long to respond.', { kind: 'timeout' })
    }
    throw new ApiError('Cannot reach the server.', { kind: 'network' })
  } finally {
    clearTimeout(timer)
  }

  if (res.status === 204) return null
  let data = null
  try {
    data = await res.json()
  } catch {
    /* non-JSON body, e.g. a proxy error page */
  }
  if (!res.ok) {
    const kind = kindFor(res.status)
    const message = kind === 'server' ? 'The server reported an error.' : messageFrom(data, res.status)
    throw new ApiError(message, { status: res.status, kind, detail: data })
  }
  return data
}

export const api = {
  login: (username, password) => request('/auth/login', { method: 'POST', body: { username, password } }),
  logout: (token) => request('/auth/logout', { method: 'POST', token }),
  me: (token) => request('/me', { token }),
  zones: (token) => request('/zones', { token }),
  history: (token, id) => request(`/zones/${id}/history`, { token }),
  createZone: (token, data) => request('/zones', { method: 'POST', body: data, token }),
  updateDraft: (token, id, data, baseRevision) =>
    request(`/zones/${id}/draft`, { method: 'PUT', body: { ...data, base_revision: baseRevision }, token }),
  discard: (token, id, baseRevision) =>
    request(`/zones/${id}/discard`, { method: 'POST', body: { base_revision: baseRevision }, token }),
  publish: (token, id, baseRevision) =>
    request(`/zones/${id}/publish`, { method: 'POST', body: { base_revision: baseRevision }, token }),
}
