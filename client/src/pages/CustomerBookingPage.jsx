import { useEffect, useMemo, useState } from 'react'
import { Button, Checkbox, DatePicker, Form, Input, InputNumber, Select } from 'antd'
import dayjs from 'dayjs'
import { Navigate, useLocation } from 'react-router'
import { apiRequest } from '../api/api.js'
import { useAuth } from '../auth/AuthContext.jsx'
import DishDetailModal from '../components/DishDetailModal.jsx'
import RequirementsEditor, { requirementsBody } from '../components/RequirementsEditor.jsx'
import { DATE_INPUT_FORMATS, formatDate, formatSlotLabel, formatTimeRange, getSlotEnd, getSlotId, getSlotStart, isAtLeast, localDateString, normalizeSlots } from '../utils/slots.js'
import { emailPattern } from '../utils/validation.js'

const TWO_HOURS_MS = 2 * 60 * 60 * 1000

function initialSlotId(availabilitySearch) {
  if (availabilitySearch?.slotId == null) return ''
  return String(availabilitySearch.slotId)
}

function findSelectedSlot(slotOptions, slotOptionsDate, slotDate, slotId) {
  if (slotOptionsDate !== slotDate) return undefined
  return slotOptions.find((slot) => String(getSlotId(slot)) === String(slotId))
}

function menuReference(slot, fixed) {
  const values = fixed
    ? [slot.fixedMenu, slot.fixed_menu, slot.fixedMenuId, slot.fixed_menu_id]
    : [slot.alacarteMenu, slot.aLaCarteMenu, slot.alacarte_menu, slot.alacarteMenuId, slot.aLaCarteMenuId, slot.alacarte_menu_id]
  const reference = values.find((value) => value != null)
  return typeof reference === 'object' ? reference.id : reference
}

function menuDishId(dish) {
  return Number(typeof dish === 'object' ? dish.id ?? dish.dishId : dish)
}

function menuDishes(menu, dishesById) {
  return (menu?.dishes || []).map((dish) => dishesById[String(menuDishId(dish))] || (typeof dish === 'object' ? dish : null)).filter(Boolean)
}

function getServiceTimePlaceholder(isLoadingSlots, slotCount) {
  if (isLoadingSlots) return 'Loading service times…'
  if (slotCount > 0) return 'Select a time'
  return 'No bookable times for this date'
}

function getContactEmailError(email) {
  const normalizedEmail = email.trim()
  if (!normalizedEmail) return 'Contact email is required.'
  return emailPattern.test(normalizedEmail) ? '' : 'Enter a valid email address.'
}

function getPartySizeError(partySize, availability, remainingSeats) {
  const guestCount = Number(partySize)
  if (!Number.isInteger(guestCount) || guestCount < 1) return 'There must be at least 1 guest.'
  if (availability && guestCount > remainingSeats) return `Only ${remainingSeats} ${seatWord(remainingSeats)} remain for this time.`
  return ''
}

function getBookingValidationError({
  selectedSlot,
  selectedTimeStillValid,
  availability,
  isSlotOpen,
  isCheckingAvailability,
  partySizeError,
  contactNameError,
  contactEmailError,
  userId,
}) {
  if (!selectedSlot) return 'Choose a service time before continuing.'
  if (!selectedTimeStillValid) return 'Bookings must be made at least 2 hours before the service time.'
  if (!availability || !isSlotOpen || isCheckingAvailability) return 'This service time is not currently available.'
  if (partySizeError || contactNameError || contactEmailError) {
    return partySizeError || contactNameError || contactEmailError
  }
  if (!Number.isInteger(userId) || userId < 1) {
    return 'Your account is missing a valid user ID. Please sign in again.'
  }
  return ''
}

function guestWord(count) {
  return count === 1 ? 'guest' : 'guests'
}

function seatWord(count) {
  return count === 1 ? 'seat' : 'seats'
}

function BookingConfirmation({ bookingSuccessData }) {
  if (!bookingSuccessData) return null

  return (
    // role status, not output: output may hold only text, and the whole box has to be announced (Sonar S6819 accepted)
    <section className="booking-confirmation" role="status" aria-labelledby="booking-confirmation-title">
      <div className="confirmation-icon" aria-hidden="true">✓</div>
      <div className="confirmation-content">
        <h2 id="booking-confirmation-title">Your table is reserved</h2>
        <p>Reference <strong>{bookingSuccessData.booking_reference}</strong></p>
        <p>A table for {bookingSuccessData.bookedPartySize} {guestWord(bookingSuccessData.bookedPartySize)} on {formatDate(bookingSuccessData.bookingDate)}, {formatTimeRange(bookingSuccessData.bookingTime, bookingSuccessData.bookingEndTime)}.</p>
      </div>
    </section>
  )
}

