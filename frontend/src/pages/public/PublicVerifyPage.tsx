import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../../api/client'

type Step = 'welcome' | 'consent' | 'document_front' | 'document_back' | 'selfie' | 'liveness' | 'review' | 'submitted' | 'expired' | 'completed'

export default function PublicVerifyPage() {
  const { token } = useParams()
  const [data, setData] = useState<any>(null)
  const [step, setStep] = useState<Step>('welcome')
  const [error, setError] = useState<string | null>(null)
  const [previews, setPreviews] = useState<{ [k: string]: string }>({})
  const [busy, setBusy] = useState(false)
  const [finalResult, setFinalResult] = useState<any>(null)

  useEffect(() => {
    api(`/api/public/verify/${token}`, {}, false)
      .then(setData)
      .catch((e) => { setError(e.message); setStep('expired') })
  }, [token])

  if (error && step === 'expired') {
    return <Centered><h2 className="text-xl font-semibold mb-2">Link unavailable</h2><p className="text-slate-600">{error}</p></Centered>
  }
  if (!data) return <Centered><div className="text-slate-500">Loading…</div></Centered>
  if (['approved', 'rejected'].includes(data.status) && step !== 'completed') {
    return <Centered><h2 className="text-xl font-semibold mb-2">Verification {data.status.replace('_', ' ')}</h2><p className="text-slate-600">Thank you, this link has already been used.</p></Centered>
  }

  const setPreview = (k: string, b: Blob) => {
    const u = URL.createObjectURL(b)
    setPreviews(p => ({ ...p, [k]: u }))
  }

  async function upload(path: string, formField: string, file: Blob, key: string) {
    const fd = new FormData()
    fd.append(formField, file, `${formField}.jpg`)
    setBusy(true); setError(null)
    try {
      await api(`/api/public/verify/${token}/${path}`, { method: 'POST', body: fd }, false)
      setPreview(key, file)
    } catch (e: any) { setError(e.message) }
    finally { setBusy(false) }
  }

  async function consent() {
    setBusy(true)
    try { await api(`/api/public/verify/${token}/consent`, { method: 'POST' }, false); setStep('document_front') }
    catch (e: any) { setError(e.message) }
    finally { setBusy(false) }
  }

  async function submit() {
    setBusy(true)
    try {
      const r = await api(`/api/public/verify/${token}/submit`, { method: 'POST' }, false)
      setStep('submitted')
      // poll for completion
      const poll = async () => {
        try {
          const d = await api(`/api/public/verify/${token}`, {}, false) as any
          if (['approved', 'rejected', 'manual_review'].includes(d.status)) {
            setFinalResult(d); setStep('completed'); return
          }
        } catch {}
        setTimeout(poll, 2000)
      }
      poll()
    } catch (e: any) { setError(e.message) }
    finally { setBusy(false) }
  }

  function next() {
    if (step === 'document_front') setStep(data.require_back_side ? 'document_back' : 'selfie')
    else if (step === 'document_back') setStep('selfie')
    else if (step === 'selfie') setStep(data.require_liveness ? 'liveness' : 'review')
    else if (step === 'liveness') setStep('review')
  }

  const steps: Step[] = ['welcome', 'consent', 'document_front']
  if (data.require_back_side) steps.push('document_back')
  steps.push('selfie')
  if (data.require_liveness) steps.push('liveness')
  steps.push('review')
  const idx = steps.indexOf(step)

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-6 max-w-md mx-auto flex flex-col">
      <div className="mb-4">
        <div className="text-xs text-slate-500">{data.business_name}</div>
        <div className="mt-2 h-1 bg-slate-200 rounded overflow-hidden">
          <div className="h-1 bg-indigo-600 transition-all" style={{ width: `${((Math.max(0, idx) + 1) / steps.length) * 100}%` }} />
        </div>
      </div>

      {error && <div className="bg-rose-50 border border-rose-200 text-rose-700 text-sm p-3 rounded mb-3">{error}</div>}

      {step === 'welcome' && (
        <Box title="Verify your identity">
          <p className="text-slate-600 text-sm">{data.business_name} needs to verify your identity.</p>
          {data.reason && <p className="text-sm bg-slate-100 p-3 rounded">Reason: {data.reason}</p>}
          <ul className="text-sm text-slate-600 list-disc pl-5 space-y-1">
            <li>You will take photos of your ID document.</li>
            <li>You will take a selfie.</li>
            {data.require_liveness && <li>You will be asked to perform a short liveness check.</li>}
          </ul>
          <Big onClick={() => setStep('consent')}>Start</Big>
        </Box>
      )}

      {step === 'consent' && (
        <Box title="Privacy & consent">
          <p className="text-sm text-slate-600">
            Your images and details will be used by {data.business_name} solely to verify your identity.
            Files are stored securely. You can request deletion at any time.
          </p>
          <Big onClick={consent} disabled={busy}>{busy ? 'Saving…' : 'I agree, continue'}</Big>
        </Box>
      )}

      {(step === 'document_front' || step === 'document_back') && (
        <CaptureStep
          title={step === 'document_front' ? 'Document front' : 'Document back'}
          hint="Place the document on a flat, dark surface. Make sure all corners are visible."
          previewKey={step}
          previewUrl={previews[step]}
          busy={busy}
          onCapture={async (blob: Blob) => {
            const path = step === 'document_front' ? 'document-front' : 'document-back'
            await upload(path, 'file', blob, step)
          }}
          onNext={next}
        />
      )}

      {step === 'selfie' && (
        <CaptureStep
          title="Selfie"
          hint="Make sure your face is well lit and centered."
          previewKey="selfie"
          previewUrl={previews.selfie}
          busy={busy}
          facingMode="user"
          onCapture={async (blob: Blob) => { await upload('selfie', 'file', blob, 'selfie') }}
          onNext={next}
        />
      )}

      {step === 'liveness' && (
        <LivenessStep token={token!} onDone={() => setStep('review')} setError={setError} />
      )}

      {step === 'review' && (
        <Box title="Review and submit">
          <p className="text-sm text-slate-600">Please confirm the images below are clear and submit.</p>
          <div className="grid grid-cols-2 gap-2">
            {(['document_front', 'document_back', 'selfie'] as const).map(k => (
              previews[k] && <img key={k} src={previews[k]} className="w-full rounded border bg-slate-100" />
            ))}
          </div>
          <Big onClick={submit} disabled={busy}>{busy ? 'Submitting…' : 'Submit verification'}</Big>
        </Box>
      )}

      {step === 'submitted' && (
        <Box title="We're reviewing your documents">
          <Spinner />
          <p className="text-sm text-slate-600">This usually takes only a few seconds.</p>
        </Box>
      )}

      {step === 'completed' && finalResult && (
        <Box title={
          finalResult.status === 'approved' ? '✅ Verification completed' :
          finalResult.status === 'manual_review' ? 'Verification submitted' :
          'Verification not approved'
        }>
          {finalResult.status === 'approved' && <p className="text-sm text-slate-600">Thank you, your identity has been verified.</p>}
          {finalResult.status === 'manual_review' && <p className="text-sm text-slate-600">We could not verify automatically. The business will review it.</p>}
          {finalResult.status === 'rejected' && <p className="text-sm text-slate-600">We could not verify your identity. Please contact the business.</p>}
        </Box>
      )}
    </div>
  )
}

