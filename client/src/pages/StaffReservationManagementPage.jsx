import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Button, DatePicker, Input, InputNumber, Select } from 'antd'
import dayjs from 'dayjs'
import { Navigate } from 'react-router'
import { apiRequest } from '../api/api.js'
import { useAuth } from '../auth/AuthContext.jsx'
import ChangeBookingModal from '../components/ChangeBookingModal.jsx'
import { DATE_INPUT_FORMATS, formatDate, isAtLeast, localDateString } from '../utils/slots.js'

const staffRoles = new Set(['Employee', 'Warden'])
const authHeaders = token => ({ Authorization: `Bearer ${token}` })
const defaultFilters = { date: '', name: '', reference: '', party_size: null, status: 'CONFIRMED' }
// without a date the bookings from today on: the older ones can no longer be changed, and there are hundreds of them
function searchBody({ date, name, reference, party_size }) {
  return {
    contactName: name.trim() || undefined,
    bookingReference: reference.trim() || undefined,
    dateMin: `${date || localDateString()}T00:00:00`,
    dateMax: date ? `${date}T23:59:59` : undefined,
    partySizeMin: party_size ?? undefined,
    partySizeMax: party_size ?? undefined,
  }
}

// a result of the search with the fields of the hiker's history, which the change window reads
function toBooking(item) {
  const { slot } = item
  return {
    id: item.id,
    booking_reference: item.bookingReference,
    status: item.status,
    date: slot.date,
    start_time: slot.startTime,
    end_time: slot.endTime,
    slot_id: slot.slotId,
    party_size: item.partySize,
    special_requirements: item.specialRequirements,
    contact_name: item.contactName,
    contact_email: item.contactEmail,
    contact_phone: item.contactPhone,
    tables: item.assignedTables,
  }
}

// CANCELLED becomes Cancelled and NO_SHOW No show
function statusLabel(status) {
  return (status[0] + status.slice(1).toLowerCase()).replace('_', ' ')
}

// T2 and T13, or T1, T2 and T3
const tableList = new Intl.ListFormat('en-GB')

// the next meal first
function soonestFirst(a, b) {
  return `${a.date} ${a.start_time}`.localeCompare(`${b.date} ${b.start_time}`)
}

