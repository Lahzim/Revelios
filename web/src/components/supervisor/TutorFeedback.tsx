import Button from '../ui/Button'
import GlassPanel from '../ui/GlassPanel'
import Toast, { useToast } from '../ui/Toast'
import { COMMENT_PLACEHOLDER, STUDENT_REFLECTION, TUTOR_SECTIONS } from '../../mock/supervisor'

interface Props {
  name: string
  tab: number
  onTab: (i: number) => void
  comment: string
  onComment: (text: string) => void
}

export default function TutorFeedback({ name, tab, onTab, comment, onComment }: Props) {
  const [sent, flash] = useToast()
  const cur = TUTOR_SECTIONS[tab]
  return (
    <GlassPanel className="flex min-w-0 flex-[999_1_520px] animate-rise flex-col gap-[18px] p-7" style={{ animationDelay: '.08s' }}>
      <h2 className="m-0 text-[26px] font-light tracking-[-0.26px]">Tutor feedback</h2>
      <div role="tablist" className="grid grid-cols-3 gap-2.5">
        {TUTOR_SECTIONS.map((s, i) => {
          const on = i === tab
          return (
            <button
              key={s.label}
              type="button"
              role="tab"
              aria-selected={on}
              onClick={() => onTab(i)}
              className={`flex cursor-pointer flex-col items-start gap-1 rounded-card border p-3.5 text-left text-ink transition-[background-color,border-color] duration-200 ${
                on ? 'border-primary bg-white' : 'border-hairline bg-white/50'
              }`}
            >
              <span className="text-[13px] text-ink-secondary">{s.label}</span>
              <span className="text-[26px] font-light tabular-nums">{s.score}</span>
            </button>
          )
        })}
      </div>
      <div role="tabpanel" className="flex animate-rise flex-col gap-2 text-base leading-[1.55]">
        <p className="m-0">
          <span className="font-normal">Strength · </span>
          {cur.good}
        </p>
        <p className="m-0">
          <span className="font-normal">Gap · </span>
          {cur.gap}
        </p>
        <p className="m-0 text-ink-mute">{STUDENT_REFLECTION}</p>
      </div>
      <label className="flex flex-col gap-1.5 text-sm font-normal">
        Your comment to {name}
        <textarea
          rows={3}
          value={comment}
          onChange={(e) => onComment(e.target.value)}
          placeholder={COMMENT_PLACEHOLDER}
          className="box-border rounded-input border border-hairline-input bg-white px-3 py-2.5 text-[15px] text-ink"
        />
      </label>
      <div className="flex items-center gap-3.5">
        <Button
          disabled={!comment.trim()}
          onClick={() => {
            flash()
            onComment('')
          }}
          className="min-h-[46px]! px-[22px]!"
        >
          Send comment
        </Button>
        <Toast show={sent}>Sent to {name} ✓</Toast>
      </div>
    </GlassPanel>
  )
}
