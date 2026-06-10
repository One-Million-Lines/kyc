import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../api/client'
import { Button, Card, RiskBadge, StatusBadge, Textarea } from '../components/ui'

function JSONBlock({ data }: { data: any }) {
  if (!data) return <span className="text-slate-400 text-sm">–</span>
  return <pre className="text-xs bg-slate-50 p-3 rounded border overflow-auto max-h-80">{JSON.stringify(data, null, 2)}</pre>
}

export default function VerificationDetailPage() {
  const { id } = useParams()
  const [data, setData] = useState<any>(null)
  const [notes, setNotes] = useState('')
  const [busy, setBusy] = useState(false)

  async function load() { setData(await api(`/api/verifications/${id}`)) }
  useEffect(() => { load() }, [id])
  // poll while processing/submitted
  useEffect(() => {
    if (!data) return
    if (['submitted', 'processing'].includes(data.status)) {
      const t = setTimeout(load, 1500)
      return () => clearTimeout(t)
    }
  }, [data])

  async function decide(action: 'approve' | 'reject') {
    setBusy(true)
    try { await api(`/api/verifications/${id}/${action}`, { method: 'POST', body: JSON.stringify({ notes }) }); setNotes(''); await load() }
    finally { setBusy(false) }
  }

  if (!data) return <div className="text-slate-500">Loading…</div>
  const r = data.result
  return (
    <div className="space-y-6">
      <div className="flex justify-between items-start">
        <div>
          <h1 className="text-2xl font-semibold">{data.end_user_name || data.end_user_email || 'Verification'}</h1>
          <div className="text-sm text-slate-500">{data.external_reference || data.id}</div>
        </div>
        <div className="flex items-center gap-3">
          <StatusBadge status={data.status} />
          {r && <RiskBadge level={r.risk_level} />}
          {r && <span className="text-sm text-slate-500">Risk: {r.risk_score}</span>}
        </div>
      </div>

      {r?.ai_summary && (
        <Card className="p-5 border-l-4 border-l-indigo-500">
          <div className="text-xs uppercase text-slate-500 mb-1">AI summary</div>
          <div className="text-sm leading-relaxed">{r.ai_summary.summary}</div>
          {r.ai_summary.reasons && (
            <ul className="mt-3 text-xs text-slate-600 list-disc pl-5 space-y-1">
              {r.ai_summary.reasons.map((x: string, i: number) => <li key={i}>{x}</li>)}
            </ul>
          )}
        </Card>
      )}

      <div className="grid md:grid-cols-2 gap-6">
        <Card className="p-5">
          <div className="font-medium mb-3">Document</div>
          <div className="grid grid-cols-2 gap-3">
            {data.documents.map((d: any) => (
              <div key={d.id}>
                <div className="text-xs text-slate-500 mb-1">{d.side}</div>
                <img src={d.url} alt={d.side} className="w-full rounded border bg-slate-100" />
              </div>
            ))}
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3 text-xs">
            <div>
              <div className="font-medium text-slate-700 mb-1">OCR</div>
              <JSONBlock data={data.documents.find((d: any) => d.side === 'front')?.ocr_result} />
            </div>
            <div>
              <div className="font-medium text-slate-700 mb-1">Validation</div>
              <JSONBlock data={data.documents.find((d: any) => d.side === 'front')?.document_validation_result} />
            </div>
          </div>
        </Card>
        <Card className="p-5">
          <div className="font-medium mb-3">Selfie</div>
          {data.selfies[0] ? (
            <img src={data.selfies[0].url} alt="selfie" className="w-48 rounded border bg-slate-100" />
          ) : <div className="text-sm text-slate-500">No selfie yet</div>}
          <div className="mt-4">
            <div className="text-xs font-medium text-slate-700 mb-1">Face match</div>
            <JSONBlock data={data.face_match} />
          </div>
          <div className="mt-4">
            <div className="text-xs font-medium text-slate-700 mb-1">Liveness</div>
            <JSONBlock data={data.liveness[0]} />
          </div>
        </Card>
      </div>

      {data.status === 'manual_review' && (
        <Card className="p-5">
          <div className="font-medium mb-3">Manual decision</div>
          <Textarea rows={3} placeholder="Reviewer notes (optional)" value={notes} onChange={e => setNotes(e.target.value)} />
          <div className="flex gap-3 mt-3">
            <Button disabled={busy} onClick={() => decide('approve')}>Approve</Button>
            <Button variant="danger" disabled={busy} onClick={() => decide('reject')}>Reject</Button>
          </div>
        </Card>
      )}

      <Card className="p-5">
        <div className="font-medium mb-3">Audit log</div>
        <div className="space-y-1 text-xs">
          {data.audit_events.map((a: any, i: number) => (
            <div key={i} className="flex justify-between border-b py-1">
              <span className="font-medium text-slate-700">{a.action}</span>
              <span className="text-slate-500">{new Date(a.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </Card>

      {r && (
        <Card className="p-5">
          <div className="font-medium mb-3">All checks (raw)</div>
          <JSONBlock data={r.raw_checks} />
        </Card>
      )}
    </div>
  )
}