function StaffReservationManagementPage() {
  const { session } = useAuth()
  const [filters, setFilters] = useState(defaultFilters)
  const [reservations, setReservations] = useState([])
  const [searched, setSearched] = useState(false)
  const [searching, setSearching] = useState(false)
  const [error, setError] = useState('')
  const [target, setTarget] = useState(null)
  const [modalOpen, setModalOpen] = useState(false)
  const day = useMemo(() => filters.date ? dayjs(filters.date) : null, [filters.date])
  const requestId = useRef(0)
  const token = session?.token
  const isStaff = session?.isAuthenticated && staffRoles.has(session.userProfile.role)
  const loadReservations = useCallback(async (criteria) => {
    const id = ++requestId.current
    setSearching(true); setError(''); setSearched(true)
    try {
      const result = await apiRequest('/reservations/search', {
        method: 'POST', headers: { ...authHeaders(token), 'Content-Type': 'application/json' }, body: JSON.stringify(searchBody(criteria)),
      })
      if (id !== requestId.current) return
      // SearchFilter has no status field, so filter the returned bookings here.
      const found = criteria.status ? result.filter(item => item.status === criteria.status) : result
      setReservations(found.map(toBooking).sort(soonestFirst))
    } catch (requestError) {
      if (id === requestId.current) { setError(requestError.message); setReservations([]) }
    } finally { if (id === requestId.current) setSearching(false) }
  }, [token])

  useEffect(() => {
    if (!isStaff) return undefined
    // after the render, as the other pages start their first load
    queueMicrotask(() => { void loadReservations(defaultFilters) })
    return () => { requestId.current += 1 }
  }, [isStaff, loadReservations])

  if (!isStaff) return <Navigate to="/login" replace />

  function setFilter(key, value) { setFilters(current => ({ ...current, [key]: value })) }
  function search(event) {
    event.preventDefault()
    void loadReservations(filters)
  }

  function changeSaved(updated) {
    const booking = { ...toBooking(updated), done: 'Booking updated. A confirmation email is on its way to the hiker.' }
    // the confirmation goes on the card that changed, and only there
    setReservations(list => list.map(item => item.id === booking.id ? booking : { ...item, done: '' }).sort(soonestFirst))
    setModalOpen(false)
  }

  return <main className="page slot-page">
    <header className="slot-page-header"><div><h1>Manage reservations</h1><p className="form-intro">Find a booking and change its day, time, guests or allergies until the meal starts.</p></div></header>
    <form className="slot-panel staff-reservation-search" onSubmit={search}>
      <div className="staff-search-grid">
        <label className="form-field"><span>Date</span><DatePicker className="mh-control" format={DATE_INPUT_FORMATS} value={day} onChange={value => setFilter('date', value?.format('YYYY-MM-DD') || '')} /></label>
        <label className="form-field"><span>Hiker name</span><Input className="mh-control" value={filters.name} onChange={event => setFilter('name', event.target.value)} placeholder="Name" /></label>
        <label className="form-field"><span>Reference</span><Input className="mh-control" value={filters.reference} onChange={event => setFilter('reference', event.target.value)} placeholder="Booking reference" /></label>
        <label className="form-field"><span>Party size</span><InputNumber className="mh-control" min={1} value={filters.party_size} onChange={value => setFilter('party_size', value)} /></label>
        <label className="form-field"><span>Status</span><Select className="mh-control" value={filters.status} onChange={value => setFilter('status', value)} options={[{ value: 'CONFIRMED', label: 'Confirmed' }, { value: 'CANCELLED', label: 'Cancelled' }, { value: '', label: 'All statuses' }]} /></label>
      </div>
      <div className="staff-search-actions"><p className="field-error" role="alert">{error}</p><Button type="primary" htmlType="submit" loading={searching}>Search reservations</Button></div>
    </form>
    {searching && reservations.length === 0 && <p className="late-note">Loading the bookings…</p>}
    {searched && !searching && !error && reservations.length === 0 && <p className="reservation-history-empty">No reservations match these filters.</p>}
    {/* the list of the last search fades until the new one arrives; the bookings of each day under its date, the hiker's card with the time in place of the day */}
    <section className={`staff-management-results${searching ? ' availability-updating' : ''}`} aria-busy={searching}>
      {Object.entries(Object.groupBy(reservations, booking => booking.date)).map(([date, bookings]) => <Fragment key={date}>
        <h2>{formatDate(date)}</h2>
        <ul className="reservation-history-list staff-booking-list">
          {bookings.map(booking => {
            const { party_size: partySize, special_requirements: requirements, tables } = booking
            // as in the hiker's history, once the meal has started nothing can be changed
            const canChange = booking.status === 'CONFIRMED' && isAtLeast(booking.date, booking.start_time, 0)
            return <li key={booking.id}>
              <div className="reservation-day"><b>{booking.start_time.slice(0, 5)}</b><span>to {booking.end_time.slice(0, 5)}</span></div>
              <div className="reservation-card-details">
                <strong>{booking.contact_name}</strong>
                <span>{partySize} guest{partySize === 1 ? '' : 's'}{tables.length > 0 && `, ${tables.length === 1 ? 'table' : 'tables'} ${tableList.format(tables.map(table => table.table_number))}`}</span>
                {requirements.length > 0 && <span className="staff-booking-needs">{requirements.map((requirement, index) => <Fragment key={index}>
                  {index > 0 && ', '}
                  {requirement.has_allergy ? <b><span aria-hidden="true">⚠️ </span><span className="sr-only">Allergy: </span>{requirement.description}</b> : requirement.description}
                </Fragment>)}</span>}
                <small>{booking.booking_reference}</small>
                {booking.done && <span className="form-done" role="alert">{booking.done}</span>}
              </div>
              <div className="booking-change-action">
                {canChange
                  ? <Button onClick={() => { setTarget(booking); setModalOpen(true) }}>Modify booking</Button>
                  : <span className="staff-booking-closed">{booking.status === 'CONFIRMED' ? 'Meal started' : statusLabel(booking.status)}</span>}
              </div>
            </li>
          })}
        </ul>
      </Fragment>)}
    </section>

    {target && <ChangeBookingModal booking={target} open={modalOpen} token={token} action="staff-change" windowMs={0}
      timeRule="that has not started yet" onClose={() => setModalOpen(false)} afterClose={() => setTarget(null)} onSaved={changeSaved} />}
  </main>
}

export default StaffReservationManagementPage
