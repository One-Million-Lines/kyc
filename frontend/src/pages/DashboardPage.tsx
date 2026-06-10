import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { Card, StatusBadge } from '../components/ui'

export default function DashboardPage() {
  const [data, setData] = useState<any>(null)
  useEffect(() => { api('/api/dashboard').then(setData).catch(() => setData(null)) }, [])
  if (!data) return <div className="text-slate-500">Loading…</div>
  const c = data.counts
  const cards = [
    { label: 'Total', value: c.total, color: 'text-slate-700' },
    { label: 'Approved', value: c.approved, color: 'text-emerald-600' },
    { label: 'Rejected', value: c.rejected, color: 'text-rose-600' },
    { label: 'Manual review', value: c.manual_review, color: 'text-purple-600' },
    { label: 'In progress', value: c.created + c.opened + c.in_progress + c.submitted + c.processing, color: 'text-amber-600' },
  ]
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Dashboard</h1>
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        {cards.map(card => (
          <Card key={card.label} className="p-4">
            <div className="text-xs uppercase text-slate-500">{card.label}</div>
            <div className={`text-3xl font-semibold ${card.color}`}>{card.value}</div>
          </Card>
        ))}
      </div>
      <div className="grid md:grid-cols-3 gap-6">
        <Card className="p-5 md:col-span-2">
          <div className="font-medium mb-3">Recent verifications</div>
          <div className="divide-y">
            {data.recent.length === 0 && <div className="text-sm text-slate-500">No verifications yet.</div>}
            {data.recent.map((r: any) => (
              <Link key={r.id} to={`/verifications/${r.id}`} className="py-3 flex items-center justify-between hover:bg-slate-50 px-2 rounded">
                <div>
                  <div className="text-sm font-medium">{r.end_user_name || r.end_user_email || r.id.slice(0, 8)}</div>
                  <div className="text-xs text-slate-500">{r.external_reference || ''}</div>
                </div>
                <StatusBadge status={r.status} />
              </Link>
            ))}
          </div>
        </Card>
        <Card className="p-5">
          <div className="font-medium mb-3">Risk distribution</div>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between"><span>Low</span><span className="font-medium text-emerald-600">{data.risk_distribution.low}</span></div>
            <div className="flex justify-between"><span>Medium</span><span className="font-medium text-amber-600">{data.risk_distribution.medium}</span></div>
            <div className="flex justify-between"><span>High</span><span className="font-medium text-rose-600">{data.risk_distribution.high}</span></div>
          </div>
        </Card>
      </div>
    </div>
  )
}
