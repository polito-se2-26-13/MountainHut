import { useEffect, useMemo, useState } from 'react'
import { Button, DatePicker, Input, InputNumber, Modal, Radio, Select } from 'antd'
import dayjs from 'dayjs'
import { Navigate } from 'react-router'
import { apiRequest } from '../api/api.js'
import { useAuth } from '../auth/AuthContext.jsx'
import FormMessage from '../components/FormMessage.jsx'
import RequirementsEditor, { requirementsBody } from '../components/RequirementsEditor.jsx'
import { DATE_INPUT_FORMATS, formatDate, formatSlotLabel, formatTimeRange, getSlotEnd, getSlotId, getSlotStart, localDateString, normalizeSlots } from '../utils/slots.js'
import { emailPattern } from '../utils/validation.js'

const staffRoles = new Set(['Employee', 'Warden'])

function isBeforeSlotStart(date, time) {
  return Date.parse(`${date}T${time}`) > Date.now()
}

function isSelectableSlot(slot, date) {
  const hasOpenStatus = slot.status == null || slot.status === 'OPEN'
  return hasOpenStatus && isBeforeSlotStart(date, getSlotStart(slot))
}

// "+393401234567" as people read it, "+39 340 123 4567"; other numbers stay as they were saved
function formatPhone(phone) {
  const parts = /^\+39(\d{3})(\d{3})(\d{3,4})$/.exec(phone || '')
  return parts ? `+39 ${parts[1]} ${parts[2]} ${parts[3]}` : phone
}

// name and email together; the phone only for a text of phone characters, or "hiker1" would match every phone with a 1
function getHikerSearchParams(query) {
  const text = query.trim()
  const params = new URLSearchParams({ name: text, email: text })
  if (/^[+\d\s()-]+$/.test(text) && /\d/.test(text)) params.set('phone', text)
  return params.toString()
}

function validateHiker(mode, selectedHiker, temporary, full) {
  if (mode === 'EXISTING' && !selectedHiker) return 'Search for and select an existing hiker.'
  if (mode === 'TEMPORARY' && !temporary.name.trim()) return 'Enter the hiker’s name.'
  if (mode !== 'FULL_NEW') return ''
  if (!full.firstName.trim() || !full.lastName.trim()) return 'Enter the hiker’s first and last name.'
  if (!emailPattern.test(full.email.trim())) return 'Enter a valid email address.'
  if (!full.phone.trim()) return 'Enter the hiker’s phone number.'
  return ''
}

function validateReservation({
  selectedSlot, date, availability, partySize, remaining, mode, selectedHiker, temporary, full,
}) {
  if (!selectedSlot) return 'Choose a service time.'
  if (!isBeforeSlotStart(date, getSlotStart(selectedSlot))) return 'This service time has already started.'
  if (availability?.status !== 'OPEN') return 'This service time is no longer available.'
  if (!Number.isInteger(Number(partySize)) || Number(partySize) < 1) return 'There must be at least 1 guest.'
  if (Number(partySize) > remaining) return `Only ${remaining} seats remain.`
  return validateHiker(mode, selectedHiker, temporary, full)
}

function createReservationPayload({
  mode, selectedHikerId, selectedHiker, temporary, full, selectedSlot, partySize, requirements,
}) {
  let contactName
  let userInfo
  let contactEmail
  let contactPhone
  let hikerType
  if (mode === 'EXISTING') {
    contactName = getHikerName(selectedHiker)
    userInfo = { id: Number(selectedHikerId) }
    contactEmail = selectedHiker?.email || null
    contactPhone = selectedHiker?.phone || null
    hikerType = 'Present'
  } else if (mode === 'TEMPORARY') {
    contactName = temporary.name.trim()
    userInfo = null
    contactEmail = null
    contactPhone = temporary.phone.trim() || null
    hikerType = 'Temporary'
  } else {
    contactName = `${full.firstName.trim()} ${full.lastName.trim()}`
    userInfo = {
      id: null,
      email: full.email.trim(),
      firstName: full.firstName.trim(),
      lastName: full.lastName.trim(),
      phone: full.phone.trim(),
    }
    contactEmail = full.email.trim()
    contactPhone = full.phone.trim()
    hikerType = 'New'
  }
  return {
    slot_id: Number(getSlotId(selectedSlot)),
    party_size: Number(partySize),
    hiker_type: hikerType,
    user_info: userInfo,
    contact_name: contactName,
    contact_email: contactEmail,
    contact_phone: contactPhone,
    special_requirements: requirementsBody(requirements),
  }
}

