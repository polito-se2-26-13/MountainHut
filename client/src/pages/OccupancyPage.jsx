import { useEffect, useMemo, useState } from 'react'
import { Button, DatePicker } from 'antd'
import dayjs from 'dayjs'
import { Navigate } from 'react-router'
import { apiRequest } from '../api/api.js'
import { useAuth } from '../auth/AuthContext.jsx'
import { DATE_INPUT_FORMATS, formatDate, formatTimeRange, localDateString } from '../utils/slots.js'

const staffRoles = new Set(['Employee', 'Warden'])

function seatWord(count) {
  return count === 1 ? 'seat' : 'seats'
}

function OccupancyPage() {
  const { session } = useAuth()
  const [date, setDate] = useState(localDateString())
  const day = useMemo(() => (date ? dayjs(date) : null), [date])
  const [occupancy, setOccupancy] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (!session?.isAuthenticated || !staffRoles.has(session.userProfile.role)) return undefined
    let active = true
    queueMicrotask(() => {
      if (active) setLoading(true)
    })

    apiRequest(`/slots/occupancy?date=${encodeURIComponent(date)}`, {
      headers: { Authorization: `Bearer ${session.token}` },
    }).then((slots) => {
      if (active) {
        setOccupancy(Array.isArray(slots) ? slots : [])
        setError('')
      }
    }).catch((requestError) => {
      if (active) {
        setOccupancy(null)
        setError(requestError.message || 'Occupancy could not be loaded.')
      }
    }).finally(() => {
      if (active) setLoading(false)
    })

    return () => { active = false }
  }, [date, reloadKey, session])

  if (!session?.isAuthenticated || !staffRoles.has(session.userProfile.role)) {
    return <Navigate to="/login" replace />
  }

  const slots = occupancy || []
  // a dash until the numbers of the chosen day have arrived, never a 0 that is not true
  const total = (count) => (occupancy ? count : '–')
  const totals = slots.reduce((result, slot) => ({
    capacity: result.capacity + slot.total_capacity,
    reserved: result.reserved + slot.reserved_seats,
    remaining: result.remaining + slot.remaining_seats,
  }), { capacity: 0, reserved: 0, remaining: 0 })

  return (
    <main className="page slot-page occupancy-page">
      <header className="slot-page-header">
        <div>
          <h1>Occupancy</h1>
          <p className="form-intro">Monitor booked and remaining seats across the service times.</p>
        </div>
      </header>

      <section className="occupancy-toolbar slot-panel" aria-label="Occupancy filters">
        <label className="form-field">
          <span>Date</span>
          <DatePicker
            className="mh-control"
            format={DATE_INPUT_FORMATS}
            value={day}
            onChange={(value) => setDate(value?.format('YYYY-MM-DD') || localDateString())}
            allowClear={false}
          />
        </label>
        <div className="occupancy-actions">
          {/* always there, empty without an error, so nothing below moves when one appears */}
          <p className="field-error form-error occupancy-error" role="alert">{error}</p>
          <Button htmlType="button" onClick={() => setReloadKey((key) => key + 1)} loading={loading}>
            Refresh
          </Button>
        </div>
      </section>

      <section className="occupancy-summary" aria-label="Daily occupancy totals" aria-busy={loading}>
        <div>
          <span>Total capacity</span>
          <strong>{total(totals.capacity)}</strong>
          <small>{seatWord(totals.capacity)}</small>
        </div>
        <div>
          <span>Booked</span>
          <strong>{total(totals.reserved)}</strong>
          <small>{seatWord(totals.reserved)}</small>
        </div>
        <div>
          <span>Remaining</span>
          <strong>{total(totals.remaining)}</strong>
          <small>{seatWord(totals.remaining)}</small>
        </div>
      </section>

      {loading && !occupancy && <output className="occupancy-empty">Loading occupancy…</output>}
      {!loading && occupancy && slots.length === 0 && (
        <output className="occupancy-empty">No service times are configured for {formatDate(date)}.</output>
      )}

      {slots.length > 0 && (
        <section className="occupancy-list" aria-label={`Occupancy for ${formatDate(date)}`}>
          {slots.map((slot) => (
            <article className="occupancy-slot slot-panel" key={slot.slot_id}>
              <header className="occupancy-slot-header">
                <div>
                  <h2>{formatTimeRange(slot.start_time, slot.end_time)}</h2>
                  {slot.meal_type && <p>{slot.meal_type}</p>}
                </div>
                <span className={`occupancy-status${slot.status === 'OPEN' ? ' is-open' : ''}`}>
                  {slot.status}
                </span>
              </header>

              <div className="occupancy-numbers">
                <div><span>Capacity</span><strong>{slot.total_capacity}</strong></div>
                <div><span>Booked</span><strong>{slot.reserved_seats}</strong></div>
                <div><span>Remaining</span><strong>{slot.remaining_seats}</strong></div>
              </div>

              {/* the numbers are written just above, so screen readers skip the bar */}
              <div className="occupancy-progress" aria-hidden="true">
                <span
                  style={{ width: `${slot.total_capacity ? (slot.reserved_seats / slot.total_capacity) * 100 : 0}%` }}
                />
              </div>

              <div className="occupancy-table-wrap">
                <table className="occupancy-table">
                  <thead>
                    <tr>
                      <th>Table</th>
                      <th>Area</th>
                      <th>Capacity</th>
                      <th>Booked</th>
                      <th>Free</th>
                    </tr>
                  </thead>
                  <tbody>
                    {/* T2 before T10, as on Times & tables */}
                    {[...slot.tables].sort((a, b) => a.table_number.localeCompare(b.table_number, undefined, { numeric: true })).map((table) => (
                      <tr key={table.table_number}>
                        <td><strong>{table.table_number}</strong></td>
                        <td>{table.location || '—'}</td>
                        <td>{table.capacity}</td>
                        <td>{table.occupied_seats}</td>
                        <td><strong>{table.free_seats}</strong></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </article>
          ))}
        </section>
      )}
    </main>
  )
}

export default OccupancyPage