function Centered({ children }: { children: any }) {
  return <div className="min-h-screen flex items-center justify-center p-6"><div className="text-center">{children}</div></div>
}
function Box({ title, children }: { title: string; children: any }) {
  return <div className="bg-white rounded-xl p-5 shadow-sm border space-y-4 flex-1"><h1 className="text-xl font-semibold">{title}</h1>{children}</div>
}
function Big({ children, ...p }: any) {
  return <button {...p} className="w-full bg-indigo-600 text-white py-4 rounded-xl font-semibold text-base disabled:bg-indigo-300">{children}</button>
}
function Spinner() {
  return <div className="flex justify-center py-4"><div className="w-10 h-10 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin" /></div>
}

function CaptureStep({ title, hint, previewKey, previewUrl, busy, onCapture, onNext, facingMode = 'environment' }: any) {
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const fileRef = useRef<HTMLInputElement | null>(null)
  const [streamOk, setStreamOk] = useState(false)
  const [stream, setStream] = useState<MediaStream | null>(null)

  async function startCam() {
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode }, audio: false })
      setStream(s); setStreamOk(true)
      if (videoRef.current) { videoRef.current.srcObject = s; videoRef.current.play() }
    } catch { setStreamOk(false) }
  }
  useEffect(() => { startCam(); return () => { stream?.getTracks().forEach(t => t.stop()) } /* eslint-disable-line */ }, [])

  async function snap() {
    if (!videoRef.current) return
    const v = videoRef.current
    const c = document.createElement('canvas')
    c.width = v.videoWidth; c.height = v.videoHeight
    c.getContext('2d')!.drawImage(v, 0, 0)
    const blob: Blob = await new Promise(res => c.toBlob(b => res(b!), 'image/jpeg', 0.85)!)
    await onCapture(blob)
  }

  async function onFile(e: any) {
    const f = e.target.files?.[0]
    if (f) await onCapture(f)
  }

  return (
    <Box title={title}>
      <p className="text-sm text-slate-600">{hint}</p>
      {previewUrl ? (
        <img src={previewUrl} className="w-full rounded border bg-slate-100" />
      ) : streamOk ? (
        <video ref={videoRef} playsInline muted className="w-full rounded border bg-black aspect-[4/3] object-cover" />
      ) : (
        <div className="bg-slate-100 border rounded p-6 text-sm text-slate-600 text-center">
          Camera unavailable. Use the upload button below.
        </div>
      )}
      <input ref={fileRef} type="file" accept="image/*" capture={facingMode === 'user' ? 'user' : 'environment'} className="hidden" onChange={onFile} />
      <div className="space-y-2">
        {!previewUrl && streamOk && <Big onClick={snap} disabled={busy}>Take photo</Big>}
        {!previewUrl && <button className="w-full py-3 rounded-xl border text-indigo-700" onClick={() => fileRef.current?.click()}>Upload from device</button>}
        {previewUrl && (
          <>
            <Big onClick={onNext}>Continue</Big>
            <button className="w-full py-3 rounded-xl border text-slate-600" onClick={() => window.location.reload()}>Retake</button>
          </>
        )}
      </div>
    </Box>
  )
}

