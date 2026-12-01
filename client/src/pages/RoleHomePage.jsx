import { Link, Navigate, useParams } from 'react-router'
import { useAuth } from '../auth/AuthContext.jsx'

const roleByPath = {
  hiker: 'Hiker',
  employee: 'Employee',
  warden: 'Warden',
}

// small line icons drawn here: the characters used before (◷ ↗ ⌁ ＋) looked broken in some fonts
function Icon({ children }) {
  return <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">{children}</svg>
}

const icons = {
  clock: <Icon><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></Icon>,
  calendar: <Icon><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M3 10h18M8 3v4M16 3v4" /></Icon>,
  list: <Icon><path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01" /></Icon>,
  person: <Icon><circle cx="12" cy="8" r="4" /><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" /></Icon>,
  tables: <Icon><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></Icon>,
}

const roleHomeContent = {
  Hiker: {
    image: '/DSC00187.JPG',
    kicker: 'YOUR MOUNTAIN ESCAPE',
    actions: [
      { title: 'Check availability', description: 'Free times for your group.', to: '/availability', icon: 'clock' },
      { title: 'Book a table', description: 'Pick a day, a time and the guests.', to: '/customer/book-table', icon: 'calendar' },
      { title: 'Booking history', description: 'See and change your bookings.', to: '/customer/reservations', icon: 'list' },
    ],
  },
  Employee: {
    image: '/DSC00260.JPG',
    kicker: 'STAFF',
    actions: [
      { title: 'Reserve for a hiker', description: 'Book for someone at the door or on the phone.', to: '/employee/reservations/new', icon: 'person' },
      { title: 'Times & tables', description: 'Open service times and choose their tables.', to: '/employee/slots', icon: 'tables' },
    ],
  },
  Warden: {
    image: '/DSC00277.JPG',
    kicker: 'WARDEN',
    actions: [
      { title: 'Reserve for a hiker', description: 'Book for someone at the door or on the phone.', to: '/employee/reservations/new', icon: 'person' },
      { title: 'Times & tables', description: 'Open service times and choose their tables.', to: '/employee/slots', icon: 'tables' },
    ],
  },
}

function RoleHomePage() {
  const { role: pathRole } = useParams()
  const { session } = useAuth()
  const role = roleByPath[pathRole]

  if (!role) return <Navigate to="/404" replace />
  if (!session?.isAuthenticated || session.userProfile.role !== role) {
    return <Navigate to="/login" replace />
  }

  const content = roleHomeContent[role]

  return (
    <main className={`role-home-page role-home-${pathRole}`} style={{ '--role-home-image': `url("${content.image}")` }}>
      <section className="role-home-content" aria-labelledby="role-home-title">
        <p className="role-home-kicker">{content.kicker}</p>
        <h1 id="role-home-title">Welcome back, {session.userProfile.fullName?.split(' ')[0] || session.userProfile.email}</h1>
        <nav className="role-home-actions" aria-label={`${role} actions`}>
          {content.actions.map((action) => (
            <Link className="role-home-card" to={action.to} key={action.title}>
              <span className="role-home-card-icon" aria-hidden="true">{icons[action.icon]}</span>
              <span className="role-home-card-copy">
                <strong>{action.title}</strong>
                <span>{action.description}</span>
              </span>
            </Link>
          ))}
        </nav>
      </section>
    </main>
  )
}

export default RoleHomePage
