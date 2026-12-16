import { Link, Navigate, useLocation, useParams } from 'react-router'
import { useAuth } from '../auth/AuthContext.jsx'

const roleByPath = {
  hiker: 'Hiker',
  employee: 'Employee',
  warden: 'Warden',
}

// small coloured drawings of the actions, in SVG so they look the same in every font
function Icon({ children }) {
  return <svg aria-hidden="true" width="40" height="40" viewBox="0 0 48 48">{children}</svg>
}

const icons = {
  clock: (
    <Icon>
      <circle cx="24" cy="24" r="21" fill="#e9a06b" />
      <circle cx="24" cy="24" r="16.5" fill="#fff" />
      <g stroke="#2b211a" strokeWidth="2" strokeLinecap="round"><path d="M24 10.5v3M24 34.5v3M10.5 24h3M34.5 24h3M24 24V16M24 24l6 3.5" /></g>
      <path d="M24 24l-5 7" stroke="#c8463b" strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="24" cy="24" r="2" fill="#2b211a" />
    </Icon>
  ),
  calendar: (
    <Icon>
      <rect x="5" y="9" width="38" height="34" rx="5" fill="#fff" stroke="#d9cfc3" strokeWidth="1.5" />
      <path d="M5 14a5 5 0 0 1 5-5h28a5 5 0 0 1 5 5v5H5z" fill="#c8463b" />
      <g fill="#5f4a3a"><rect x="13" y="5" width="4" height="9" rx="2" /><rect x="31" y="5" width="4" height="9" rx="2" /></g>
      <g fill="#e6dfd6"><rect x="10" y="24" width="6" height="5" rx="1" /><rect x="21" y="24" width="6" height="5" rx="1" /><rect x="10" y="33" width="6" height="5" rx="1" /><rect x="21" y="33" width="6" height="5" rx="1" /><rect x="32" y="33" width="6" height="5" rx="1" /></g>
      <rect x="31" y="23" width="8" height="7" rx="1.5" fill="#2f6b3a" />
    </Icon>
  ),
  list: (
    <Icon>
      <rect x="8" y="7" width="32" height="37" rx="4" fill="#a8703f" />
      <rect x="12" y="12" width="24" height="29" rx="2" fill="#fff" />
      <rect x="17" y="4" width="14" height="7" rx="2" fill="#9aa5ad" />
      <path d="M15.5 19l2 2 3.5-4M15.5 28l2 2 3.5-4" fill="none" stroke="#2f6b3a" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M24 19h8M24 28h8M16 36h16" stroke="#cfc6bb" strokeWidth="2.2" strokeLinecap="round" />
    </Icon>
  ),
  person: (
    <Icon>
      <circle cx="24" cy="15" r="8" fill="#f2c6a0" />
      <path d="M16 13c1-6 15-7 16 0-3-2-12-2-16 0z" fill="#6b4226" />
      <path d="M8 43c1-10 8-15 16-15s15 5 16 15z" fill="#3f6f9a" />
      <rect x="31" y="27" width="8" height="12" rx="3" fill="#e9a06b" />
      <path d="M20 28l4 6 4-6" fill="none" stroke="#2c5375" strokeWidth="2" />
    </Icon>
  ),
  // a plate between fork and knife, for the menus
  meal: (
    <Icon>
      <circle cx="24" cy="25" r="14" fill="#e9a06b" />
      <circle cx="24" cy="25" r="10" fill="#fff" />
      <circle cx="24" cy="25" r="6" fill="#f6e3c8" />
      <path d="M4 7v9M7 7v9M10 7v9M4 16q3 3 6 0M7 18v24" fill="none" stroke="#7a4b2a" strokeWidth="2.2" strokeLinecap="round" />
      <path d="M41 7c4 3 5 10 3 15h-3z" fill="#7a4b2a" />
      <path d="M42.5 22v20" stroke="#7a4b2a" strokeWidth="2.4" strokeLinecap="round" />
    </Icon>
  ),
  tables: (
    <Icon>
      <g fill="#7a4b2a"><rect x="19" y="3" width="10" height="6" rx="2" /><rect x="19" y="39" width="10" height="6" rx="2" /><rect x="3" y="19" width="6" height="10" rx="2" /><rect x="39" y="19" width="6" height="10" rx="2" /></g>
      <circle cx="24" cy="24" r="13" fill="#c68b59" />
      <circle cx="24" cy="24" r="9" fill="#d9a575" />
      <circle cx="20" cy="21" r="2.5" fill="#fff" />
      <circle cx="28" cy="27" r="2.5" fill="#fff" />
    </Icon>
  ),
}

const roleHomeContent = {
  Hiker: {
    kicker: 'YOUR MOUNTAIN ESCAPE',
    actions: [
      { title: 'Check availability', description: 'Free times for your group.', to: '/availability', icon: 'clock' },
      { title: 'Book a table', description: 'Pick a day, a time and the guests.', to: '/customer/book-table', icon: 'calendar' },
      { title: 'Booking history', description: 'See and change your bookings.', to: '/customer/reservations', icon: 'list' },
      { title: 'Meal times & menus', description: 'Browse service times, dishes and allergen information.', to: '/meals', icon: 'meal' },
    ],
  },
  Employee: {
    kicker: 'STAFF',
    actions: [
      { title: 'Reserve for a hiker', description: 'Book for someone at the door or on the phone.', to: '/employee/reservations/new', icon: 'person' },
      { title: 'Manage reservations', description: 'Find bookings and make on-site changes.', to: '/employee/reservations', icon: 'list' },
      { title: 'Times & tables', description: 'Open service times and choose their tables.', to: '/employee/slots', icon: 'tables' },
      { title: 'Occupancy', description: 'See booked and remaining seats for every service time.', to: '/employee/occupancy', icon: 'clock' },
      { title: 'Menus & dishes', description: 'Build menus, manage dishes and assign future service times.', to: '/employee/menus', icon: 'meal' },
    ],
  },
  Warden: {
    kicker: 'WARDEN',
    actions: [
      { title: 'Reserve for a hiker', description: 'Book for someone at the door or on the phone.', to: '/employee/reservations/new', icon: 'person' },
      { title: 'Manage reservations', description: 'Find bookings and make on-site changes.', to: '/employee/reservations', icon: 'list' },
      { title: 'Times & tables', description: 'Open service times and choose their tables.', to: '/employee/slots', icon: 'tables' },
      { title: 'Occupancy', description: 'See booked and remaining seats for every service time.', to: '/employee/occupancy', icon: 'clock' },
      { title: 'Menus & dishes', description: 'Build menus, manage dishes and assign future service times.', to: '/employee/menus', icon: 'meal' },
    ],
  },
}

function RoleHomePage() {
  const { role: pathRole } = useParams()
  const { session } = useAuth()
  const welcome = useLocation().state?.welcome
  const role = roleByPath[pathRole]

  if (!role) return <Navigate to="/404" replace />
  if (!session?.isAuthenticated || session.userProfile.role !== role) {
    return <Navigate to="/login" replace />
  }

  const content = roleHomeContent[role]

  return (
    <main className={`role-home-page role-home-${pathRole}${welcome ? ' role-home-welcome' : ''}`}>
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
