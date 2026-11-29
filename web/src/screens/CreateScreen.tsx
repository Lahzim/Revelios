import { useState } from 'react'
import { publishPatient } from '../api/classroom'
import { navigate } from '../app/router'
import TactileButton from '../components/ui/TactileButton'
import TeacherHeader from '../components/supervisor/TeacherHeader'
import GlassPanel from '../components/ui/GlassPanel'
import StaticBackground from '../components/ui/StaticBackground'
import PatientFolder from '../components/ui/PatientFolder'

const FIELD = 'min-h-11 rounded-input border border-hairline-input bg-white px-3 py-2 text-[15px] text-ink'
const LABEL = 'flex flex-col gap-2 text-sm font-medium'

export default function CreateScreen() {
  const [name, setName] = useState('')
  const [age, setAge] = useState('')
  const [presentation, setPresentation] = useState<'female' | 'male'>('female')
  const [personality, setPersonality] = useState('reserved')
  const [symptoms, setSymptoms] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [flipped, setFlipped] = useState(false)
  async function publish() {
    setBusy(true)
    setError('')
    try {
      await publishPatient({ name: name.trim(), age: Number(age), presentation, personality, symptoms: symptoms.trim() })
      navigate('teacher-patients')
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not publish the patient.') }
    finally { setBusy(false) }
  }
  return <div className="relative min-h-screen overflow-hidden">
    <StaticBackground />
    <TeacherHeader />
    <main className="relative mx-auto flex max-w-[1200px] flex-wrap items-start gap-8 p-6">
      <form className="flex min-w-0 flex-[2_1_440px] flex-col gap-5" onSubmit={(e) => { e.preventDefault(); void publish() }}>
        <h1 className="m-0 text-5xl font-light tracking-tight">Create a patient</h1>
        <GlassPanel className="flex flex-col gap-4 p-6"><h2 className="m-0 text-xl font-medium">Patient file</h2>
          <div className="grid gap-3 sm:grid-cols-[2fr_1fr]">
            <label className={LABEL}>Name<input className={FIELD} required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} /></label>
            <label className={LABEL}>Age<input className={FIELD} required type="number" min={1} max={120} value={age} onChange={(e) => setAge(e.target.value)} /></label>
          </div>
          <label className={LABEL}>Avatar and voice<select className={FIELD} value={presentation} onChange={(e) => setPresentation(e.target.value === 'male' ? 'male' : 'female')}>
            <option value="female">Female</option><option value="male">Male</option></select></label>
        </GlassPanel>
        <GlassPanel className="flex flex-col gap-4 p-6"><h2 className="m-0 text-xl font-medium">Private case notes</h2>
          <label className={LABEL}>Personality<select className={FIELD} value={personality} onChange={(e) => setPersonality(e.target.value)}>
            <option value="reserved">Reserved and understated</option><option value="anxious">Anxious and talkative</option>
            <option value="friendly">Friendly and sociable</option><option value="skeptical">Skeptical and questioning</option>
          </select></label>
          <label className={LABEL}>Symptoms<textarea className={FIELD} required rows={5} maxLength={3000} value={symptoms} onChange={(e) => setSymptoms(e.target.value)}
            aria-describedby="symptom-hint" /></label>
          <p id="symptom-hint" className="m-0 text-sm text-ink-secondary">Put the main complaint on the first line. Add one detail per line for students to uncover through questions.</p>
        </GlassPanel>
        {error && <p role="alert" className="text-red-700">{error}</p>}
        <TactileButton type="submit" className="self-start" disabled={busy || !name.trim() || !age || !symptoms.trim()}>{busy ? 'Publishing…' : 'Publish to my class'}</TactileButton>
      </form>
      <aside className="flex flex-1 flex-col items-center gap-3 pt-3"><span className="text-sm text-ink-secondary">Student folder preview</span>
        <PatientFolder patient={{ id: 'preview', name: name.trim() || 'Patient name', no: 'Class patient', sub: age ? age + ' years' : '', locked: false,
          fields: [{ k: 'Name', v: name.trim() || 'Patient name' }, { k: 'Age', v: age || 'Age' }] }} open={flipped} onClick={() => setFlipped(!flipped)} />
      </aside>
    </main>
  </div>
}
