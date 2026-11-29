import { useState } from 'react'
import Button from '../components/ui/Button'
import GlassPanel from '../components/ui/GlassPanel'
import MeshBackground, { MESH } from '../components/ui/MeshBackground'

// Rebuilt from web/design-ref/D-Login.dc.html. Sign-in is a concept: fields are not read or sent anywhere.

type Role = 'student' | 'supervisor'
const ROLES: [Role, string, string][] = [
  ['student', 'Medical student', 'Practice with AI patients, get graded feedback, track your progress'],
  ['supervisor', 'Supervising doctor', 'Create patients with their symptoms and evaluate your students'],
]

const INPUT = 'min-h-11 box-border rounded-input border border-hairline-input bg-white px-3 text-[15px] text-ink'

export default function LoginScreen() {
  const [role, setRole] = useState<Role>('student')
  const next = role === 'student' ? 'profile' : 'supervisor'
  return (
    <div className="relative flex min-h-screen flex-col overflow-hidden bg-canvas-soft">
      <MeshBackground {...MESH.login} />
      <header className="relative mx-auto box-border w-full max-w-[1200px] px-6 py-5">
        <a href="#home" className="inline-flex min-h-11 items-center text-xl font-medium tracking-[-0.4px] text-ink no-underline">
          Revelios
        </a>
      </header>
      <main className="relative flex flex-1 items-center justify-center p-6">
        <GlassPanel className="box-border flex w-full max-w-[460px] animate-rise flex-col gap-[22px] p-10">
          <div className="flex flex-col gap-1.5">
            <h1 className="m-0 text-[32px] font-light tracking-[-0.64px]">{role === 'student' ? 'Welcome, future Doctor' : 'Welcome, Doctor'}</h1>
            <p className="m-0 text-[15px] text-ink-mute">You're signing in as:</p>
          </div>
          <div className="grid grid-cols-2 gap-2.5">
            {ROLES.map(([id, title, sub]) => {
              const on = role === id
              return (
                <button
                  key={id}
                  type="button"
                  aria-pressed={on}
                  onClick={() => setRole(id)}
                  className={`flex min-h-28 cursor-pointer flex-col items-start gap-1.5 rounded-card p-4 text-left text-ink transition-[border-color,box-shadow,translate] duration-200 hover:-translate-y-0.5 ${on ? 'border-[1.5px] border-primary bg-white shadow-[0_0_0_4px_rgba(83,58,253,.12)]' : 'border border-hairline bg-white/55'}`}
                >
                  <span className="text-base font-normal">{title}</span>
                  <span className="text-[13px] leading-[1.4] text-ink-mute">{sub}</span>
                </button>
              )
            })}
          </div>
          <Button size="lg" to={next}>
            Continue with university account
          </Button>
          <div className="flex items-center gap-3 text-[13px] text-ink-mute">
            <span className="h-px flex-1 bg-hairline" />
            or
            <span className="h-px flex-1 bg-hairline" />
          </div>
          <div className="flex flex-col gap-3">
            <label className="flex flex-col gap-1.5 text-sm font-normal">
              Email
              <input type="email" placeholder="name@university.edu" className={INPUT} />
            </label>
            <label className="flex flex-col gap-1.5 text-sm font-normal">
              Password
              <input type="password" placeholder="••••••••" className={INPUT} />
            </label>
            <Button size="lg" variant="secondary" to={next}>
              {role === 'student' ? 'Sign in as student' : 'Sign in as supervisor'}
            </Button>
          </div>
          <p className="m-0 text-[13px] text-ink-mute">Demo version: sign-in isn't connected yet, so you can continue without an account.</p>
        </GlassPanel>
      </main>
    </div>
  )
}
