import { useEffect, useMemo, useState } from 'react'
import { DatePicker, InputNumber } from 'antd'
import dayjs from 'dayjs'
import { Link } from 'react-router'
import { apiRequest } from '../api/api.js'
import { useAuth } from '../auth/AuthContext.jsx'
import { DATE_INPUT_FORMATS, formatDate, formatTimeRange, isAtLeast, localDateString, normalizeSlots } from '../utils/slots.js'

const TWO_HOURS_MS = 2 * 60 * 60 * 1000

// how the group is split, without table numbers: hikers do not choose tables (feedback of the sprint 2 demo, MH-96)
function seatingText(layout) {
  if (layout.length === 1) return 'all at one table.'
  return `${layout.map((table) => table.assigned_seats).join(' + ')} seats on ${layout.length} tables.`
}

function AvailabilityPage() {
  const { session } = useAuth()
  const [date, setDate] = useState(localDateString())
  // the same object until the date changes: a new one at every render makes the picker drop what is being typed
  const day = useMemo(() => (date ? dayjs(date) : null), [date])
  const [partySize, setPartySize] = useState(2)
  const [availabilityResult, setAvailabilityResult] = useState(null)
  const [selected, setSelected] = useState(null)
  const requestKey = `${date}:${partySize}`
  const isCurrentResult = availabilityResult?.key === requestKey
  // the last list stays on screen while the next one loads, so the page does not jump at every + or −
  const slots = availabilityResult?.slots ?? []
  const loading = !isCurrentResult
  const error = isCurrentResult ? availabilityResult.error : ''
  const selectedSlot = selected?.key === requestKey ? selected.slot : null
  const bookingPath = session?.isAuthenticated && session.userProfile.role === 'Hiker' ? '/customer/book-table' : '/login'

  useEffect(() => {
    let active = true
    const query = new URLSearchParams({ date, party_size: String(partySize) })
    async function loadAvailability() {
      try {
        const response = await apiRequest(`/slots/availability?${query.toString()}`)
        const availabilityList = normalizeSlots(response)
        const available = availabilityList
          .filter((slot) => slot.is_available && isAtLeast(slot.date, slot.start_time, TWO_HOURS_MS))
          .sort((a, b) => a.start_time.localeCompare(b.start_time))
        if (active) setAvailabilityResult({ key: requestKey, slots: available, error: '' })
      } catch (requestError) {
        if (active) setAvailabilityResult({
          key: requestKey,
          slots: [],
          error: requestError.message || 'Service times could not be loaded. Please try again.',
        })
      }
    }
    void loadAvailability()
    return () => { active = false }
  }, [date, partySize, requestKey])

  let slotContent
  if (slots.length) {
    slotContent = (
      <ul className={`availability-slot-list${loading ? ' availability-updating' : ''}`} aria-busy={loading}>
        {slots.map((slot) => {
          const active = selectedSlot && slot.slot_id === selectedSlot.slot_id
          return <li key={slot.slot_id}>
            <button className={`availability-slot${active ? ' selected' : ''}`} type="button" disabled={loading}
              aria-pressed={Boolean(active)} onClick={() => setSelected({ key: requestKey, slot })}>
              <span><strong>{formatTimeRange(slot.start_time, slot.end_time)}</strong>{slot.meal_type && <small>{slot.meal_type}</small>}</span>
              <span className="availability-slot-seats">{slot.remaining_seats} seats left <span aria-hidden="true">→</span></span>
            </button>
          </li>
        })}
      </ul>
    )
  } else if (!availabilityResult) {
    // only before the first answer, when there is nothing to keep on screen
    slotContent = <output className="availability-empty">Loading available times…</output>
  } else {
    // like the list, the last answer stays, dimmed, while the next one loads: a "Loading" line in its place
    // changed the height at every + or −; the date is the one of that answer
    const answeredDate = availabilityResult.key.split(':')[0]
    slotContent = <output className={`availability-empty${loading ? ' availability-updating' : ''}`} aria-busy={loading}>
      No available service times for {formatDate(answeredDate)}. Choose another date or group size.
    </output>
  }

  return (
    <main className="page availability-page">
      <header className="booking-header">
        <div>
          {/* with an account the top bar leads home; a visitor without one has no bar, so the link is the way back */}
          {!session?.isAuthenticated && <Link className="back-link" to="/">← Back</Link>}
          <h1>Check availability</h1>
          {/* the note stays up here: at the bottom it moved every time the list of times changed */}
          <p className="form-intro">See which times still have room for your group. Seats are held only once you book.</p>
        </div>
      </header>

      <section className="availability-search booking-panel" aria-labelledby="availability-slots-title">
        <div className="booking-panel-heading">
          <div><h2 id="availability-slots-title">Free times</h2></div>
        </div>
        <div className="booking-fields availability-fields availability-filter-fields">
          <label className="form-field">
            <span>Date</span>
            <DatePicker className="mh-control" format={DATE_INPUT_FORMATS} value={day}
              disabledDate={(value) => value.isBefore(dayjs(localDateString()), 'day')}
              onChange={(value) => setDate(value?.format('YYYY-MM-DD') || localDateString())} allowClear={false} />
          </label>
          <label className="form-field">
            <span>Number of guests</span>
            <InputNumber className="mh-control" mode="spinner" min={1} step={1} value={partySize} onChange={(value) => setPartySize(value ?? 1)} />
          </label>
        </div>
        {error && <p className="field-error availability-error" role="alert">{error}</p>}
        {slotContent}
      </section>

      {selectedSlot && <section className="availability-result" aria-live="polite">
        <span className="availability-result-icon" aria-hidden="true">✓</span>
        <div className="availability-result-content">
          <h2>Room for your group</h2>
          <p>{formatTimeRange(selectedSlot.start_time, selectedSlot.end_time)} for {partySize} {partySize === 1 ? 'guest' : 'guests'}, {selectedSlot.remaining_seats} seats still free.</p>
          {selectedSlot.layout?.length > 0 && <p className="layout-summary"><strong>Seating:</strong> {seatingText(selectedSlot.layout)}</p>}
          <Link className="submit-button availability-book" to={bookingPath} state={{ availabilitySearch: {
            date, partySize, slotId: selectedSlot.slot_id,
          } }}>{bookingPath === '/login' ? 'Sign in to book' : 'Book now'} <span aria-hidden="true">→</span></Link>
        </div>
      </section>}
    </main>
  )
}

export default AvailabilityPage