function getHikerName(hiker) {
  return `${hiker.firstName} ${hiker.lastName}`
}

function getTimePlaceholder(loading, slotCount) {
  if (loading) return 'Loading times…'
  if (slotCount) return 'Select a service time'
  return 'No future times available'
}

function getPartyLabel(count) {
  if (count === 1) return 'hiker'
  return 'hikers'
}

function getAvailabilityText(loading, availability, remaining) {
  if (loading) return 'Checking seat availability…'
  if (!availability) return 'Waiting for availability'
  const seatLabel = remaining === 1 ? 'seat' : 'seats'
  return `${remaining} ${seatLabel} remaining`
}

function StaffAvailability({ selectedSlot, loading, availability, remaining }) {
  if (!selectedSlot) return null
  // green only when there is room: an open slot can still have no free seats
  const availabilityClass = availability?.status === 'OPEN' && remaining > 0 ? 'staff-availability is-open' : 'staff-availability'
  return <output className={availabilityClass}>{getAvailabilityText(loading, availability, remaining)}</output>
}

function ReservationDetailsPanel({
  date, changeDate, loadingSlots, slots, slotId, setSlotId, partySize, setPartySize, remaining, selectedSlot,
  loadingAvailability, availability, requirements, setRequirements, setConfirmation,
}) {
  // the same object until the date changes: a new one at every render makes the picker drop what is being typed
  const day = useMemo(() => dayjs(date), [date])
  return <section className="slot-panel" aria-labelledby="staff-reservation-details">
    <div className="section-heading">
      <div><span className="section-step">01</span><h2 id="staff-reservation-details">Reservation details</h2></div>
      <p>Only future open times can be selected.</p>
    </div>
    <div className="staff-fields-grid">
      <label className="form-field">
        <span>Date</span>
        <DatePicker className="mh-control" format={DATE_INPUT_FORMATS} value={day} onChange={changeDate} allowClear={false}
          disabledDate={(value) => value.isBefore(dayjs(localDateString()), 'day')} />
      </label>
      <label className="form-field">
        <span>Service time</span>
        <Select
          className="mh-control"
          value={slotId || undefined}
          placeholder={getTimePlaceholder(loadingSlots, slots.length)}
          loading={loadingSlots}
          onChange={(value) => { setSlotId(value); setConfirmation(null) }}
          options={slots.map((slot) => ({ value: String(getSlotId(slot)), label: formatSlotLabel(slot) }))}
        />
      </label>
      <label className="form-field">
        <span>Number of guests</span>
        <InputNumber
          className="mh-control"
          mode="spinner"
          min={1}
          max={remaining || undefined}
          value={partySize}
          onChange={(value) => setPartySize(value ?? '')}
        />
      </label>
      <StaffAvailability selectedSlot={selectedSlot} loading={loadingAvailability} availability={availability} remaining={remaining} />
      <div className="form-field staff-requirements">
        <span>Allergies and diets</span>
        <RequirementsEditor requirements={requirements} onChange={setRequirements} />
      </div>
    </div>
  </section>
}

