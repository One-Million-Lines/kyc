import { createContext, useContext, useEffect, useState, ReactNode } from 'react'
import { me, logout as doLogout } from '../api/auth'
import { getToken } from '../api/client'

type Ctx = { user: any; loading: boolean; refresh: () => Promise<void>; logout: () => void }
const AuthCtx = createContext<Ctx>(null as any)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const refresh = async () => {
    if (!getToken()) { setUser(null); setLoading(false); return }
    try { setUser(await me()) } catch { setUser(null); doLogout() }
    setLoading(false)
  }
  useEffect(() => { refresh() }, [])
  return (
    <AuthCtx.Provider value={{ user, loading, refresh, logout: () => { doLogout(); setUser(null) } }}>
      {children}
    </AuthCtx.Provider>
  )
}
export function useAuth() { return useContext(AuthCtx) }
