// Live "what students see" folder on D-CreatePatient. Same look as ui/PatientFolder, but static, with a
// "New file" tab, grey placeholder name and the avatar line.

export const SEXES = ['Female', 'Male', 'Diverse'] as const
export type Sex = (typeof SEXES)[number]

function ageBand(age: string) {
  if (!age) return 'age not set'
  const a = Number(age)
  return a < 30 ? 'under 30' : a < 50 ? '30–49' : a < 65 ? '50–64' : '65+'
}

export default function FolderPreview({ name, age, job, sex }: { name: string; age: string; job: string; sex: Sex }) {
  return (
    <div className="relative pt-[26px] transition-transform duration-300 ease-smooth hover:-translate-y-[3px] hover:-rotate-1">
      <div className="absolute top-0 left-4 flex h-[26px] items-center rounded-t-lg bg-folder-tab px-3 text-[10px] font-normal tracking-[0.14em] text-ink-secondary uppercase">
        New file
      </div>
      <div className="box-border flex min-h-[330px] flex-col gap-3.5 rounded-folder bg-folder p-[22px] shadow-folder">
        <div className="rotate-[-2deg] self-start rounded-paper border border-paper-line bg-paper px-3.5 py-2.5 shadow-paper">
          <div className="text-[9px] tracking-[0.14em] text-ink-mute uppercase">Patient</div>
          <div className={`font-hand text-[30px] leading-[1.05] ${name ? 'text-brand-dark' : 'text-ink-faint'}`}>{name || 'Name'}</div>
        </div>
        <div className="flex items-end gap-3.5">
          <div
            aria-hidden="true"
            className="flex h-[120px] w-[100px] rotate-2 items-end justify-center overflow-hidden rounded-paper border-4 border-paper bg-folder-photo shadow-paper"
          >
            <svg width="70" height="80" viewBox="0 0 24 28" fill="var(--color-folder-silhouette)">
              <circle cx="12" cy="9" r="5" />
              <path d="M2 28c1-7 5-11 10-11s9 4 10 11z" />
            </svg>
          </div>
          <span className="text-xs leading-[1.4] text-ink-secondary">
            3D avatar:
            <br />
            {sex.toLowerCase()} · {ageBand(age)}
          </span>
        </div>
        <span className="text-[15px] text-ink-secondary">
          {age || '[Age]'} · {job || '[Occupation]'}
        </span>
      </div>
    </div>
  )
}