function LivenessStep({ token, onDone, setError }: { token: string; onDone: () => void; setError: (s: string | null) => void }) {
  const [challenge, setChallenge] = useState<string[] | null>(null)
  const [phase, setPhase] = useState<'idle' | 'recording' | 'uploading' | 'done'>('idle')
  const [countdown, setCountdown] = useState(0)
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const framesRef = useRef<Blob[]>([])

  async function start() {
    try {
      const r = await api<{ challenge: string[] }>(`/api/public/verify/${token}/liveness/start`, { method: 'POST' }, false)
      setChallenge(r.challenge)
      const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' }, audio: false })
      streamRef.current = s
      if (videoRef.current) { videoRef.current.srcObject = s; videoRef.current.play() }
      setPhase('recording')
      // capture 6 frames over ~6 seconds
      framesRef.current = []
      for (let i = 0; i < 6; i++) {
        setCountdown(6 - i)
        await new Promise(res => setTimeout(res, 1000))
        if (!videoRef.current) continue
        const v = videoRef.current
        const c = document.createElement('canvas'); c.width = v.videoWidth; c.height = v.videoHeight
        c.getContext('2d')!.drawImage(v, 0, 0)
        const b: Blob = await new Promise(res => c.toBlob(x => res(x!), 'image/jpeg', 0.8)!)
        framesRef.current.push(b)
      }
      setCountdown(0); setPhase('uploading')
      const fd = new FormData()
      framesRef.current.forEach((b, i) => fd.append('frames', b, `f${i}.jpg`))
      await api(`/api/public/verify/${token}/liveness/submit`, { method: 'POST', body: fd }, false)
      streamRef.current?.getTracks().forEach(t => t.stop())
      setPhase('done')
      onDone()
    } catch (e: any) {
      setError(e.message); setPhase('idle')
    }
  }

  return (
    <Box title="Liveness check">
      {!challenge && (
        <>
          <p className="text-sm text-slate-600">You will perform two short actions. Follow the instructions on screen.</p>
          <Big onClick={start}>Start liveness check</Big>
        </>
      )}
      {challenge && (
        <>
          <p className="text-sm text-slate-700">Please: <span className="font-semibold">{challenge.join(', then ')}</span></p>
          <video ref={videoRef} playsInline muted className="w-full rounded border bg-black aspect-square object-cover" />
          {phase === 'recording' && <p className="text-center text-2xl font-semibold text-indigo-600">{countdown}</p>}
          {phase === 'uploading' && <Spinner />}
        </>
      )}
    </Box>
  )
}
