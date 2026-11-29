import { useEffect, useState } from 'react'
import { changeClass, getClass, type Classroom } from '../../api/classroom'
import Modal from '../ui/Modal'
import Button from '../ui/Button'

export default function ClassAccess({ open, onClose, onLoad }: {
  open: boolean; onClose: () => void; onLoad: (value: Classroom) => void
}) {
  const [data, setData] = useState<Classroom | null>(null)
  const [code, setCode] = useState('')
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    getClass().then((value) => {
      if (active) { setData(value); onLoad(value); setError('') }
    }).catch((e: Error) => { if (active) setError(e.message) })
    return () => { active = false }
  }, [onLoad])

  async function update() {
    setBusy(true)
    setError('')
    try {
      if (data?.enrollment) await changeClass('DELETE')
      else await changeClass('PUT', { display_name: name.trim(), class_code: code.trim() })
      const next = await getClass()
      setData(next)
      onLoad(next)
      setCode('')
      onClose()
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not update class membership.') }
    finally { setBusy(false) }
  }
  const field = 'min-h-11 rounded-input border border-hairline-input bg-white px-3'
  return <Modal open={open} onClose={onClose} labelledBy="class-title" className="max-w-[460px]">
    <form className="flex flex-col gap-4 p-6 sm:p-8" onSubmit={(event) => { event.preventDefault(); void update() }}>
      <h2 id="class-title" className="m-0 text-3xl font-light">My class</h2>
      {data?.enrollment ? <p>Enrolled with {data.enrollment.teacher} as {data.enrollment.display_name}.</p> : <>
        <label className="flex flex-col gap-1">Name on the roster<input className={field} maxLength={100} required value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label className="flex flex-col gap-1">Class code<input className={field} maxLength={32} required value={code} onChange={(e) => setCode(e.target.value)} /></label>
        <p className="m-0 text-sm text-ink-secondary">Your teacher can see your practice activity and assessments from the day you join.</p>
      </>}
      {error && <p role="alert">{error}</p>}
      <Button type="submit" disabled={busy || (!data?.enrollment && (!code.trim() || !name.trim()))}>{data?.enrollment ? 'Leave class' : 'Join class'}</Button>
    </form>
  </Modal>
}
