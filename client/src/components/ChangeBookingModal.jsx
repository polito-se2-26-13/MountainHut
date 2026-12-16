import { useEffect, useMemo, useState } from 'react'
import { Button, DatePicker, InputNumber, Modal, Select } from 'antd'
import dayjs from 'dayjs'
import { apiRequest } from '../api/api.js'
import RequirementsEditor, { requirementsBody, withIds } from './RequirementsEditor.jsx'
import { DATE_INPUT_FORMATS, formatSlotLabel, getSlotId, getSlotStart, isAtLeast, normalizeSlots } from '../utils/slots.js'

function slotPlaceholder(isLoading, availableSlots) {
  if (isLoading) return 'Loading service times…'
  if (availableSlots) return 'Select a time'
  return 'No open times for this date'
}

// the window that changes day, time, guests and needs of a booking: the hiker's up to 48 hours before the meal
// (action "change"), the staff's until the meal starts (action "staff-change"); booking has the fields of the hiker's history
function ChangeBookingModal({ booking, open, token, action, windowMs, timeRule, onClose, afterClose, onSaved }) {
  const [form, setForm] = useState(() => ({
    date: booking.date,
    slot_id: booking.slot_id,
    party_size: booking.party_size,
    requirements: withIds(booking.special_requirements),
  }))
  // the same object until the date changes: a new one at every render makes the picker drop what is being typed
  const formDay = useMemo(() => (form.date ? dayjs(form.date) : null), [form.date])
  const [slots, setSlots] = useState([])
  const [slotsDate, setSlotsDate] = useState('')
  const [slotsLoading, setSlotsLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})

  useEffect(() => {
    if (!form.date) return undefined
    let active = true
    apiRequest(`/slots?date=${encodeURIComponent(form.date)}`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (response) => {
        const candidates = normalizeSlots(response).filter(
          (slot) => getSlotId(slot) != null && isAtLeast(form.date, getSlotStart(slot), windowMs)
        )
        const checks = await Promise.all(
          candidates.map(async (slot) => {
            try {
              const availability = await apiRequest(`/slots/${encodeURIComponent(getSlotId(slot))}/availability`, {
                headers: { Authorization: `Bearer ${token}` },
              })
              // the booking's own slot stays on offer even when full: its seats are released by the change
              const offered = availability.status === 'OPEN' && (availability.is_available || getSlotId(slot) === booking.slot_id)
              return offered ? slot : null
            } catch {
              return null
            }
          })
        )
        if (active) {
          setSlots(checks.filter(Boolean).sort((a, b) => getSlotStart(a).localeCompare(getSlotStart(b))))
          setSlotsDate(form.date)
        }
      })
      .catch((requestError) => {
        if (active) setError(requestError.message)
      })
      .finally(() => {
        if (active) setSlotsLoading(false)
      })
    return () => {
      active = false
    }
  }, [booking.slot_id, form.date, token, windowMs])

  const changeBody = {
    slot_id: Number(form.slot_id),
    party_size: Number(form.party_size),
    special_requirements: requirementsBody(form.requirements),
  }
  const dirty =
    Boolean(form.slot_id) &&
    (changeBody.slot_id !== booking.slot_id ||
      changeBody.party_size !== booking.party_size ||
      JSON.stringify(changeBody.special_requirements) !== JSON.stringify(requirementsBody(booking.special_requirements)))

  function closeModal() {
    // the page clears the booking in afterClose, so antd can close the Modal and give the focus back
    if (!submitting) onClose()
  }

  function updateForm(updates) {
    setForm((current) => ({ ...current, ...updates }))
    setError('')
    setFieldErrors({})
  }

  async function handleSubmit(event) {
    event.preventDefault()
    // an Enter during the closing animation must not send the change again
    if (!open) return
    const validationErrors = {}
    if (!Number.isInteger(changeBody.party_size) || changeBody.party_size < 1)
      validationErrors.party_size = 'There must be at least 1 guest.'
    if (slotsDate !== form.date || !slots.some((slot) => getSlotId(slot) === changeBody.slot_id))
      validationErrors.slot_id = `Choose an open service time ${timeRule}.`
    setFieldErrors(validationErrors)
    if (Object.keys(validationErrors).length) return

    setSubmitting(true)
    setError('')
    try {
      const updated = await apiRequest(`/reservations/reference/${encodeURIComponent(booking.booking_reference)}/${action}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(changeBody),
      })
      onSaved(updated)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      open={open}
      title="Modify booking"
      width={704}
      onCancel={closeModal}
      afterClose={afterClose}
      footer={[
        <Button key="cancel" htmlType="button" onClick={closeModal} disabled={submitting}>
          Cancel
        </Button>,
        <Button
          key="save"
          type="primary"
          htmlType="submit"
          form="change-booking-form"
          loading={submitting}
          disabled={!dirty || slotsLoading}
        >
          Save changes
        </Button>,
      ]}
    >
      <div className="change-booking-summary">
        <span>
          <strong>Reference</strong>
          {booking.booking_reference}
        </span>
        {/* the name the table is held under, so the staff see whose booking they are changing */}
        {booking.contact_name && (
          <span>
            <strong>Booked under</strong>
            {booking.contact_name}
          </span>
        )}
      </div>
      <form id="change-booking-form" className="change-modal-form mh-form" onSubmit={handleSubmit}>
        <div className="change-fields">
          <label className="form-field">
            <span>
              Date{' '}
              <span className="required-mark" aria-hidden="true">
                *
              </span>
            </span>
            <DatePicker
              className="mh-control"
              format={DATE_INPUT_FORMATS}
              value={formDay}
              disabledDate={(date) => date.isBefore(dayjs(), 'day')}
              onChange={(value) => {
                setSlots([])
                setSlotsDate('')
                setSlotsLoading(true)
                updateForm({ date: value?.format('YYYY-MM-DD') || '', slot_id: null })
              }}
              allowClear={false}
            />
          </label>
          <label className="form-field">
            <span>
              Service time{' '}
              <span className="required-mark" aria-hidden="true">
                *
              </span>
            </span>
            <Select
              className="mh-control"
              // only once the time is in the list: until then antd showed the bare number of the booked time
              value={slots.some((slot) => getSlotId(slot) === Number(form.slot_id)) ? String(form.slot_id) : undefined}
              loading={slotsLoading}
              disabled={!form.date || slotsDate !== form.date || slots.length === 0}
              placeholder={slotPlaceholder(slotsLoading, slots.length > 0)}
              options={slots.map((slot) => ({
                value: String(getSlotId(slot)),
                label: formatSlotLabel(slot),
              }))}
              onChange={(value) => updateForm({ slot_id: value })}
            />
            {fieldErrors.slot_id && <small className="field-error">{fieldErrors.slot_id}</small>}
          </label>
          <label className="form-field party-size-field">
            <span>
              Number of guests{' '}
              <span className="required-mark" aria-hidden="true">
                *
              </span>
            </span>
            <InputNumber
              className="mh-control"
              mode="spinner"
              min={1}
              step={1}
              precision={0}
              value={form.party_size}
              onChange={(value) => updateForm({ party_size: value ?? '' })}
              aria-invalid={Boolean(fieldErrors.party_size)}
            />
            {fieldErrors.party_size && <small className="field-error">{fieldErrors.party_size}</small>}
            <small className="field-hint change-capacity-hint">
              Changing party size will release current seats and re-assign tables. If capacity
              is insufficient, the original booking remains unchanged.
            </small>
          </label>
          <div className="form-field requirements-field change-requirements-field">
            <div className="requirements-intro">
              <span>Allergies and diets</span>
            </div>
            <RequirementsEditor requirements={form.requirements} onChange={(requirements) => updateForm({ requirements })} />
          </div>
        </div>
      </form>
      {/* a line kept for the error, next to the buttons, so nothing moves when it appears */}
      <p className="field-error form-error change-window-error" role="alert">
        {error && `${error} The original booking remains unchanged.`}
      </p>
    </Modal>
  )
}

export default ChangeBookingModal
