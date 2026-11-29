import AssessmentLab from './AssessmentLab'
import { useEffect, type JSX } from 'react'
import { DEV_NAV, navigate, ROUTES, useRoute, type Route } from './app/router'
import ChooseScreen from './screens/ChooseScreen'
import FeedbackScreen from './screens/FeedbackScreen'
import FinishScreen from './screens/FinishScreen'
import { isTeacher } from './components/home/HomeDialogs'
import HomeScreen from './screens/HomeScreen'
import SupervisorScreen from './screens/SupervisorScreen'
import CreateScreen from './screens/CreateScreen'
import KitScreen from './screens/KitScreen'
import PractiseScreen from './screens/PractiseScreen'
import BedrockTextScreen from './screens/BedrockTextScreen'
import { readSelection } from './api/patients'
import ProgressScreen from './screens/ProgressScreen'

function PractiseRoute() { return readSelection()?.mode === 'text' ? <BedrockTextScreen /> : <PractiseScreen /> }

const SCREENS: Record<Route, () => JSX.Element> = {
  home: HomeScreen,
  assessment: AssessmentLab,
  choose: ChooseScreen,
  practise: PractiseRoute,
  finish: FinishScreen,
  feedback: FeedbackScreen,
  progress: ProgressScreen,
  supervisor: SupervisorScreen,
  'teacher-patients': SupervisorScreen,
  create: CreateScreen,
  kit: KitScreen,
}

// Small route switcher for development. Shows on "kit" always, elsewhere only while DEV_NAV is true.
function DevNav({ current }: { current: Route }) {
  return (
    <nav
      aria-label="Dev routes"
      className="glass fixed bottom-3 left-1/2 z-50 flex max-w-[calc(100vw-24px)] -translate-x-1/2 gap-1 overflow-x-auto rounded-full p-1"
    >
      {ROUTES.map((r) => (
        <button
          key={r}
          type="button"
          aria-current={r === current ? 'page' : undefined}
          onClick={() => navigate(r)}
          className={`min-h-8 cursor-pointer rounded-full border-0 px-3 text-xs font-normal ${r === current ? 'bg-primary text-white' : 'bg-transparent text-ink-secondary'}`}
        >
          {r}
        </button>
      ))}
    </nav>
  )
}

export default function App() {
  const route = useRoute()
  const teacherRoute = route === 'supervisor' || route === 'teacher-patients' || route === 'create'
  const needsTeacher = teacherRoute && !isTeacher()
  useEffect(() => {
    if (needsTeacher) navigate('home')
  }, [needsTeacher])
  if (window.location.pathname === "/assessment-lab" || new URLSearchParams(window.location.search).has("run")) return <AssessmentLab />
  const Screen = needsTeacher ? HomeScreen : SCREENS[route]
  return (
    <>
      <Screen />
      {(DEV_NAV || route === 'kit') && <DevNav current={route} />}
    </>
  )
}
