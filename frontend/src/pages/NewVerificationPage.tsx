import { FormEvent, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { Button, Card, Input, Label } from '../components/ui'

export default function NewVerificationPage() {
  const [flows, setFlows] = useState<any[]>([])
  const [flowId, setFlowId] = useState('')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [ref, setRef] = useState('')
  const [reason, setReason] = useState('')
  const [send, setSend] = useState(false)
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<any>(null)
  const [error, setError] = useState<string | null>(null)
  const nav = useNavigate()
  useEffect(() => { api('/api/verification-flows').then((f: any) => { setFlows(f); if (f[0]) setFlowId(f[0].id) }) }, [])
  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError(null)
    try {
      const r = await api('/api/verifications', {
        method: 'POST',
        body: JSON.stringify({
          flow_id: flowId, end_user_name: name || undefined,
          end_user_email: email || undefined, end_user_phone: phone || undefined,
          external_reference: ref || undefined, reason: reason || undefined,
          send_email: send,
        }),
      })
      setResult(r)
    } catch (err: any) { setError(err.message) }
    finally { setBusy(false) }
  }
  if (result) {
    return (
      <Card className="p-6 max-w-2xl">
        <h2 className="text-xl font-semibold mb-2">Verification created</h2>
        <p className="text-sm text-slate-600 mb-4">Share this secure link with the end user:</p>
        <div className="bg-slate-50 border rounded-lg p-3 text-sm break-all">{result.verification_url}</div>
        <div className="flex gap-3 mt-4">
          <Button onClick={() => navigator.clipboard.writeText(result.verification_url)}>Copy link</Button>
          <Button variant="secondary" onClick={() => nav(`/verifications/${result.id}`)}>Open verification</Button>
          <Button variant="ghost" onClick={() => { setResult(null); setName(''); setEmail(''); setRef('') }}>+ New</Button>
        </div>
      </Card>
    )
  }
  return (
    <Card className="p-6 max-w-2xl">
      <h1 className="text-2xl font-semibold mb-6">New verification</h1>
      <form onSubmit={submit} className="space-y-4">
        <div>
          <Label>Flow</Label>
          <select value={flowId} onChange={e => setFlowId(e.target.value)} className="w-full px-3 py-2 border rounded-lg">
            {flows.map(f => <option key={f.id} value={f.id}>{f.name}</option>)}
          </select>
        </div>
        <div><Label>End user name (optional)</Label><Input value={name} onChange={e => setName(e.target.value)} /></div>
        <div><Label>End user email (optional)</Label><Input type="email" value={email} onChange={e => setEmail(e.target.value)} /></div>
        <div><Label>End user phone (optional)</Label><Input value={phone} onChange={e => setPhone(e.target.value)} /></div>
        <div><Label>External reference (e.g. order id)</Label><Input value={ref} onChange={e => setRef(e.target.value)} /></div>
        <div><Label>Reason</Label><Input value={reason} onChange={e => setReason(e.target.value)} placeholder="e.g. Account verification" /></div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={send} onChange={e => setSend(e.target.checked)} />
          Send link by email to end user
        </label>
        {error && <div className="text-sm text-rose-600">{error}</div>}
        <Button disabled={busy}>{busy ? 'Creating…' : 'Create verification'}</Button>
      </form>
    </Card>
  )
}
