import { useEffect, useState } from 'react'
import { api } from '../api/client'
import { Button, Card, Input } from '../components/ui'

export default function ApiKeysPage() {
  const [keys, setKeys] = useState<any[]>([])
  const [name, setName] = useState('')
  const [created, setCreated] = useState<any>(null)
  async function load() { setKeys(await api('/api/api-keys')) }
  useEffect(() => { load() }, [])
  async function create() {
    const r = await api('/api/api-keys', { method: 'POST', body: JSON.stringify({ name }) })
    setCreated(r); setName(''); await load()
  }
  async function revoke(id: string) {
    if (!confirm('Revoke this key?')) return
    await api(`/api/api-keys/${id}`, { method: 'DELETE' })
    await load()
  }
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">API keys</h1>
      <Card className="p-5">
        <div className="flex gap-3">
          <Input placeholder="Key name" value={name} onChange={e => setName(e.target.value)} />
          <Button disabled={!name} onClick={create}>Create key</Button>
        </div>
      </Card>
      {created && (
        <Card className="p-5 border-l-4 border-l-emerald-500">
          <div className="font-medium">Key created — copy now, you won't see it again</div>
          <div className="bg-slate-50 p-3 rounded mt-2 text-sm break-all">{created.api_key}</div>
          <Button className="mt-3" onClick={() => { navigator.clipboard.writeText(created.api_key); setCreated(null) }}>Copy & dismiss</Button>
        </Card>
      )}
      <Card>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600">
            <tr><th className="text-left p-3">Name</th><th className="text-left p-3">Prefix</th><th className="text-left p-3">Created</th><th className="text-left p-3">Status</th><th></th></tr>
          </thead>
          <tbody>
            {keys.length === 0 && <tr><td colSpan={5} className="p-6 text-center text-slate-500">No API keys.</td></tr>}
            {keys.map(k => (
              <tr key={k.id} className="border-t">
                <td className="p-3 font-medium">{k.name}</td>
                <td className="p-3 font-mono text-xs">{k.prefix}…</td>
                <td className="p-3 text-xs text-slate-500">{new Date(k.created_at).toLocaleString()}</td>
                <td className="p-3">{k.revoked_at ? <span className="text-rose-600 text-xs">revoked</span> : <span className="text-emerald-600 text-xs">active</span>}</td>
                <td className="p-3 text-right">{!k.revoked_at && <Button variant="danger" onClick={() => revoke(k.id)}>Revoke</Button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  )
}
