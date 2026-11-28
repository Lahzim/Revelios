import type { JSX } from 'react'
import { DEV_NAV, navigate, ROUTES, useRoute, type Route } from './app/router'
import ChooseScreen from './screens/ChooseScreen'
import CreateScreen from './screens/CreateScreen'
import FeedbackScreen from './screens/FeedbackScreen'
import FinishScreen from './screens/FinishScreen'
import HomeScreen from './screens/HomeScreen'
import KitScreen from './screens/KitScreen'
import LoginScreen from './screens/LoginScreen'
import PractiseScreen from './screens/PractiseScreen'
import ProfileScreen from './screens/ProfileScreen'
import SupervisorScreen from './screens/SupervisorScreen'

const SCREENS: Record<Route, () => JSX.Element> = {
  home: HomeScreen,
  login: LoginScreen,
  profile: ProfileScreen,
  choose: ChooseScreen,
  practise: PractiseScreen,
  finish: FinishScreen,
  feedback: FeedbackScreen,
  supervisor: SupervisorScreen,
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
  const Screen = SCREENS[route]
  return (
    <>
      <Screen />
      {(DEV_NAV || route === 'kit') && <DevNav current={route} />}
    </>
  )
}
