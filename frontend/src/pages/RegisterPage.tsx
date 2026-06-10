import { FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { register } from '../api/auth'
import { Button, Card, Input, Label } from '../components/ui'
import { useAuth } from '../hooks/useAuth'

export default function RegisterPage() {
  const [org, setOrg] = useState('')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const nav = useNavigate()
  const { refresh } = useAuth()
  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError(null)
    try { await register(org, name, email, password); await refresh(); nav('/') }
    catch (err: any) { setError(err.message) }
    finally { setBusy(false) }
  }
  return (
    <div className="min-h-screen flex items-center justify-center px-4">
      <Card className="w-full max-w-md p-8">
        <h1 className="text-2xl font-semibold text-indigo-700 mb-1">Create account</h1>
        <p className="text-slate-500 mb-6 text-sm">Start verifying identities</p>
        <form onSubmit={submit} className="space-y-4">
          <div><Label>Company name</Label><Input value={org} onChange={e => setOrg(e.target.value)} required /></div>
          <div><Label>Your name</Label><Input value={name} onChange={e => setName(e.target.value)} required /></div>
          <div><Label>Email</Label><Input type="email" value={email} onChange={e => setEmail(e.target.value)} required /></div>
          <div><Label>Password (min 8 chars)</Label><Input type="password" value={password} onChange={e => setPassword(e.target.value)} minLength={8} required /></div>
          {error && <div className="text-sm text-rose-600">{error}</div>}
          <Button disabled={busy} className="w-full">{busy ? 'Creating…' : 'Create account'}</Button>
        </form>
        <div className="text-sm text-slate-500 mt-6 text-center">
          Have an account? <Link to="/login" className="text-indigo-600">Sign in</Link>
        </div>
      </Card>
    </div>
  )
}