function HikerIdentificationPanel({
  mode, setMode, query, setQuery, searching, searched, hikers, hikerOptions, selectedHikerId, setSelectedHikerId,
  temporary, setTemporary, full, setFull, handleSubmit, submitting, formError,
}) {
  const [switched, setSwitched] = useState(false)

  // from "no hiker found" to a new account or a guest: what was searched is not typed again
  function startWith(nextMode) {
    const text = query.trim()
    const isEmail = text.includes('@')
    const isPhone = !isEmail && /^\+?[\d\s()-]{6,}$/.test(text)
    if (nextMode === 'FULL_NEW') {
      const [firstName = '', ...rest] = text.split(/\s+/)
      if (isEmail) setFull({ ...full, email: text })
      else if (isPhone) setFull({ ...full, phone: text })
      else setFull({ ...full, firstName, lastName: rest.join(' ') })
    } else if (isPhone) {
      setTemporary({ ...temporary, phone: text })
    } else if (!isEmail) {
      setTemporary({ ...temporary, name: text })
    }
    setMode(nextMode)
    setSwitched(true)
  }

  return <section className={switched ? 'slot-panel hiker-mode-switched' : 'slot-panel'} aria-labelledby="hiker-identification-title">
    <div className="section-heading">
      <div><span className="section-step">02</span><h2 id="hiker-identification-title">Who is it for?</h2></div>
    </div>
    <Radio.Group
      className="hiker-mode-options"
      value={mode}
      onChange={(event) => { setMode(event.target.value); setSelectedHikerId(''); setSwitched(true) }}
    >
      <Radio.Button value="EXISTING">Existing hiker</Radio.Button>
      <Radio.Button value="TEMPORARY">Guest without account</Radio.Button>
      <Radio.Button value="FULL_NEW">New account</Radio.Button>
    </Radio.Group>
    {mode === 'EXISTING' && <ExistingHikerFields
      query={query}
      setQuery={setQuery}
      searching={searching}
      searched={searched}
      hikers={hikers}
      hikerOptions={hikerOptions}
      selectedHikerId={selectedHikerId}
      setSelectedHikerId={setSelectedHikerId}
      startWith={startWith}
    />}
    {mode === 'TEMPORARY' && <TemporaryHikerFields temporary={temporary} setTemporary={setTemporary} />}
    {mode === 'FULL_NEW' && <NewHikerFields full={full} setFull={setFull} />}
    {/* always there, empty without an error, so the button does not move when one appears */}
    <p className="field-error form-error" role="alert">{formError}</p>
    <Button className="submit-button staff-submit" type="primary" htmlType="button" loading={submitting} onClick={handleSubmit}>
      Create reservation
    </Button>
  </section>
}

function ExistingHikerFields({
  query, setQuery, searching, searched, hikers, hikerOptions, selectedHikerId, setSelectedHikerId, startWith,
}) {
  const noMatch = searched && hikers.length === 0 && query.trim().length >= 2
  return <div className="staff-hiker-fields">
    <label className="form-field staff-search-field">
      <span>Find by name, phone or email</span>
      <Input
        className="mh-control"
        value={query}
        onChange={(event) => { setQuery(event.target.value); setSelectedHikerId('') }}
        placeholder="Type at least 2 characters"
      />
    </label>
    {/* one box of fixed height, the results scroll inside it; the last answer stays dimmed while the next search runs */}
    <div className={searching ? 'staff-hiker-results staff-hiker-results-updating' : 'staff-hiker-results'} aria-busy={searching}>
      {hikers.length > 0 && <Radio.Group
        className="staff-hiker-list"
        aria-label="Search results"
        value={selectedHikerId || undefined}
        options={hikerOptions}
        onChange={(event) => setSelectedHikerId(event.target.value)}
      />}
      {noMatch && <p className="staff-results-empty">
        <span>No matching hiker found.</span>
        <Button type="link" onClick={() => startWith('FULL_NEW')}>Create a new account</Button>
        <Button type="link" onClick={() => startWith('TEMPORARY')}>Guest without account</Button>
      </p>}
      {hikers.length === 0 && !noMatch && <p className="staff-results-empty">The hikers found appear here.</p>}
    </div>
  </div>
}

function TemporaryHikerFields({ temporary, setTemporary }) {
  return <div className="staff-hiker-fields">
    <label className="form-field">
      <span>Name <b className="required-mark">*</b></span>
      <Input
        className="mh-control"
        value={temporary.name}
        onChange={(event) => setTemporary({ ...temporary, name: event.target.value })}
        placeholder="Hiker’s name"
      />
    </label>
    <label className="form-field">
      <span>Phone <em className="optional-mark">(optional)</em></span>
      <Input
        className="mh-control"
        value={temporary.phone}
        onChange={(event) => setTemporary({ ...temporary, phone: event.target.value })}
        placeholder="+39 …"
      />
    </label>
    <p className="staff-mode-note">Only a name and a phone, no sign-in.</p>
  </div>
}

function NewHikerFields({ full, setFull }) {
  return <div className="staff-hiker-fields">
    <label className="form-field">
      <span>First name <b className="required-mark">*</b></span>
      <Input className="mh-control" value={full.firstName} placeholder="Hiker’s first name" onChange={(event) => setFull({ ...full, firstName: event.target.value })} />
    </label>
    <label className="form-field">
      <span>Last name <b className="required-mark">*</b></span>
      <Input className="mh-control" value={full.lastName} placeholder="Hiker’s last name" onChange={(event) => setFull({ ...full, lastName: event.target.value })} />
    </label>
    <label className="form-field">
      <span>Email <b className="required-mark">*</b></span>
      <Input className="mh-control" type="email" value={full.email} placeholder="name@example.com" onChange={(event) => setFull({ ...full, email: event.target.value })} />
    </label>
    <label className="form-field">
      <span>Phone <b className="required-mark">*</b></span>
      <Input className="mh-control" value={full.phone} placeholder="+39 …" onChange={(event) => setFull({ ...full, phone: event.target.value })} />
    </label>
    <p className="staff-mode-note">The server will create an account and return a temporary password.</p>
  </div>
}

