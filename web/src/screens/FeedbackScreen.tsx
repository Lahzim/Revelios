import { useState } from 'react'
import CoachCard from '../components/feedback/CoachCard'
import { CoveredCard, MissedCard } from '../components/feedback/EvidenceCards'
import { DiagnosisForm, ReflectionForm } from '../components/feedback/FinishForms'
import { DEMO_SESSION_ID, getReport } from '../components/feedback/getReport'
import ProgressCard from '../components/feedback/ProgressCard'
import TutorChat from '../components/feedback/TutorChat'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import Waveform from '../components/ui/Waveform'
import { KLAUS } from '../mock/patient'

const STEPS = [
  ['conclusion', '1 Conclusion'],
  ['reflection', '2 Reflection'],
  ['feedback', '3 Feedback & progress'],
] as const
type Phase = (typeof STEPS)[number][0]

const FORM = 'max-w-[720px] [--glass-alpha:.78]'

// D-Feedback: step tabs, then report, evidence, coach, tutor and progress. Every part is clickable.
export default function FeedbackScreen() {
  const [phase, setPhase] = useState<Phase>('feedback')
  const [listen, setListen] = useState(false)
  const report = getReport(DEMO_SESSION_ID)
  const patient = KLAUS.name

  return (
    <div className="relative min-h-screen overflow-hidden">
      <MeshBackground {...MESH.feedback} />
      <header className="relative mx-auto box-border flex max-w-[1200px] flex-wrap items-center justify-between gap-4 px-6 py-[18px]">
        <span className="text-xl font-medium tracking-[-0.4px]">Revelios</span>
        <nav aria-label="Finish steps" className="glass flex gap-1 rounded-full p-1 [--glass-alpha:.78]">
          {STEPS.map(([id, label]) => {
            const cur = phase === id
            return (
              <button
                key={id}
                type="button"
                aria-current={cur ? 'step' : undefined}
                onClick={() => setPhase(id)}
                className={`min-h-10 cursor-pointer rounded-full border-0 px-4 text-sm font-normal transition-colors duration-200 ${
                  cur ? 'bg-primary text-white' : 'bg-transparent text-ink-secondary'
                }`}
              >
                {label}
              </button>
            )
          })}
        </nav>
        <span className="text-sm text-ink-secondary">Klaus, 58 · session 1</span>
      </header>

      <main className="relative mx-auto box-border flex max-w-[1200px] flex-col gap-6 px-6 pt-8 pb-16">
        {phase === 'conclusion' && <DiagnosisForm className={FORM} onNext={() => setPhase('reflection')} />}
        {phase === 'reflection' && <ReflectionForm className={FORM} onNext={() => setPhase('feedback')} />}
        {phase === 'feedback' && (
          <>
            <section className="flex animate-rise flex-wrap items-end justify-between gap-5">
              <div className="flex max-w-[760px] flex-col gap-2.5">
                <span className="self-start rounded-full bg-white/70 px-2.5 py-1 text-[13px] font-normal text-primary-deep">{report.chip}</span>
                <h1 className="m-0 text-5xl leading-[1.1] font-light tracking-[-0.96px]">{report.headline}</h1>
              </div>
              <button
                type="button"
                aria-pressed={listen}
                onClick={() => setListen(!listen)}
                className="glass flex min-h-[52px] cursor-pointer items-center gap-3 rounded-full px-[22px] text-[15px] font-normal text-ink [--glass-alpha:.78]"
              >
                {listen && <Waveform bars={[16, 10, 18, 8]} gap={3} height={18} />}
                {listen ? 'Pause feedback' : 'Listen to feedback'}
              </button>
            </section>

            <section className="flex flex-wrap gap-5">
              <CoveredCard report={report} patient={patient} />
              <MissedCard report={report} />
            </section>

            <section className="flex flex-wrap gap-5">
              <CoachCard report={report} />
              <TutorChat report={report} />
            </section>

            <ProgressCard report={report} patient={patient} />
          </>
        )}
      </main>
    </div>
  )
}
