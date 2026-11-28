import { useState } from 'react'
import { navigate } from '../app/router'
import { DiagnosisForm, ReflectionForm } from '../components/feedback/FinishForms'
import { DEMO_SESSION_ID, getReport } from '../components/feedback/getReport'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'
import { KLAUS, SYMPTOMS_UNLOCKED } from '../mock/patient'
import { UNLOCKS } from '../mock/session'

// D-Finish: diagnosis first, reflection after Continue, notes folder on the side.
export default function FinishScreen() {
  const [phase, setPhase] = useState<'diagnosis' | 'reflection'>('diagnosis')
  const report = getReport(DEMO_SESSION_ID)
  const idx = phase === 'diagnosis' ? 0 : 1
  const notes = [
    { k: 'Symptoms', v: SYMPTOMS_UNLOCKED },
    { k: 'Smoking', v: UNLOCKS.sm.value },
  ]

  return (
    <div className="relative min-h-screen overflow-hidden">
      <MeshBackground {...MESH.finish} />
      <header className="relative mx-auto box-border flex max-w-[1200px] flex-wrap items-center justify-between gap-4 px-6 py-5">
        <span className="text-xl font-medium tracking-[-0.4px]">Revelios</span>
        <ol aria-label="Finish steps" className="glass m-0 flex list-none items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm">
          {['Diagnosis', 'Reflection', 'Feedback'].map((label, i) => (
            <li
              key={label}
              aria-current={i === idx ? 'step' : undefined}
              className={`flex items-center gap-2 ${i === idx ? 'font-normal text-ink' : 'font-light text-ink-mute'}`}
            >
              <span
                className={`flex size-[22px] items-center justify-center rounded-full text-xs font-normal ${
                  i <= idx ? 'bg-primary text-white' : 'bg-hairline text-ink-mute'
                }`}
              >
                {i < idx ? '✓' : i + 1}
              </span>
              {label}
              {i < 2 && (
                <span aria-hidden="true" className="text-hairline-input">
                  ···
                </span>
              )}
            </li>
          ))}
        </ol>
        <span className="text-sm text-ink-secondary">Klaus, 58</span>
      </header>

      <main className="relative mx-auto box-border flex max-w-[1040px] flex-wrap items-start gap-7 px-6 py-10">
        <div className="flex min-w-0 flex-[999_1_560px] flex-col gap-3.5">
          {phase === 'diagnosis' ? (
            <>
              <DiagnosisForm finish onNext={() => setPhase('reflection')} />
              <div aria-hidden="true" className="rounded-card border border-dashed border-hairline-input px-5 py-3.5 text-sm text-ink-mute">
                Step 2 · Reflection opens after your diagnosis
              </div>
            </>
          ) : (
            <>
              <div className="glass flex animate-rise items-center justify-between gap-3 rounded-card px-5 py-3.5">
                <span className="flex items-center gap-2.5 text-[15px] font-normal">
                  <span aria-hidden="true" className="flex size-[22px] animate-pop items-center justify-center rounded-full bg-primary text-xs text-white">
                    ✓
                  </span>
                  Diagnosis saved
                </span>
                <button
                  type="button"
                  onClick={() => setPhase('diagnosis')}
                  className="min-h-10 cursor-pointer rounded-full border border-hairline bg-white px-3.5 text-sm text-ink"
                >
                  Edit
                </button>
              </div>
              <ReflectionForm finish onNext={() => navigate('feedback')} />
            </>
          )}
        </div>

        <aside aria-label="Your notes" className="relative max-w-[300px] flex-[1_1_260px] pt-6">
          <div className="absolute top-0 left-[18px] flex h-7 items-center rounded-t-lg bg-folder-tab px-3 text-[10px] font-normal tracking-[0.14em] text-ink-secondary uppercase">
            {KLAUS.name} · {KLAUS.no}
          </div>
          <div className="rounded-folder bg-folder p-3 shadow-[0_8px_24px_rgba(0,55,112,.1)]">
            <div className="flex rotate-[-0.5deg] flex-col gap-2.5 rounded-paper border border-paper-line bg-paper px-4 py-[18px]">
              <span className="border-b-[1.5px] border-ink pb-1.5 text-[11px] font-normal tracking-[0.22em] uppercase">Your notes</span>
              {notes.map((n) => (
                <div key={n.k}>
                  <div className="text-[9px] tracking-[0.12em] text-ink-mute uppercase">{n.k}</div>
                  <div className="font-hand text-[19px] text-brand-dark">{n.v}</div>
                </div>
              ))}
              <div className="text-[13px] text-ink-mute">{report.total - report.explored} more sections not explored</div>
            </div>
          </div>
        </aside>
      </main>
    </div>
  )
}
