import { useEffect, useState } from 'react'
import { api } from '../api/client'
import { Button, Card, Input, Label } from '../components/ui'

export default function FlowsPage() {
  const [flows, setFlows] = useState<any[]>([])
  const [editing, setEditing] = useState<any | null>(null)
  async function load() { setFlows(await api('/api/verification-flows')) }
  useEffect(() => { load() }, [])
  async function save() {
    if (!editing) return
    const payload = { ...editing }
    delete payload.id; delete payload.organization_id; delete payload.created_at
    if (editing.id) await api(`/api/verification-flows/${editing.id}`, { method: 'PATCH', body: JSON.stringify(payload) })
    else await api('/api/verification-flows', { method: 'POST', body: JSON.stringify(payload) })
    setEditing(null); await load()
  }
  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-semibold">Verification flows</h1>
        <Button onClick={() => setEditing({
          name: 'New flow', description: '',
          required_document_types: ['passport', 'id_card', 'driver_license'],
          require_back_side: true, require_liveness: true, auto_approve_enabled: true,
          face_match_threshold: 0.75, liveness_threshold: 0.75,
          ocr_confidence_threshold: 0.8, manual_review_threshold: 0.5, link_expiry_hours: 72,
        })}>+ New flow</Button>
      </div>
      <div className="grid md:grid-cols-2 gap-4">
        {flows.map(f => (
          <Card key={f.id} className="p-4">
            <div className="flex justify-between items-start">
              <div>
                <div className="font-medium">{f.name}</div>
                <div className="text-sm text-slate-500">{f.description}</div>
              </div>
              <Button variant="secondary" onClick={() => setEditing({ ...f })}>Edit</Button>
            </div>
            <div className="mt-3 text-xs text-slate-500 space-y-0.5">
              <div>Face match threshold: {f.face_match_threshold}</div>
              <div>Liveness threshold: {f.liveness_threshold}</div>
              <div>OCR threshold: {f.ocr_confidence_threshold}</div>
              <div>Auto-approve: {f.auto_approve_enabled ? 'on' : 'off'}</div>
              <div>Link expiry: {f.link_expiry_hours}h</div>
            </div>
          </Card>
        ))}
      </div>
      {editing && (
        <div className="fixed inset-0 bg-black/30 flex items-center justify-center p-4 z-10">
          <Card className="p-6 max-w-xl w-full max-h-[90vh] overflow-auto">
            <h2 className="text-xl font-semibold mb-4">{editing.id ? 'Edit flow' : 'New flow'}</h2>
            <div className="space-y-3">
              <div><Label>Name</Label><Input value={editing.name} onChange={e => setEditing({ ...editing, name: e.target.value })} /></div>
              <div><Label>Description</Label><Input value={editing.description || ''} onChange={e => setEditing({ ...editing, description: e.target.value })} /></div>
              <div className="grid grid-cols-2 gap-3">
                <div><Label>Face match threshold</Label><Input type="number" step="0.01" value={editing.face_match_threshold} onChange={e => setEditing({ ...editing, face_match_threshold: parseFloat(e.target.value) })} /></div>
                <div><Label>Liveness threshold</Label><Input type="number" step="0.01" value={editing.liveness_threshold} onChange={e => setEditing({ ...editing, liveness_threshold: parseFloat(e.target.value) })} /></div>
                <div><Label>OCR confidence</Label><Input type="number" step="0.01" value={editing.ocr_confidence_threshold} onChange={e => setEditing({ ...editing, ocr_confidence_threshold: parseFloat(e.target.value) })} /></div>
                <div><Label>Link expiry (hours)</Label><Input type="number" value={editing.link_expiry_hours} onChange={e => setEditing({ ...editing, link_expiry_hours: parseInt(e.target.value) })} /></div>
              </div>
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={editing.require_back_side} onChange={e => setEditing({ ...editing, require_back_side: e.target.checked })} /> Require back side of document</label>
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={editing.require_liveness} onChange={e => setEditing({ ...editing, require_liveness: e.target.checked })} /> Require liveness</label>
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={editing.auto_approve_enabled} onChange={e => setEditing({ ...editing, auto_approve_enabled: e.target.checked })} /> Auto-approve enabled</label>
            </div>
            <div className="flex gap-3 mt-5">
              <Button onClick={save}>Save</Button>
              <Button variant="ghost" onClick={() => setEditing(null)}>Cancel</Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
