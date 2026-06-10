import { useEffect, useState } from 'react'
import { api } from '../api/client'
import { Button, Card, Input } from '../components/ui'

const EVENTS = [
  'verification.created', 'verification.opened', 'verification.submitted',
  'verification.approved', 'verification.rejected', 'verification.manual_review',
  'verification.expired',
]

export default function WebhooksPage() {
  const [hooks, setHooks] = useState<any[]>([])
  const [url, setUrl] = useState('')
  const [events, setEvents] = useState<string[]>([])
  const [created, setCreated] = useState<any>(null)
  async function load() { setHooks(await api('/api/webhooks')) }
  useEffect(() => { load() }, [])
  function toggle(ev: string) { setEvents(e => e.includes(ev) ? e.filter(x => x !== ev) : [...e, ev]) }
  async function create() {
    const r = await api('/api/webhooks', { method: 'POST', body: JSON.stringify({ url, events }) })
    setCreated(r); setUrl(''); setEvents([]); await load()
  }
  async function del(id: string) {
    if (!confirm('Delete webhook?')) return
    await api(`/api/webhooks/${id}`, { method: 'DELETE' }); await load()
  }
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Webhooks</h1>
      <Card className="p-5 space-y-3">
        <Input placeholder="https://example.com/hook" value={url} onChange={e => setUrl(e.target.value)} />
        <div className="flex flex-wrap gap-2">
          {EVENTS.map(ev => (
            <label key={ev} className="flex items-center gap-1 text-xs bg-slate-100 px-2 py-1 rounded">
              <input type="checkbox" checked={events.includes(ev)} onChange={() => toggle(ev)} />{ev}
            </label>
          ))}
        </div>
        <Button disabled={!url} onClick={create}>Create webhook</Button>
      </Card>
      {created && (
        <Card className="p-5 border-l-4 border-l-emerald-500">
          <div className="font-medium">Webhook created — copy secret now</div>
          <div className="bg-slate-50 p-3 rounded mt-2 text-sm break-all">{created.secret}</div>
          <Button className="mt-3" onClick={() => { navigator.clipboard.writeText(created.secret); setCreated(null) }}>Copy & dismiss</Button>
        </Card>
      )}
      <Card>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600"><tr><th className="text-left p-3">URL</th><th className="text-left p-3">Events</th><th></th></tr></thead>
          <tbody>
            {hooks.length === 0 && <tr><td colSpan={3} className="p-6 text-center text-slate-500">No webhooks.</td></tr>}
            {hooks.map(h => (
              <tr key={h.id} className="border-t">
                <td className="p-3 break-all">{h.url}</td>
                <td className="p-3 text-xs text-slate-600">{(h.events || []).join(', ') || 'all'}</td>
                <td className="p-3 text-right"><Button variant="danger" onClick={() => del(h.id)}>Delete</Button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  )
}
