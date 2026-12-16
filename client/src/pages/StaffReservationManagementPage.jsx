import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Button, DatePicker, Input, InputNumber, Modal, Select } from 'antd'
import dayjs from 'dayjs'
import { Navigate } from 'react-router'
import { apiRequest } from '../api/api.js'
import { useAuth } from '../auth/AuthContext.jsx'
import RequirementsEditor, { requirementsBody, withIds } from '../components/RequirementsEditor.jsx'
import { useToast } from '../components/ToastProvider.jsx'
import { DATE_INPUT_FORMATS, formatDate, formatTimeRange } from '../utils/slots.js'

const staffRoles = new Set(['Employee', 'Warden'])
const authHeaders = token => ({ Authorization: `Bearer ${token}` })
const defaultFilters = { date: '', name: '', reference: '', party_size: null, status: 'CONFIRMED' }
function searchBody({ date, name, reference, party_size }) {
  return {
    contactName: name.trim() || undefined,
    bookingReference: reference.trim() || undefined,
    dateMin: date ? `${date}T00:00:00` : undefined,
    dateMax: date ? `${date}T23:59:59` : undefined,
    partySizeMin: party_size ?? undefined,
    partySizeMax: party_size ?? undefined,
  }
}

function StaffReservationManagementPage() {
  const { session } = useAuth()
  const notify = useToast()
  const [filters, setFilters] = useState(defaultFilters)
  const [reservations, setReservations] = useState([])
  const [searched, setSearched] = useState(false)
  const [searching, setSearching] = useState(false)
  const [error, setError] = useState('')
  const [target, setTarget] = useState(null)
  const [form, setForm] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState('')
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
      setReservations(criteria.status ? result.filter(item => item.status === criteria.status) : result)
    } catch (requestError) {
      if (id === requestId.current) { setError(requestError.message); setReservations([]) }
    } finally { if (id === requestId.current) setSearching(false) }
  }, [token])

  useEffect(() => {
    if (!isStaff) return undefined
    void loadReservations(defaultFilters)
    return () => { requestId.current += 1 }
  }, [isStaff, loadReservations])

  if (!isStaff) return <Navigate to="/login" replace />

  function setFilter(key, value) { setFilters(current => ({ ...current, [key]: value })) }
  function search(event) {
    event.preventDefault()
    void loadReservations(filters)
  }

  function openEditor(reservation) {
    setTarget(reservation)
    setForm({
      party_size: reservation.partySize,
      requirements: withIds(reservation.specialRequirements),
    })
    setFormError('')
  }

  function updateForm(changes) { setForm(current => ({ ...current, ...changes })); setFormError('') }
  async function submitChange(event) {
    event.preventDefault()
    if (!target || !form || submitting) return
    if (!Number.isInteger(Number(form.party_size)) || Number(form.party_size) < 1) { setFormError('There must be at least 1 guest.'); return }
    setSubmitting(true); setFormError('')
    try {
      const reference = target.bookingReference
      const updated = await apiRequest(`/reservations/reference/${encodeURIComponent(reference)}/staff-change`, {
        method: 'PUT', headers: { ...authHeaders(session.token), 'Content-Type': 'application/json' },
        body: JSON.stringify({
          slot_id: target.slot.slotId,
          party_size: Number(form.party_size),
          special_requirements: requirementsBody(form.requirements),
        }),
      })
      setReservations(list => list.map(item => item.bookingReference === reference ? updated : item))
      setTarget(null); setForm(null)
      notify('Reservation updated.', 'success')
    } catch (requestError) { setFormError(requestError.message || 'Reservation could not be updated.') }
    finally { setSubmitting(false) }
  }

  return <main className="page slot-page staff-manage-page">
    <header className="slot-page-header"><div><h1>Reservation management</h1><p className="form-intro">Find a booking and update the party size or dietary requirements.</p></div></header>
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
    {searched && !searching && !error && reservations.length === 0 && <p className="reservation-history-empty">No reservations match these filters.</p>}
    <section className="staff-management-results" aria-live="polite" aria-busy={searching}>
      {reservations.map(item => {
        const { assignedTables, specialRequirements, slot, partySize } = item
        return <article className="staff-management-card slot-panel" key={item.id}>
          <div className="staff-management-main"><div className="staff-reservation-meta"><span className="staff-reference">{item.bookingReference}</span><span className="occupancy-status">{item.status}</span></div>
            <h2>{item.contactName}</h2>
            <p>{formatDate(slot.date)} · {formatTimeRange(slot.startTime, slot.endTime)} · {partySize} {partySize === 1 ? 'guest' : 'guests'}</p>
            <p className="staff-assigned-tables">Tables: {assignedTables.length ? assignedTables.map(t => `${t.table_number} (${t.assigned_seats} seats)`).join(', ') : 'Not assigned'}</p>
            {specialRequirements.length > 0 && <div className="staff-requirement-badges">{specialRequirements.map((req, i) => <span className={req.has_allergy ? 'staff-requirement-badge is-allergy' : 'staff-requirement-badge'} key={`${req.description}-${i}`}>{req.has_allergy ? '⚠ Allergy · ' : 'Diet · '}{req.description}</span>)}</div>}
          </div>
          {item.status === 'CONFIRMED' && <Button onClick={() => openEditor(item)}>Modify reservation</Button>}
        </article>
      })}
    </section>

    <Modal title={target ? `Modify reservation · ${target.bookingReference}` : 'Modify reservation'} open={Boolean(target)} onCancel={() => !submitting && setTarget(null)} footer={null} destroyOnHidden width={720}>
      {form && <form className="staff-edit-form" onSubmit={submitChange}>
        <label className="form-field"><span>Number of guests</span><InputNumber className="mh-control" min={1} value={form.party_size} onChange={value => updateForm({ party_size: value ?? '' })} /></label>
        <section className="staff-edit-requirements"><h3>Allergies and dietary requirements</h3><RequirementsEditor requirements={form.requirements} onChange={value => updateForm({ requirements: value })} /></section>
        <section className="staff-edit-tables">
          <h3>Table arrangement</h3>
          <p className="staff-mode-note">Tables are assigned automatically when you save.</p>
        </section>
        <p className="field-error" role="alert">{formError}</p>
        <div className="staff-edit-actions"><Button htmlType="button" onClick={() => setTarget(null)} disabled={submitting}>Cancel</Button><Button type="primary" htmlType="submit" loading={submitting}>Save changes</Button></div>
      </form>}
    </Modal>
  </main>
}

export default StaffReservationManagementPage
