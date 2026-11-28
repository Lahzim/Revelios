import type { PatientField } from '../../types'
import PatientSheet from '../ui/PatientSheet'

// D-Practise left column: manila folder with tab, the patient sheet clipped inside.
export default function PatientFile({ no, fields, fresh }: { no: string; fields: PatientField[]; fresh?: string }) {
  return (
    <aside aria-label="Patient file" className="relative max-w-[320px] flex-[1_1_280px] pt-6">
      <div className="absolute top-0 left-[18px] flex h-[30px] items-center rounded-t-lg bg-folder-tab px-3.5 text-[11px] font-normal tracking-[0.14em] text-ink-secondary uppercase">
        Patient file · {no}
      </div>
      <div className="rounded-folder bg-folder px-3 pt-3.5 pb-[18px] shadow-folder-flat">
        <PatientSheet fields={fields} fresh={fresh} />
      </div>
    </aside>
  )
}
