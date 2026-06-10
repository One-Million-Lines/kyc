import { FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { login } from '../api/auth'
import { Button, Card, Input, Label } from '../components/ui'
import { useAuth } from '../hooks/useAuth'

export default function LoginPage() {
  const [email, setEmail] = useState('demo@example.com')
  const [password, setPassword] = useState('demo1234')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const nav = useNavigate()
  const { refresh } = useAuth()
  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true); setError(null)
    try { await login(email, password); await refresh(); nav('/') }
    catch (err: any) { setError(err.message) }
    finally { setBusy(false) }
  }
  return (
    <div className="min-h-screen flex items-center justify-center px-4">
      <Card className="w-full max-w-md p-8">
        <h1 className="text-2xl font-semibold text-indigo-700 mb-1">VerifyFlow</h1>
        <p className="text-slate-500 mb-6 text-sm">Sign in to continue</p>
        <form onSubmit={submit} className="space-y-4">
          <div><Label>Email</Label><Input type="email" value={email} onChange={e => setEmail(e.target.value)} required /></div>
          <div><Label>Password</Label><Input type="password" value={password} onChange={e => setPassword(e.target.value)} required /></div>
          {error && <div className="text-sm text-rose-600">{error}</div>}
          <Button disabled={busy} className="w-full">{busy ? 'Signing in…' : 'Sign in'}</Button>
        </form>
        <div className="text-sm text-slate-500 mt-6 text-center">
          No account? <Link to="/register" className="text-indigo-600">Register</Link>
        </div>
      </Card>
    </div>
  )
}
