import { useEffect, useRef } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { useAuth } from '../auth/AuthContext.jsx'

function getAccountLinks(pathname, role) {
  if (pathname.startsWith('/home/')) return []
  if (role === 'Hiker') return [
    { label: 'Availability', to: '/availability' },
    { label: 'Book a table', to: '/customer/book-table' },
    { label: 'Booking history', to: '/customer/reservations' },
    { label: 'Meal times & menus', to: '/meals' },
  ]
  return [
    { label: 'Reserve for a hiker', to: '/employee/reservations/new' },
    { label: 'Manage reservations', to: '/employee/reservations' },
    { label: 'Times & tables', to: '/employee/slots' },
    { label: 'Occupancy', to: '/employee/occupancy' },
    { label: 'Menus & dishes', to: '/employee/menus' },
  ]
}

function AccountMenu() {
  const { session, signOut } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const menuRef = useRef(null)
  const linksRef = useRef(null)

  // a <details> stays open by itself: the menu closes when the page changes, on a click outside it and on Escape
  useEffect(() => {
    if (menuRef.current) menuRef.current.open = false
  }, [location.pathname])

  useEffect(() => {
    function close(event) {
      const menu = menuRef.current
      if (!menu?.open) return
      if (event.key === 'Escape') {
        menu.open = false
        menu.querySelector('summary').focus()
      } else if (event.type === 'pointerdown' && !menu.contains(event.target)) {
        menu.open = false
      }
    }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('pointerdown', close)
      document.removeEventListener('keydown', close)
    }
  }, [])

  // where the pages do not fit they scroll sideways in the bar: the page open goes to the middle
  useEffect(() => {
    const row = linksRef.current
    const active = row?.querySelector('[aria-current="page"]')
    if (active) row.scrollLeft += active.getBoundingClientRect().left - row.getBoundingClientRect().left - (row.clientWidth - active.offsetWidth) / 2
  }, [location.pathname])

  if (!session?.isAuthenticated || ['/login', '/register', '/forgot-password', '/set-password'].includes(location.pathname)) return null

  const role = session.userProfile.role
  // the same pages as the cards of the role's home, in the same order; the logo leads to that home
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
          <img src="/logo.svg" alt="" />
          <span>MountainHut</span>
        </Link>
        <div className="site-nav-links" ref={linksRef}>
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
          <summary className="account-avatar" aria-label="Open account menu">
            <svg viewBox="0 0 22 22" aria-hidden="true"><circle cx="11" cy="7.5" r="3.75" /><path d="M4 19c1.1-3.4 3.7-5.2 7-5.2s5.9 1.8 7 5.2" /></svg>
          </summary>
          <div className="account-dropdown">
            <div className="account-identity">
              <strong>{session.userProfile.fullName || session.userProfile.email}</strong>
              <span>{role}</span>
            </div>
            <button className="account-signout" type="button" onClick={handleSignOut}>
              Sign out
            </button>
          </div>
        </details>
      </nav>
    </header>
  )
}

export default AccountMenu