// always one box of the same height under the day and time, whatever it says, so the panels below do not move
function AvailabilityFeedback(props) {
  return <div className="availability-feedback"><AvailabilityMessage {...props} /></div>
}

function AvailabilityMessage({ isLoadingSlots, slotOptions, isCheckingAvailability, availability, isSlotOpen, remainingSeats }) {
  if (isLoadingSlots) {
    return <output className="availability-hint">Finding service times for your selected date…</output>
  }
  if (slotOptions.length === 0) {
    return <p className="availability-hint">Only times at least 2 hours from now can be booked.</p>
  }
  if (isCheckingAvailability) {
    return <output className="availability-hint">Checking remaining seats…</output>
  }
  if (!availability) return <p className="availability-hint">Choose a service time to see the free seats.</p>

  const isAvailable = isSlotOpen && remainingSeats > 0
  const statusText = isAvailable ? 'Time available' : 'This time is not available'

  return (
    <div className={`availability-card${isAvailable ? '' : ' unavailable'}`}>
      <span className="availability-dot" aria-hidden="true" />
      <output>
        <strong>{statusText}</strong>
        <span>{remainingSeats} {seatWord(remainingSeats)} remaining</span>
      </output>
    </div>
  )
}

function CustomerBookingPage() {
  const { session } = useAuth()
  const location = useLocation()
  const availabilitySearch = location.state?.availabilitySearch
  const [slotDate, setSlotDate] = useState(availabilitySearch?.date || localDateString())
  // the same object until the date changes: a new one at every render makes the picker drop what is being typed
  const slotDay = useMemo(() => (slotDate ? dayjs(slotDate) : null), [slotDate])
  const [slotOptions, setSlotOptions] = useState([])
  const [slotOptionsDate, setSlotOptionsDate] = useState('')
  const [slotId, setSlotId] = useState(() => initialSlotId(availabilitySearch))
  const [availability, setAvailability] = useState(null)
  const [menuPreview, setMenuPreview] = useState({ slotId: '', hasMenus: false, menusById: {}, dishesById: {}, failed: false })
  const [selectedDish, setSelectedDish] = useState(null)
  const [dishContext, setDishContext] = useState('ALACARTE')
  const [partySize, setPartySize] = useState(availabilitySearch?.partySize ?? 2)
  const [contactName, setContactName] = useState(session?.userProfile?.fullName || '')
  const accountEmail = session?.userProfile?.email || ''
  const [useAlternativeEmail, setUseAlternativeEmail] = useState(false)
  const [alternativeEmail, setAlternativeEmail] = useState('')
  const contactEmail = useAlternativeEmail ? alternativeEmail : accountEmail
  const [contactPhone, setContactPhone] = useState('')
  const [specialRequirements, setSpecialRequirements] = useState([])
  const [isLoadingSlots, setIsLoadingSlots] = useState(true)
  const [isCheckingAvailability, setIsCheckingAvailability] = useState(() => Boolean(initialSlotId(availabilitySearch)))
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [bookingSuccessData, setBookingSuccessData] = useState(null)
  const [touched, setTouched] = useState({})
  const [formError, setFormError] = useState('')
  const selectedSlot = findSelectedSlot(slotOptions, slotOptionsDate, slotDate, slotId)
  const selectedSlotId = selectedSlot ? String(getSlotId(selectedSlot)) : ''

  useEffect(() => {
    if (!session?.isAuthenticated || session.userProfile.role !== 'Hiker') return undefined
    let active = true
    apiRequest(`/slots?date=${encodeURIComponent(slotDate)}`, {
      headers: { Authorization: `Bearer ${session.token}` },
    })
      .then((response) => {
        const upcomingSlots = normalizeSlots(response)
          .filter((slot) => isAtLeast(slotDate, getSlotStart(slot), TWO_HOURS_MS))
          .sort((a, b) => getSlotStart(a).localeCompare(getSlotStart(b)))
        if (active) {
          setSlotOptions(upcomingSlots)
          setSlotOptionsDate(slotDate)
        }
        return upcomingSlots
      })
      .catch((error) => {
        if (active) setFormError(error.message || 'Could not load service times for this date.')
        return []
      })
      .finally(() => {
        if (active) setIsLoadingSlots(false)
      })
    return () => { active = false }
  }, [slotDate, session])

  useEffect(() => {
    if (!selectedSlot) return undefined
    let active = true
    async function loadMenuPreview() {
      try {
        const ids = [...new Set([menuReference(selectedSlot, true), menuReference(selectedSlot, false)]
          .filter((id) => id != null).map(Number))]
        if (ids.length === 0) {
          if (active) setMenuPreview({ slotId: selectedSlotId, hasMenus: false, menusById: {}, dishesById: {}, failed: false })
          return
        }
        const headers = { Authorization: `Bearer ${session.token}` }
        const menus = await Promise.all(ids.map(async (id) => {
          try { return await apiRequest(`/menus/${encodeURIComponent(id)}`, { headers }) }
          catch { return { id, unavailable: true } }
        }))
        const dishIds = [...new Set(menus.flatMap((menu) => (menu.dishes || []).map(menuDishId)).filter(Number.isFinite))]
        let dishes = []
        if (dishIds.length) {
          const response = await apiRequest('/menus/dishes/search', {
            method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' }, body: JSON.stringify(dishIds),
          })
          dishes = Array.isArray(response) ? response : response?.dishes || response?.items || []
        }
        if (active) setMenuPreview({
          slotId: selectedSlotId,
          hasMenus: true,
          menusById: Object.fromEntries(menus.map((menu) => [String(menu.id), menu])),
          dishesById: Object.fromEntries(dishes.map((dish) => [String(dish.id), dish])),
          failed: menus.every((menu) => menu.unavailable),
        })
      } catch {
        // Menu availability is informational and must never disable the booking form.
        if (active) setMenuPreview({ slotId: selectedSlotId, hasMenus: true, menusById: {}, dishesById: {}, failed: true })
      }
    }
    void loadMenuPreview()
    return () => { active = false }
  }, [selectedSlot, selectedSlotId, session?.token])

  useEffect(() => {
    // after sign out the session is gone and the page is leaving, so nothing to ask
    if (!selectedSlot || !session?.isAuthenticated) return undefined
    let active = true
    apiRequest(`/slots/${encodeURIComponent(getSlotId(selectedSlot))}/availability`, {
      headers: { Authorization: `Bearer ${session.token}` },
    })
      .then((result) => {
        if (active) setAvailability(result)
      })
      .catch((error) => {
        if (active) setFormError(error.message || 'Could not check remaining seats for this time.')
      })
      .finally(() => {
        if (active) setIsCheckingAvailability(false)
      })
    return () => { active = false }
  }, [selectedSlot, session])

  const remainingSeats = availability?.remaining_seats ?? 0
  const isSlotOpen = availability?.status === 'OPEN'
  const contactNameError = !contactName.trim() ? 'Contact name is required.' : ''
  const contactEmailError = getContactEmailError(contactEmail)
  const partySizeError = getPartySizeError(partySize, availability, remainingSeats)
  const selectedTimeStillValid = selectedSlot && isAtLeast(slotDate, getSlotStart(selectedSlot), TWO_HOURS_MS)
  const canSubmit = Boolean(
    selectedSlot && selectedTimeStillValid && availability && isSlotOpen && !isCheckingAvailability
    && !partySizeError && !contactNameError && !contactEmailError,
  )

  if (!session?.isAuthenticated || session.userProfile.role !== 'Hiker') {
    return <Navigate to="/login" replace />
  }

  function handleDateChange(value) {
    setIsLoadingSlots(true)
    setSlotOptions([])
    setSlotOptionsDate('')
    setSlotId('')
    setAvailability(null)
    setIsCheckingAvailability(false)
    setSlotDate(value)
    setBookingSuccessData(null)
    setFormError('')
  }

  // any change of the form also clears the error of the last attempt
  function clearBookingConfirmation() {
    setBookingSuccessData(null)
    setFormError('')
  }

  async function handleSubmit() {
    setTouched({ partySize: true, contactName: true, contactEmail: true })
    setBookingSuccessData(null)
    setFormError('')

    const userId = Number(session.userProfile.id)
    const validationError = getBookingValidationError({
      selectedSlot,
      selectedTimeStillValid,
      availability,
      isSlotOpen,
      isCheckingAvailability,
      partySizeError,
      contactNameError,
      contactEmailError,
      userId,
    })
    if (validationError) {
      setFormError(validationError)
      return
    }

    const specialRequirementsBody = requirementsBody(specialRequirements)
    setIsSubmitting(true)
    try {
      const result = await apiRequest('/reservations', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${session.token}`,
        },
        body: JSON.stringify({
          slot_id: Number(getSlotId(selectedSlot)),
          party_size: Number(partySize),
          user_id: userId,
          contact_name: contactName.trim(),
          contact_email: contactEmail.trim(),
          ...(contactPhone.trim() ? { contact_phone: contactPhone.trim() } : {}),
          ...(specialRequirementsBody.length ? { special_requirements: specialRequirementsBody } : {}),
        }),
      })
      setBookingSuccessData({
        ...result,
        bookingDate: slotDate,
        bookingTime: getSlotStart(selectedSlot),
        bookingEndTime: getSlotEnd(selectedSlot),
        bookedPartySize: Number(partySize),
      })
      window.scrollTo({ top: 0, behavior: 'smooth' })
      setSlotId('')
      setAvailability(null)
      setPartySize(2)
      setSpecialRequirements([])
    } catch (error) {
      setFormError(error.message || 'Your booking could not be completed. Please try again.')
    } finally {
      setIsSubmitting(false)
    }
  }

  function showDishDetails(dish, context) {
    setSelectedDish(dish)
    setDishContext(context)
  }

  return (
    <main className="page booking-page">
      <header className="booking-header">
        <div>
          <h1>Book a table</h1>
          <p className="form-intro">Bookings close 2 hours before the time starts.</p>
        </div>
      </header>

      <BookingConfirmation bookingSuccessData={bookingSuccessData} />

      <Form className="booking-layout mh-form" onFinish={handleSubmit} noValidate>
        <div className="booking-main-column">
          <section className="booking-panel" aria-labelledby="choose-time-title">
            <div className="booking-panel-heading">
              <span className="section-step">01</span>
              <div><h2 id="choose-time-title">Day and time</h2></div>
            </div>
            <div className="booking-fields booking-time-fields">
              <label className="form-field">
                <span>Date <span className="required-mark" aria-hidden="true">*</span></span>
                <DatePicker
                  className="mh-control"
                  format={DATE_INPUT_FORMATS}
                  value={slotDay}
                  disabledDate={date => date.isBefore(dayjs(localDateString()), 'day')}
                  onChange={date => handleDateChange(date ? date.format('YYYY-MM-DD') : '')}
                  allowClear={false}
                />
              </label>
              <label className="form-field">
                <span>Service time <span className="required-mark" aria-hidden="true">*</span></span>
                <Select
                  className="mh-control"
                  // only once the time is in the list: until then antd showed the bare number of the time from the availability page
                  value={selectedSlot ? slotId : undefined}
                  placeholder={getServiceTimePlaceholder(isLoadingSlots, slotOptions.length)}
                  loading={isLoadingSlots}
                  onChange={(value) => { setSlotId(value); setAvailability(null); setIsCheckingAvailability(Boolean(value)); clearBookingConfirmation() }}
                  disabled={isLoadingSlots || slotOptions.length === 0}
                  options={slotOptions.map((slot) => ({ value: String(getSlotId(slot)), label: formatSlotLabel(slot) }))}
                />
              </label>
            </div>
            <AvailabilityFeedback
              isLoadingSlots={isLoadingSlots}
              slotOptions={slotOptions}
              // a time from the availability page that is no longer in the list is never checked
              isCheckingAvailability={isCheckingAvailability && Boolean(selectedSlot)}
              availability={availability}
              isSlotOpen={isSlotOpen}
              remainingSeats={remainingSeats}
            />
          </section>

          <section className="booking-panel" aria-labelledby="party-size-title">
            <div className="booking-panel-heading">
              <span className="section-step">02</span>
              <div><h2 id="party-size-title">Guests</h2></div>
            </div>
            <label className="form-field party-size-field">
              <span>Number of guests <span className="required-mark" aria-hidden="true">*</span></span>
              <InputNumber className="mh-control" mode="spinner" min={1} step={1} value={partySize} onChange={(value) => { setPartySize(value ?? ''); clearBookingConfirmation() }} onBlur={() => setTouched((current) => ({ ...current, partySize: true }))} aria-invalid={Boolean(touched.partySize && partySizeError)} />
              {/* one line kept for the error or the hint, empty until a time is chosen, so the guests panel keeps its height */}
              {touched.partySize && partySizeError
                ? <small className="field-error field-message">{partySizeError}</small>
                : <small className="field-hint field-message">{availability && !partySizeError ? `Up to ${remainingSeats} guests can be booked for this time.` : '\u00a0'}</small>}
            </label>
          </section>

          <div className="booking-menu-mobile">
            <MenuSlotPreview
              titleId="booking-menu-title-mobile"
              selectedSlot={selectedSlot}
              loading={Boolean(selectedSlotId) && menuPreview.slotId !== selectedSlotId}
              preview={menuPreview}
              onDishClick={showDishDetails}
            />
          </div>

          <section className="booking-panel" aria-labelledby="requirements-title">
            <div className="booking-panel-heading">
              <span className="section-step">03</span>
              <div><h2 id="requirements-title">Allergies and diets</h2></div>
            </div>
            <div className="booking-fields">
              <div className="form-field form-field-wide requirements-field">
                <RequirementsEditor requirements={specialRequirements} onChange={(requirements) => { setSpecialRequirements(requirements); clearBookingConfirmation() }} />
              </div>
            </div>
          </section>

          <section className="booking-panel" aria-labelledby="contact-title">
            <div className="booking-panel-heading">
              <span className="section-step">04</span>
              <div><h2 id="contact-title">Contact</h2></div>
            </div>
            <div className="booking-fields">
              <label className="form-field">
                <span>Contact name <span className="required-mark" aria-hidden="true">*</span></span>
                <Input className="mh-control" value={contactName} autoComplete="name" onChange={(event) => { setContactName(event.target.value); clearBookingConfirmation() }} onBlur={() => setTouched((current) => ({ ...current, contactName: true }))} aria-invalid={Boolean(touched.contactName && contactNameError)} />
                {touched.contactName && contactNameError && <small className="field-error">{contactNameError}</small>}
              </label>
              <div className="form-field form-field-wide">
                <span>Confirmation email</span>
                <p className="field-hint">The confirmation goes to <strong>{accountEmail || 'your account email'}</strong>.</p>
                <Checkbox checked={useAlternativeEmail} onChange={(event) => {
                  setUseAlternativeEmail(event.target.checked)
                  setTouched((current) => ({ ...current, contactEmail: false }))
                  clearBookingConfirmation()
                }}>
                  Send it to another email
                </Checkbox>
                {useAlternativeEmail && (
                  <label className="form-field alternative-email-field">
                    <span>Alternative email <span className="required-mark" aria-hidden="true">*</span></span>
                    <Input className="mh-control" type="email" value={alternativeEmail} autoComplete="email" onChange={(event) => { setAlternativeEmail(event.target.value); clearBookingConfirmation() }} onBlur={() => setTouched((current) => ({ ...current, contactEmail: true }))} aria-invalid={Boolean(touched.contactEmail && contactEmailError)} />
                    {touched.contactEmail && contactEmailError && <small className="field-error">{contactEmailError}</small>}
                  </label>
                )}
              </div>
              <label className="form-field">
                <span>Phone <span className="optional-mark">(optional)</span></span>
                <Input className="mh-control" type="tel" value={contactPhone} autoComplete="tel" onChange={(event) => { setContactPhone(event.target.value); clearBookingConfirmation() }} />
              </label>
            </div>
          </section>
        </div>

        <aside className="booking-side-column" aria-label="Menu and booking summary">
          <div className="booking-menu-desktop">
            <MenuSlotPreview
              titleId="booking-menu-title-desktop"
              selectedSlot={selectedSlot}
              loading={Boolean(selectedSlotId) && menuPreview.slotId !== selectedSlotId}
              preview={menuPreview}
              onDishClick={showDishDetails}
            />
          </div>
          <section className="booking-summary" aria-label="Booking summary">
            <h2>Your booking</h2>
            <div className="summary-divider" />
            <div className="summary-line"><span>Date</span><strong>{slotDate ? formatDate(slotDate) : 'Choose a date'}</strong></div>
            <div className="summary-line"><span>Time</span><strong>{selectedSlot ? formatTimeRange(getSlotStart(selectedSlot), getSlotEnd(selectedSlot)) : 'Choose a time'}</strong></div>
            <div className="summary-line"><span>Guests</span><strong>{partySize || 0}</strong></div>
            <div className="summary-line"><span>Seats left</span><strong>{availability ? remainingSeats : '–'}</strong></div>
            <Button className="submit-button booking-submit" type="primary" htmlType="submit" disabled={!canSubmit || isSubmitting} loading={isSubmitting}>
              {isSubmitting ? 'Confirming booking…' : 'Confirm booking'}
            </Button>
            {/* under the button, always there: the column is narrow, and an error of two lines moves nothing */}
            <p className="field-error form-error booking-error" role="alert">{formError}</p>
          </section>
        </aside>
      </Form>
      <DishDetailModal open={Boolean(selectedDish)} dish={selectedDish} context={dishContext} onClose={() => setSelectedDish(null)} />
    </main>
  )
}

function MenuSlotPreview({ titleId, selectedSlot, loading, preview, onDishClick }) {
  const isReady = selectedSlot && preview.slotId === String(getSlotId(selectedSlot))
  const fixedId = selectedSlot ? menuReference(selectedSlot, true) : null
  const alaCarteId = selectedSlot ? menuReference(selectedSlot, false) : null
  const fixedMenu = isReady && fixedId != null ? preview.menusById[String(fixedId)] : null
  const alaCarteMenu = isReady && alaCarteId != null ? preview.menusById[String(alaCarteId)] : null
  const hasMenus = fixedId != null || alaCarteId != null

  return <section className="booking-menu-preview booking-panel" aria-labelledby="booking-menu-title">
    <div className="booking-menu-heading"><span className="section-step" aria-hidden="true">✳</span><div><h2 id={titleId}>Menu for this time slot</h2><p>{selectedSlot ? formatTimeRange(getSlotStart(selectedSlot), getSlotEnd(selectedSlot)) : 'Menu preview'}</p></div></div>
    {!selectedSlot && <p className="booking-menu-placeholder">Select a date and meal time to view the available menu and allergens.</p>}
    {selectedSlot && loading && <p className="booking-menu-placeholder" role="status">Loading menu details…</p>}
    {selectedSlot && !loading && !hasMenus && <p className="booking-menu-placeholder">Menu details not published yet.</p>}
    {selectedSlot && !loading && hasMenus && preview.failed && <p className="booking-menu-placeholder">Menu details are temporarily unavailable. You can continue your booking.</p>}
    {selectedSlot && !loading && hasMenus && !preview.failed && <div className="booking-menu-cards">
      {fixedMenu && <CompactMenu menu={fixedMenu} fixed onDishClick={onDishClick} dishesById={preview.dishesById} />}
      {alaCarteMenu && <CompactMenu menu={alaCarteMenu} onDishClick={onDishClick} dishesById={preview.dishesById} />}
      {!fixedMenu && !alaCarteMenu && <p className="booking-menu-placeholder">Menu details not published yet.</p>}
    </div>}
  </section>
}

function CompactMenu({ menu, fixed = false, dishesById, onDishClick }) {
  const dishes = menuDishes(menu, dishesById)
  const type = fixed ? 'FIXED' : 'ALACARTE'
  return <section className="booking-compact-menu">
    <div className="booking-compact-menu-heading"><div><span>{fixed ? 'SET MENU' : 'À LA CARTE'}</span><strong>{menu.name}</strong></div>{fixed && <b>{menu.currency || 'EUR'} {Number(menu.price || 0).toFixed(2)}</b>}</div>
    {menu.notes && <p className="booking-compact-menu-notes">{menu.notes}</p>}
    {dishes.length === 0 && <p className="booking-menu-placeholder">Dish details not published yet.</p>}
    {dishes.map((dish) => <button className="booking-compact-dish" type="button" key={dish.id} onClick={() => onDishClick(dish, type)}>
      <span className="booking-compact-dish-copy"><strong>{dish.name}</strong><span className="booking-allergen-list">{(dish.allergenes || []).length ? dish.allergenes.map((item) => <span className="booking-allergen-tag" key={item.id}>{item.name}</span>) : <small>No declared EU allergens</small>}</span></span>
      {!fixed && <b>{dish.currency || 'EUR'} {Number(dish.price || 0).toFixed(2)}</b>}
    </button>)}
  </section>
}

export default CustomerBookingPage
