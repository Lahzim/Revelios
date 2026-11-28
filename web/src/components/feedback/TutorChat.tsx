import { useEffect, useRef, useState } from 'react'
import type { MockReport } from '../../types'

interface Msg {
  me: boolean
  text: string
}
interface Pending {
  a: string // object identity marks each queued answer, so the same chip asked twice still queues twice
}

// D-Feedback tutor card. Chips ask canned questions; answers arrive after typing dots, queued in order.
// shortcut: answers are the mock's canned ones; swap for a real tutor call (through llm.py) when it exists.
export default function TutorChat({ report }: { report: MockReport }) {
  const [chat, setChat] = useState<Msg[]>([])
  const [queue, setQueue] = useState<Pending[]>([])
  const list = useRef<HTMLDivElement>(null)
  const head = queue[0]

  // One timer per queued answer; asking more while one is pending does not restart it.
  useEffect(() => {
    if (!head) return
    const t = window.setTimeout(() => {
      setChat((c) => [...c, { me: false, text: head.a }])
      setQueue((q) => q.slice(1))
    }, 800)
    return () => window.clearTimeout(t)
  }, [head])

  useEffect(() => {
    list.current?.scrollTo({ top: list.current.scrollHeight })
  }, [chat.length, queue.length])

  const ask = (q: string, a: string) => {
    setChat((c) => [...c, { me: true, text: q }])
    setQueue((p) => [...p, { a }])
  }

  return (
    <div className="flex min-w-0 flex-[1_1_440px] animate-rise flex-col gap-3.5 rounded-panel bg-brand-dark p-6 text-white [animation-delay:.32s]">
      <h2 className="m-0 text-[20px] font-light tracking-[-0.2px]">Ask your tutor about this interview</h2>
      <div className="flex flex-wrap gap-2">
        {report.tutorAnswers.map(({ q, a }) => (
          <button
            key={q}
            type="button"
            onClick={() => ask(q, a)}
            className="min-h-10 cursor-pointer rounded-full border border-white/25 bg-white/[.06] px-3.5 text-[14px] font-light text-white"
          >
            {q}
          </button>
        ))}
      </div>
      <div ref={list} aria-live="polite" className="flex max-h-[260px] min-h-[110px] flex-1 flex-col gap-2.5 overflow-y-auto">
        {chat.map((m, i) => (
          <p
            key={i}
            className={`m-0 max-w-[88%] animate-rise rounded-[14px] px-3.5 py-2.5 text-[14px] leading-normal ${m.me ? 'self-end bg-primary' : 'self-start bg-white/10'}`}
          >
            {m.text}
          </p>
        ))}
        {head && (
          <span role="status" aria-label="Tutor is answering" className="flex gap-1 py-2.5">
            {['0s', '.2s', '.4s'].map((d) => (
              <span key={d} className="size-1.5 animate-dot rounded-full bg-white" style={{ animationDelay: d }} />
            ))}
          </span>
        )}
      </div>
      <button
        type="button"
        disabled
        title="Voice questions coming soon"
        className="flex min-h-11 cursor-not-allowed items-center gap-2 self-start rounded-full border-0 bg-primary px-[18px] text-[15px] font-normal text-white opacity-50"
      >
        <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
          <rect x="9" y="3" width="6" height="11" rx="3" />
          <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
        </svg>
        Hold to ask
      </button>
    </div>
  )
}
