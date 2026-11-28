import GlassPanel from '../ui/GlassPanel'
import { SECTIONS_TOTAL, STUDENTS } from '../../mock/supervisor'

const TH = 'p-3.5 font-normal'
const TD = 'px-3.5 py-2'

export default function StudentsTable({ sel, onSelect }: { sel: number; onSelect: (i: number) => void }) {
  return (
    <GlassPanel className="overflow-x-auto">
      <table className="w-full min-w-[620px] border-collapse text-[15px]">
        <thead>
          <tr className="text-left text-[13px] text-ink-mute">
            <th className="px-5 py-3.5 font-normal">Student</th>
            <th className={TH}>Year</th>
            <th className={TH}>Sessions</th>
            <th className={TH}>Last patient</th>
            <th className={`${TH} w-[220px]`}>Sections explored</th>
          </tr>
        </thead>
        <tbody>
          {STUDENTS.map((s, i) => (
            <tr key={i} className="border-t border-hairline transition-colors duration-200" style={{ background: i === sel ? 'rgba(233,230,255,.6)' : 'transparent' }}>
              <td className="px-5 py-2">
                <button
                  type="button"
                  aria-pressed={i === sel}
                  onClick={() => onSelect(i)}
                  className="min-h-11 cursor-pointer border-0 bg-transparent p-0 font-normal text-ink"
                >
                  {s.name}
                </button>
              </td>
              <td className={`${TD} tabular-nums`}>{s.year}</td>
              <td className={`${TD} tabular-nums`}>{s.sessions}</td>
              <td className={TD}>{s.last}</td>
              <td className={TD}>
                <div className="flex items-center gap-2.5">
                  <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-hairline">
                    <span className="block h-full bg-primary" style={{ width: `${(s.explored / SECTIONS_TOTAL) * 100}%` }} />
                  </span>
                  <span className="text-[13px] text-ink-mute tabular-nums">
                    {s.explored}/{SECTIONS_TOTAL}
                  </span>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </GlassPanel>
  )
}