function StaffReservationPage() {
  const { session } = useAuth()
  const [date, setDate] = useState(localDateString())
  const [slots, setSlots] = useState([])
  const [slotId, setSlotId] = useState('')
  const [availability, setAvailability] = useState(null)
  const [partySize, setPartySize] = useState(2)
  const [requirements, setRequirements] = useState([])
  const [mode, setMode] = useState('EXISTING')
  const [query, setQuery] = useState('')
  const [hikers, setHikers] = useState([])
  const [selectedHikerId, setSelectedHikerId] = useState('')
  const [temporary, setTemporary] = useState({ name: '', phone: '' })
  const [full, setFull] = useState({ firstName: '', lastName: '', email: '', phone: '' })
  const [loadingSlots, setLoadingSlots] = useState(true)
  const [loadingAvailability, setLoadingAvailability] = useState(false)
  const [searching, setSearching] = useState(false)
  // a search answered for the text typed so far, so "no matching hiker" is said only after an answer
  const [searched, setSearched] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [confirmation, setConfirmation] = useState(null)
  const [formError, setFormError] = useState('')
  const [copyError, setCopyError] = useState('')
  const [copyDone, setCopyDone] = useState('')
  const selectedSlot = slots.find((slot) => String(getSlotId(slot)) === String(slotId))
  const remaining = availability?.remaining_seats ?? 0
  const selectedHiker = hikers.find((hiker) => String(hiker.id) === String(selectedHikerId))
  const hikerOptions = useMemo(() => hikers.map((hiker) => ({
    value: String(hiker.id),
    // name, email and phone in three columns, like a list of contacts
    label: <span className="staff-hiker-option">
      <span className="staff-hiker-name">{getHikerName(hiker)}</span>
      <span>{hiker.email}</span>
      <span>{formatPhone(hiker.phone)}</span>
    </span>,
  })), [hikers])

  useEffect(() => {
    if (!session?.isAuthenticated || !staffRoles.has(session.userProfile.role)) return undefined
    let active = true
    queueMicrotask(() => {
      if (!active) return
      setLoadingSlots(true)
      setSlots([])
      setSlotId('')
      setAvailability(null)
    })
    apiRequest(`/slots?date=${encodeURIComponent(date)}`, { headers: { Authorization: `Bearer ${session.token}` } })
      .then((result) => {
        if (active) setSlots(normalizeSlots(result).filter((slot) => isSelectableSlot(slot, date)))
      })
      .catch((error) => { if (active) setFormError(error.message || 'Could not load service times.') })
      .finally(() => { if (active) setLoadingSlots(false) })
    return () => { active = false }
  }, [date, session])

  useEffect(() => {
    if (!selectedSlot || !session?.isAuthenticated) return undefined
    let active = true
    queueMicrotask(() => {
      if (!active) return
      setLoadingAvailability(true)
      setAvailability(null)
    })
    apiRequest(`/slots/${encodeURIComponent(getSlotId(selectedSlot))}/availability`, { headers: { Authorization: `Bearer ${session.token}` } })
      .then((result) => { if (active) setAvailability(result) })
      .catch((error) => { if (active) setFormError(error.message || 'Could not check remaining seats.') })
      .finally(() => { if (active) setLoadingAvailability(false) })
    return () => { active = false }
  }, [selectedSlot, session])

  useEffect(() => {
    if (mode !== 'EXISTING' || query.trim().length < 2 || !session?.isAuthenticated) {
      queueMicrotask(() => { setHikers([]); setSearching(false); setSearched(false) })
      return undefined
    }
    let active = true
    // searching from the first letter, not from the request: "No matching hiker found" does not flash while the user types
    queueMicrotask(() => { if (active) setSearching(true) })
    const timer = setTimeout(() => {
      apiRequest(`/users/find?${getHikerSearchParams(query)}`, { headers: { Authorization: `Bearer ${session.token}` } })
        .then((result) => { if (active) { setHikers(result); setSearched(true) } })
        .catch((error) => { if (active) setFormError(error.message || 'Could not search hikers.') })
        .finally(() => { if (active) setSearching(false) })
    }, 250)
    return () => { active = false; clearTimeout(timer) }
  }, [mode, query, session])

  if (!session?.isAuthenticated || !staffRoles.has(session.userProfile.role)) return <Navigate to="/login" replace />

  // a change in the form clears the error of the last attempt, which stays until then
  const editing = (setter) => (value) => { setFormError(''); setter(value) }

  function changeDate(value) {
    setDate(value ? value.format('YYYY-MM-DD') : localDateString())
    setConfirmation(null)
    setFormError('')
  }

  async function handleSubmit() {
    setFormError('')
    setCopyError('')
    const validationError = validateReservation({
      selectedSlot, date, availability, partySize, remaining, mode, selectedHiker, temporary, full,
    })
    if (validationError) { setFormError(validationError); return }
    setSubmitting(true)
    setConfirmation(null)
    const payload = createReservationPayload({
      mode, selectedHikerId, selectedHiker, temporary, full, selectedSlot, partySize, requirements,
    })
    try {
      const result = await apiRequest('/reservations/for-hiker', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${session.token}` },
        body: JSON.stringify(payload),
      })
      setConfirmation({ ...result, slot: selectedSlot, partySize: Number(partySize) })
      // the seats just taken leave the count shown for this time
      setAvailability(await apiRequest(
        `/slots/${encodeURIComponent(getSlotId(selectedSlot))}/availability`,
        { headers: { Authorization: `Bearer ${session.token}` } },
      ))
    } catch (error) { setFormError(error.message || 'Could not create this reservation.') }
    finally { setSubmitting(false) }
  }

  async function copyGeneratedPassword() {
    setCopyError(''); setCopyDone('')
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard is unavailable.')
      await navigator.clipboard.writeText(confirmation.generated_password)
      setCopyDone('Temporary password copied.')
    } catch { setCopyError('Could not copy the password, write it down instead.') }
  }

  return (
    <main className="page slot-page staff-reservation-page">
      <header className="slot-page-header">
        <div>
          <h1>Reserve for a hiker</h1>
          <p className="form-intro">Book a table for a walk-in guest or someone calling ahead.</p>
        </div>
      </header>

      <div className="staff-reservation-grid">
        <ReservationDetailsPanel
          date={date}
          changeDate={changeDate}
          loadingSlots={loadingSlots}
          slots={slots}
          slotId={slotId}
          setSlotId={editing(setSlotId)}
          partySize={partySize}
          setPartySize={editing(setPartySize)}
          remaining={remaining}
          selectedSlot={selectedSlot}
          loadingAvailability={loadingAvailability}
          availability={availability}
          requirements={requirements}
          setRequirements={editing(setRequirements)}
          setConfirmation={setConfirmation}
        />
        <HikerIdentificationPanel
          mode={mode}
          setMode={editing(setMode)}
          query={query}
          setQuery={editing(setQuery)}
          searching={searching}
          searched={searched}
          hikers={hikers}
          hikerOptions={hikerOptions}
          selectedHikerId={selectedHikerId}
          setSelectedHikerId={editing(setSelectedHikerId)}
          temporary={temporary}
          setTemporary={editing(setTemporary)}
          full={full}
          setFull={editing(setFull)}
          handleSubmit={handleSubmit}
          submitting={submitting}
          formError={formError}
        />
      </div>
      <Modal
        open={Boolean(confirmation)}
        title="Reservation created"
        onCancel={() => setConfirmation(null)}
        footer={<Button type="primary" onClick={() => setConfirmation(null)}>Done</Button>}
      >
        {confirmation && <div className="staff-confirmation">
          <p>Reference <strong>{confirmation.booking_reference}</strong></p>
          <p>
            A table for {confirmation.partySize} {getPartyLabel(confirmation.partySize)} on {formatDate(date)}, {formatTimeRange(getSlotStart(confirmation.slot), getSlotEnd(confirmation.slot))}.
          </p>
          {confirmation.assigned_tables?.length > 0 && <p>
            Tables: <strong>{confirmation.assigned_tables.map((table) => table.table_number).join(', ')}</strong>
          </p>}
          {confirmation.generated_password && <div className="temporary-password">
            <span>Please share this temporary password with the hiker. They must change it on first login.</span>
            <strong>{confirmation.generated_password}</strong>
            <Button onClick={copyGeneratedPassword}>Copy password</Button>
            <FormMessage error={copyError} done={copyDone} />
          </div>}
        </div>}
      </Modal>
    </main>
  )
}

export default StaffReservationPage
