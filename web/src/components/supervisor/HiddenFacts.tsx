import { useState } from 'react'

// D-CreatePatient section C. Editable rows in local state only; the [..] placeholders are the design's.
const COLS = [
  ['topic', 'Topic', '[Topic]'],
  ['vague', 'Vague', '[evasive wording]'],
  ['partial', 'Partial', '[more detail]'],
  ['full', 'Full', '[whole truth]'],
] as const

type Fact = { id: number; red: boolean } & Record<(typeof COLS)[number][0], string>

let nextId = 0
const blank = (): Fact => ({ id: nextId++, topic: '', vague: '', partial: '', full: '', red: false })

const TH = 'p-2 font-normal'

export default function HiddenFacts({ checked, onChecked }: { checked: boolean; onChecked: (v: boolean) => void }) {
  const [rows, setRows] = useState<Fact[]>(() => [blank()])
  const edit = (id: number, patch: Partial<Fact>) => setRows((rs) => rs.map((r) => (r.id === id ? { ...r, ...patch } : r)))

  return (
    <fieldset className="m-0 flex animate-rise flex-col gap-3.5 rounded-panel border-0 bg-brand-dark p-6 text-white" style={{ animationDelay: '.18s' }}>
      <legend className="rounded-full border border-white/30 bg-brand-dark px-2.5 py-1 text-xs font-normal">C · Hidden facts — never shown to students</legend>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] border-collapse text-sm">
          <thead>
            <tr className="text-left text-xs text-pale">
              {COLS.map(([k, label]) => (
                <th key={k} className={TH}>
                  {label}
                </th>
              ))}
              <th className={TH}>Red flag</th>
              <th className={TH}>
                <span className="sr-only">Remove</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={r.id} className="border-t border-white/15">
                {COLS.map(([k, label, ph], c) => (
                  <td key={k} className="px-2 py-2.5">
                    <input
                      type="text"
                      value={r[k]}
                      onChange={(e) => edit(r.id, { [k]: e.target.value })}
                      placeholder={ph}
                      aria-label={`${label}, fact ${i + 1}`}
                      className={`box-border min-h-11 w-full rounded-input border border-white/25 bg-white/5 px-2 text-sm placeholder:text-white/50 ${
                        c === 0 ? 'text-white' : 'text-[#d9dcff]'
                      }`}
                    />
                  </td>
                ))}
                <td className="px-2 py-2.5">
                  <label className="flex min-h-11 cursor-pointer items-center gap-2">
                    <input
                      type="checkbox"
                      checked={r.red}
                      onChange={(e) => edit(r.id, { red: e.target.checked })}
                      aria-label={`Red flag, fact ${i + 1}`}
                      className="size-5 accent-primary"
                    />
                    {r.red ? 'yes' : 'no'}
                  </label>
                </td>
                <td className="px-2 py-2.5">
                  {rows.length > 1 && (
                    <button
                      type="button"
                      aria-label="Remove hidden fact"
                      onClick={() => setRows((rs) => rs.filter((x) => x.id !== r.id))}
                      className="min-h-11 min-w-11 cursor-pointer rounded-full border border-white/30 bg-transparent px-3 text-[13px] text-white"
                    >
                      Remove
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <button
        type="button"
        onClick={() => setRows((rs) => [...rs, blank()])}
        className="min-h-[42px] cursor-pointer self-start rounded-full border border-dashed border-white/40 bg-transparent px-4 text-sm text-white"
      >
        + Add a hidden fact
      </button>
      <label className="flex min-h-11 items-center gap-2.5 text-sm">
        <input type="checkbox" checked={checked} onChange={(e) => onChecked(e.target.checked)} className="size-5 accent-primary" />I checked this case medically. Patients may evade or downplay, never lie.
      </label>
    </fieldset>
  )
}
