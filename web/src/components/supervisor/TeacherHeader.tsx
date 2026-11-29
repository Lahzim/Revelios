import { useRoute } from '../../app/router'
import Logo from '../ui/Logo'

export default function TeacherHeader({ onStudents }: { onStudents?: () => void }) {
  const students = useRoute() === 'supervisor'
  const link = 'inline-flex min-h-11 items-center justify-center rounded-full px-5 text-[15px] no-underline sm:px-7'
  const color = (active: boolean) => active ? 'bg-primary text-white' : 'text-ink-secondary hover:bg-pale-soft'
  return <header className="relative mx-auto flex w-full max-w-[1200px] flex-wrap items-center justify-between gap-x-5 gap-y-2 px-5 py-[18px] sm:px-6">
    <Logo />
    <nav aria-label="Teacher workspace" className="inline-flex items-center gap-2 rounded-full bg-white/85 p-1 shadow-paper">
      <a className={`${link} ${color(students)}`} href="#supervisor" aria-current={students ? 'page' : undefined} onClick={onStudents}>Students</a>
      <a className={`${link} ${color(!students)}`} href="#teacher-patients" aria-current={!students ? 'location' : undefined}>Patients</a>
    </nav>
  </header>
}
