import type { PatientField } from '../../types'

interface Props {
  fields: PatientField[]
  size?: 'sm' | 'md' | 'lg' // sm: back of the folder (ChoosePatient); md: text mode; lg: Practise-room file
  photo?: string // portrait next to the first field
  fresh?: string // label (k) of a field that just filled in: highlight flash (md only, as in the design)
  className?: string
}

// Paper form with a paperclip; values in Caveat handwriting, placeholders in faint ink.
export default function PatientSheet({ fields, size = 'md', photo, fresh, className = '' }: Props) {
  const sm = size === 'sm'
  const lg = size === 'lg'
  return (
    <div
      className={`relative box-border flex flex-col border border-paper-line bg-paper px-[18px] ${
        sm ? 'gap-2 rounded-[4px] py-5 shadow-sheet' : 'rotate-[-0.5deg] gap-2.5 rounded-paper pt-[22px] pb-[18px] shadow-paper'
      } ${className}`}
    >
      <svg
        aria-hidden="true"
        width={sm ? 16 : 18}
        height={sm ? 40 : 44}
        viewBox="0 0 18 44"
        className={`absolute top-[-14px] ${sm ? 'right-6' : 'right-[26px]'}`}
      >
        <path d="M5 30V8a4 4 0 0 1 8 0v26a6 6 0 0 1-12 0V12" fill="none" stroke="#8a97a8" strokeWidth="2" strokeLinecap="round" />
      </svg>
      <div className={`border-b-[1.5px] border-ink pb-2 text-center font-normal tracking-[0.24em] uppercase ${sm ? 'text-[11px]' : 'text-xs'}`}>
        Patient information
      </div>
      {fields.map((f, i) => (
        <div key={f.k} className={photo && i === 0 ? 'flex items-center gap-3.5' : undefined}>
        {photo && i === 0 && <img src={photo} alt="" className="size-16 flex-none rounded-full bg-folder-photo object-cover" />}
        <div className={`flex min-w-0 flex-1 flex-col gap-px ${sm ? '' : '-mx-1 rounded px-1 py-0.5'} ${!sm && fresh === f.k ? 'animate-highlight' : ''}`}>
          <span className={`font-normal tracking-[0.12em] uppercase ${lg ? 'text-[11px] text-ink-secondary' : 'text-[9px] text-ink-mute'}`}>{f.k}</span>
          <span
            className={`border-b border-dotted border-hairline-input pb-0.5 font-hand ${lg ? 'text-[28px]' : 'text-[19px]'} ${sm ? 'leading-[1.15]' : 'leading-[1.2]'} ${
              f.placeholder ? 'text-ink-faint' : 'text-brand-dark'
            }`}
          >
            {f.v}
          </span>
        </div>
        </div>
      ))}
    </div>
  )
}
