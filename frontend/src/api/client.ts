const TOKEN_KEY = 'vf_token'

export function getToken() { return localStorage.getItem(TOKEN_KEY) }
export function setToken(t: string | null) {
  if (t) localStorage.setItem(TOKEN_KEY, t)
  else localStorage.removeItem(TOKEN_KEY)
}

export async function api<T = any>(path: string, opts: RequestInit = {}, auth = true): Promise<T> {
  const headers: Record<string, string> = { ...(opts.headers as any || {}) }
  const isFormData = opts.body instanceof FormData
  if (!isFormData && opts.body && !headers['Content-Type']) headers['Content-Type'] = 'application/json'
  if (auth) {
    const tok = getToken()
    if (tok) headers['Authorization'] = `Bearer ${tok}`
  }
  const res = await fetch(path, { ...opts, headers })
  const ct = res.headers.get('content-type') || ''
  const data = ct.includes('application/json') ? await res.json() : await res.text()
  if (!res.ok) {
    const msg = (data && (data as any).detail) || (typeof data === 'string' ? data : `HTTP ${res.status}`)
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg))
  }
  return data as T
}
