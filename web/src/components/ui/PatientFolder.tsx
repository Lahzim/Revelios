import type { CSSProperties, HTMLAttributes } from 'react'
import type { PatientFile } from '../../types'
import PatientSheet from './PatientSheet'

type Props = Omit<HTMLAttributes<HTMLButtonElement>, 'children'> & {
  patient: PatientFile
  open?: boolean // flipped to show the PatientSheet
  lifted?: boolean // hover pose
  wrapperClassName?: string // e.g. animate-deal; pile position goes on a parent or via wrapperStyle
  wrapperStyle?: CSSProperties
}

// 280x380 manila folder with tab, name label and photo; flips (0.7s) to the patient sheet.
export default function PatientFolder({ patient: p, open = false, lifted = false, wrapperClassName = '', wrapperStyle, ...rest }: Props) {
  const locked = p.locked
  return (
    <div className={`relative h-[380px] w-[280px] perspective-[1400px] ${wrapperClassName}`} style={wrapperStyle}>
      <button
        type="button"
        aria-label={locked ? `${p.name}, locked` : `Open the folder of ${p.name}`}
        aria-expanded={locked ? undefined : open}
        disabled={locked}
        className={`relative block h-full w-full border-0 bg-transparent p-0 text-left transition-transform duration-[550ms] ease-smooth ${
          locked ? 'cursor-default' : 'cursor-pointer'
        } ${lifted && !open ? '-translate-y-11 scale-[1.04]' : ''}`}
        {...rest}
      >
        <div className={`flip absolute inset-0 ${open ? 'rotate-y-180' : ''}`}>
          {/* front */}
          <div className="face absolute inset-0">
            <div
              className={`absolute top-0 left-4 flex h-[26px] items-center rounded-t-lg px-3 text-[10px] font-normal tracking-[0.14em] text-ink-secondary uppercase ${
                locked ? 'bg-folder-locked-tab' : 'bg-folder-tab'
              }`}
            >
              {p.no}
            </div>
            <div
              className={`absolute top-[26px] right-0 bottom-0 left-0 box-border flex flex-col gap-3.5 rounded-folder p-[22px] shadow-folder ${
                locked ? 'bg-folder-locked' : 'bg-folder'
              }`}
            >
              <div className="rotate-[-2deg] self-start rounded-paper border border-paper-line bg-paper px-3.5 py-2.5 shadow-paper">
                <div className="text-[9px] tracking-[0.14em] text-ink-mute uppercase">Patient</div>
                <div className={`font-hand text-[30px] leading-[1.05] ${locked ? 'text-ink-faint' : 'text-brand-dark'}`}>{p.name}</div>
              </div>
              <div
                aria-hidden="true"
                className={`flex h-[120px] w-[100px] rotate-2 items-end justify-center overflow-hidden rounded-paper border-4 border-paper shadow-paper ${
                  locked ? 'bg-folder-locked-photo' : 'bg-folder-photo'
                }`}
              >
                <svg width="70" height="80" viewBox="0 0 24 28" fill={locked ? '#c3cdd9' : '#c9b48e'}>
                  <circle cx="12" cy="9" r="5" />
                  <path d="M2 28c1-7 5-11 10-11s9 4 10 11z" />
                </svg>
              </div>
              <span className="text-[15px] text-ink-secondary">{p.sub}</span>
              <span className={`mt-auto text-[13px] font-normal ${locked ? 'text-ink-mute' : 'text-primary'}`}>
                {locked ? 'Locked' : open ? 'File open' : 'Open folder'}
              </span>
            </div>
          </div>
          {/* back */}
          {!locked && (
            <div className="face absolute inset-x-0 top-[26px] bottom-0 rotate-y-180">
              <PatientSheet fields={p.fields} size="sm" className="h-full" />
            </div>
          )}
        </div>
      </button>
    </div>
  )
}
