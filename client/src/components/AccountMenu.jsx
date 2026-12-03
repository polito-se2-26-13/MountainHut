import { useRef } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { useAuth } from '../auth/AuthContext.jsx'

function initialsForUser(user) {
  const name = user?.fullName?.trim()
  if (name) {
    return name.split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase()
  }
  return user?.email?.[0]?.toUpperCase() || 'U'
}

function getAccountLinks(pathname, role) {
  if (pathname.startsWith('/home/')) return []
  if (role === 'Hiker') return [
    { label: 'Book a table', to: '/customer/book-table' },
    { label: 'Booking history', to: '/customer/reservations' },
  ]
  return [
    { label: 'Reserve for a hiker', to: '/employee/reservations/new' },
    { label: 'Times & tables', to: '/employee/slots' },
  ]
}

function AccountMenu() {
  const { session, signOut } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const menuRef = useRef(null)

  if (!session?.isAuthenticated || ['/login', '/register', '/forgot-password', '/set-password'].includes(location.pathname)) return null

  const role = session.userProfile.role
  const accountName = session.userProfile.fullName || session.userProfile.email
  // the logo already leads to the home of the role, whose cards are the same links, and the booking page shows the free seats
  const links = getAccountLinks(location.pathname, role)

  function handleSignOut() {
    if (menuRef.current) menuRef.current.open = false
    signOut()
    void navigate('/login', { replace: true })
  }

  return (
    <header className="site-nav">
      <nav className="site-nav-inner" aria-label="Main navigation">
        <Link className="site-nav-brand" to={`/home/${role.toLowerCase()}`} aria-label="MountainHut dashboard">
          <img src="/logo.png" alt="" />
          <span className="site-nav-brand-name">Mountain<span>Hut</span></span>
        </Link>
        <div className="site-nav-links">
          {links.map((link) => (
            <Link
              className={location.pathname === link.to ? 'site-nav-link site-nav-link-active' : 'site-nav-link'}
              aria-current={location.pathname === link.to ? 'page' : undefined}
              to={link.to}
              key={link.to}
            >
              {link.label}
            </Link>
          ))}
        </div>
        <details className="account-menu" ref={menuRef}>
          <summary className="account-trigger" aria-label={`Account menu for ${accountName}`}>
            <span className="account-avatar">{initialsForUser(session.userProfile)}</span>
            <span className="account-trigger-copy">
              <strong>{accountName}</strong>
              <small>{role}</small>
            </span>
            <span className="account-trigger-chevron" aria-hidden="true">⌄</span>
          </summary>
          <div className="account-dropdown">
            <div className="account-identity">
              <strong>{session.userProfile.fullName || session.userProfile.email}</strong>
              <span>{role}</span>
            </div>
            <button className="account-signout" type="button" onClick={handleSignOut}>
              <span aria-hidden="true">↪</span> Sign out
            </button>
          </div>
        </details>
      </nav>
    </header>
  )
}

export default AccountMenu
