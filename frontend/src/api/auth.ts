import { api, setToken } from './client'

export async function login(email: string, password: string) {
  const r = await api<{ access_token: string; user: any }>('/api/auth/login', {
    method: 'POST', body: JSON.stringify({ email, password }),
  }, false)
  setToken(r.access_token)
  return r.user
}

export async function register(organization_name: string, full_name: string, email: string, password: string) {
  const r = await api<{ access_token: string; user: any }>('/api/auth/register', {
    method: 'POST', body: JSON.stringify({ organization_name, full_name, email, password }),
  }, false)
  setToken(r.access_token)
  return r.user
}

export async function me() {
  return api<any>('/api/auth/me')
}

export function logout() { setToken(null) }
