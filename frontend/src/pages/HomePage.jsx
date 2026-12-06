import { useAuth } from '../auth/AuthContext.js'
import WhosOff from '../components/WhosOff.jsx'
import BalancePanel from '../components/home/BalancePanel.jsx'
import EventsPanel from '../components/home/EventsPanel.jsx'
import QuickActions from '../components/home/QuickActions.jsx'
import TasksPanel from '../components/home/TasksPanel.jsx'
import { personName } from '../utils/format.js'

// Dashboard: [balance + quick actions] [tasks + who's off] [events calendar]
export default function HomePage() {
  const { user } = useAuth()

  return (
    <>
      <h1 className="h3 mb-4">Welcome, {personName(user)}</h1>
      <div className="row g-4">
        <div className="col-lg-6 col-xxl-4 d-flex flex-column gap-4">
          <BalancePanel />
          <QuickActions user={user} />
        </div>
        <div className="col-lg-6 col-xxl-4 d-flex flex-column gap-4">
          <TasksPanel user={user} />
          <WhosOff currentUserId={user.id} />
        </div>
        <div className="col-lg-12 col-xxl-4">
          <EventsPanel />
        </div>
      </div>
    </>
  )
}
