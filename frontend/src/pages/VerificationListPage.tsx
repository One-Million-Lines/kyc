import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { Button, Card, Input, RiskBadge, StatusBadge } from '../components/ui'

const STATUSES = ['', 'created', 'opened', 'in_progress', 'submitted', 'processing', 'approved', 'rejected', 'manual_review', 'expired']

export default function VerificationListPage() {
  const [items, setItems] = useState<any[]>([])
  const [status, setStatus] = useState('')
  const [search, setSearch] = useState('')
  useEffect(() => { load() }, [status])
  async function load() {
    const params = new URLSearchParams()
    if (status) params.set('status', status)
    if (search) params.set('search', search)
    const r = await api<any>(`/api/verifications?${params}`)
    setItems(r.items)
  }
  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-semibold">Verifications</h1>
        <Link to="/verifications/new"><Button>+ New verification</Button></Link>
      </div>
      <div className="flex gap-3 items-center">
        <select value={status} onChange={e => setStatus(e.target.value)} className="px-3 py-2 border rounded-lg bg-white">
          {STATUSES.map(s => <option key={s} value={s}>{s || 'All statuses'}</option>)}
        </select>
        <Input placeholder="Search name / email / reference" value={search} onChange={e => setSearch(e.target.value)} onKeyDown={e => e.key === 'Enter' && load()} />
        <Button variant="secondary" onClick={load}>Search</Button>
      </div>
      <Card>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th className="text-left p-3">End user</th>
              <th className="text-left p-3">Reference</th>
              <th className="text-left p-3">Status</th>
              <th className="text-left p-3">Risk</th>
              <th className="text-left p-3">Created</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 && (
              <tr><td colSpan={5} className="p-8 text-center text-slate-500">No verifications.</td></tr>
            )}
            {items.map(i => (
              <tr key={i.id} className="border-t hover:bg-slate-50 cursor-pointer" onClick={() => window.location.assign(`/verifications/${i.id}`)}>
                <td className="p-3">
                  <div className="font-medium">{i.end_user_name || '—'}</div>
                  <div className="text-xs text-slate-500">{i.end_user_email || ''}</div>
                </td>
                <td className="p-3 text-slate-600">{i.external_reference || '—'}</td>
                <td className="p-3"><StatusBadge status={i.status} /></td>
                <td className="p-3"><RiskBadge level={i.risk_level} /> {i.risk_score != null && <span className="text-xs text-slate-500 ml-1">{i.risk_score}</span>}</td>
                <td className="p-3 text-slate-500 text-xs">{new Date(i.created_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  )
}
