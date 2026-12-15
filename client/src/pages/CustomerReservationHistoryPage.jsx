import { useEffect, useMemo, useState } from 'react';
import { Button, DatePicker, InputNumber, Modal, Select } from 'antd';
import dayjs from 'dayjs';
import { Navigate } from 'react-router';
import { apiRequest } from '../api/api.js';
import { useAuth } from '../auth/AuthContext.jsx';
import { useToast } from '../components/ToastProvider.jsx';
import RequirementsEditor, { requirementsBody, withIds } from '../components/RequirementsEditor.jsx';
import { DATE_INPUT_FORMATS, formatDate, formatSlotLabel, formatTimeRange, getSlotId, getSlotStart, isAtLeast, normalizeSlots } from '../utils/slots.js';

const CHANGE_WINDOW_MS = 48 * 60 * 60 * 1000;

// CONFIRMED becomes Confirmed, as a label and not a shout
function statusLabel(status) {
  return status ? status[0] + status.slice(1).toLowerCase() : 'Unknown';
}

// the latest service first, and on the same day the later time first
function newestFirst(a, b) {
  return `${b.date} ${b.start_time}`.localeCompare(`${a.date} ${a.start_time}`);
}

function slotPlaceholder(isLoading, availableSlots) {
  if (isLoading) return 'Loading service times…';
  if (availableSlots) return 'Select a time';
  return 'No open times for this date';
}

function CustomerReservationHistoryPage() {
  const { session } = useAuth();
  const [reservations, setReservations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [target, setTarget] = useState(null);
  const [form, setForm] = useState(null);
  // the same object until the date changes: a new one at every render makes the picker drop what is being typed
  const formDate = form?.date;
  const formDay = useMemo(() => (formDate ? dayjs(formDate) : null), [formDate]);
  const [modalOpen, setModalOpen] = useState(false);
  const [slots, setSlots] = useState([]);
  const [slotsDate, setSlotsDate] = useState('');
  const [slotsLoading, setSlotsLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelSubmitting, setCancelSubmitting] = useState(false);
  const [cancelError, setCancelError] = useState('');
  const [loadError, setLoadError] = useState('');
  const notify = useToast();

  useEffect(() => {
    if (!session?.isAuthenticated || session.userProfile.role !== 'Hiker') return undefined;
    let active = true;
    apiRequest('/reservations/user', {
      headers: { Authorization: `Bearer ${session.token}` },
    })
      .then(response => {
        if (active) setReservations(response.sort(newestFirst));
      })
      .catch(requestError => {
        if (active) setLoadError(requestError.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [session]);

  useEffect(() => {
    if (!target || !form?.date) return undefined;
    let active = true;
    apiRequest(`/slots?date=${encodeURIComponent(form.date)}`, {
      headers: { Authorization: `Bearer ${session.token}` },
    })
      .then(async response => {
        const candidates = normalizeSlots(response).filter(
          slot => getSlotId(slot) != null && isAtLeast(form.date, getSlotStart(slot), CHANGE_WINDOW_MS)
        );
        const checks = await Promise.all(
          candidates.map(async slot => {
            try {
              const availability = await apiRequest(
                `/slots/${encodeURIComponent(getSlotId(slot))}/availability`,
                {
                  headers: { Authorization: `Bearer ${session.token}` },
                }
              );
              // the booking's own slot stays on offer even when full: its seats are released by the change
              const offered =
                availability.status === 'OPEN' &&
                (availability.is_available || getSlotId(slot) === target.slot_id);
              return offered ? slot : null;
            } catch {
              return null;
            }
          })
        );
        if (active) {
          setSlots(
            checks.filter(Boolean).sort((a, b) => getSlotStart(a).localeCompare(getSlotStart(b)))
          );
          setSlotsDate(form.date);
        }
      })
      .catch(requestError => {
        if (active) setError(requestError.message);
      })
      .finally(() => {
        if (active) setSlotsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [target, form?.date, session]);

  if (!session?.isAuthenticated || session.userProfile.role !== 'Hiker')
    return <Navigate to="/login" replace />;

  const changeBody = form && {
    slot_id: Number(form.slot_id),
    party_size: Number(form.party_size),
    special_requirements: requirementsBody(form.requirements),
  };
  const dirty =
    Boolean(form?.slot_id) &&
    (changeBody.slot_id !== target.slot_id ||
      changeBody.party_size !== target.party_size ||
      JSON.stringify(changeBody.special_requirements) !==
        JSON.stringify(requirementsBody(target.special_requirements)));

  function beginChange(reservation) {
    setTarget(reservation);
    setModalOpen(true);
    setForm({
      date: reservation.date,
      slot_id: reservation.slot_id,
      party_size: reservation.party_size,
      requirements: withIds(reservation.special_requirements),
    });
    setSlots([]);
    setSlotsDate('');
    setSlotsLoading(true);
    setError('');
    setFieldErrors({});
  }

  function closeModal() {
    if (submitting) return;
    // target and form are cleared in afterClose, so antd can close the Modal and give the focus back
    setModalOpen(false);
  }

  function updateForm(updates) {
    setForm(current => ({ ...current, ...updates }));
    setError('');
    setFieldErrors({});
  }

  async function handleChangeSubmit(event) {
    event.preventDefault();
    // an Enter during the closing animation must not send the change again
    if (!modalOpen) return;
    const validationErrors = {};
    if (!Number.isInteger(changeBody.party_size) || changeBody.party_size < 1)
      validationErrors.party_size = 'There must be at least 1 guest.';
    if (
      slotsDate !== form.date ||
      !slots.some(slot => getSlotId(slot) === changeBody.slot_id)
    ) {
      validationErrors.slot_id = 'Choose an open service time at least 48 hours from now.';
    }
    setFieldErrors(validationErrors);
    if (Object.keys(validationErrors).length) return;

    setSubmitting(true);
    setError('');
    try {
      const updated = await apiRequest(
        `/reservations/reference/${encodeURIComponent(target.booking_reference)}/change`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${session.token}` },
          body: JSON.stringify(changeBody),
        }
      );
      setReservations(list =>
        list
          .map(item => (item.id === updated.id ? updated : item))
          .sort(newestFirst)
      );
      closeModal();
      notify('Booking updated. A confirmation email is on its way.', 'success');
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSubmitting(false);
    }
  }

  function beginCancel(reservation) {
    setCancelTarget(reservation);
    setCancelError('');
    setCancelOpen(true);
  }

  function closeCancel() {
    if (!cancelSubmitting) setCancelOpen(false);
  }

  async function handleCancelSubmit() {
    if (!cancelTarget || cancelSubmitting) return;
    setCancelSubmitting(true);
    setCancelError('');
    try {
      const reference = cancelTarget.booking_reference;
      await apiRequest(`/reservations/reference/${encodeURIComponent(reference)}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${session.token}` },
      });
      setCancelOpen(false);
      // the booking stays in the history as cancelled, as the server keeps it;
      // justCancelled keeps the space of its buttons until the page is reloaded, so the card does not change size
      setReservations(list => list.map(item => (
        item.booking_reference === reference ? { ...item, status: 'CANCELLED', justCancelled: true } : item
      )));
      notify('Booking cancelled. The seats are free again.', 'success');
    } catch (requestError) {
      // e.g. the meal has started in the meantime: the server says so
      setCancelError(requestError.message || 'Could not cancel this booking.');
    } finally {
      setCancelSubmitting(false);
    }
  }

  return (
    <main className="page reservation-history-page">
      <header className="reservation-history-header">
        <div>
          <h1>Booking history</h1>
          <p className="form-intro">A booking can be changed up to 48 hours before the meal.</p>
        </div>
      </header>
      {loading && <p className="late-note">Loading your bookings…</p>}
      {/* a list that could not be loaded is not an empty list */}
      {!loading && loadError && <p className="field-error reservation-history-empty" role="alert">{loadError}</p>}
      {!loading && !loadError && reservations.length === 0 && (
        <p className="reservation-history-empty">You don’t have any bookings yet.</p>
      )}
      {!loading && reservations.length > 0 && (
        <ul className="reservation-history-list">
          {reservations.map(reservation => {
            const confirmed = reservation.status === 'CONFIRMED';
            // PO #8 and #60: a booking can be cancelled until its meal starts
            const canCancel = isAtLeast(reservation.date, reservation.start_time, 0);
            // once the meal has started nothing can be done with the booking, so it shows no buttons, as a cancelled one
            const withActions = (confirmed && canCancel) || reservation.justCancelled;
            const changeWindowOpen = isAtLeast(reservation.date, reservation.start_time, CHANGE_WINDOW_MS);
            const canChange = confirmed && changeWindowOpen;
            return (
              <li
                className={withActions ? 'reservation-card-modifiable' : undefined}
                key={reservation.id}
              >
                {/* the day as on a calendar page; the full date is written for screen readers below */}
                {reservation.date && (
                  <div className="reservation-day" aria-hidden="true">
                    <span>{dayjs(reservation.date).format('ddd')}</span>
                    <b>{dayjs(reservation.date).format('D')}</b>
                    <span>{dayjs(reservation.date).format('MMM')}</span>
                  </div>
                )}
                <div className="reservation-card-details">
                  <strong>
                    {reservation.date && <span className="sr-only">{formatDate(reservation.date)}, </span>}
                    {reservation.start_time && `${formatTimeRange(reservation.start_time, reservation.end_time)} for `}
                    {reservation.party_size} guest{reservation.party_size === 1 ? '' : 's'}
                  </strong>
                  <span className="reservation-meta">
                    <span className={`reservation-status reservation-status-${reservation.status?.toLowerCase()}`}>
                      {statusLabel(reservation.status)}
                    </span>
                    {/* a label, so every card has the same height; the whole text is in the tooltip and for screen readers */}
                    {reservation.special_requirements?.length > 0 && (() => {
                      const text = reservation.special_requirements.map(item => item.description).join(', ')
                      const allergy = reservation.special_requirements.some(item => item.has_allergy)
                      return <span className={allergy ? 'reservation-needs reservation-needs-allergy' : 'reservation-needs'} title={text}>
                        {allergy ? 'Allergy' : 'Special diet'}<span className="sr-only">: {text}</span>
                      </span>
                    })()}
                    <span>{reservation.booking_reference}</span>
                  </span>
                  {/* the contact name of the booking form: the name the table is held under at the hut */}
                  {reservation.contact_name && (
                    <span className="reservation-contact">
                      Booked under {[reservation.contact_name, reservation.contact_email || reservation.contact_phone].filter(Boolean).join(', ')}
                    </span>
                  )}
                </div>
                {withActions && (
                  // after a cancel the buttons fade out but keep their place, so the card does not change size
                  <div className={`booking-change-action${confirmed ? '' : ' booking-change-action-gone'}`}>
                    {/* stone pills like the other secondary buttons, light red for the cancel */}
                    <div className="booking-change-buttons">
                      <Button
                        disabled={!canChange}
                        title={!canChange ? 'Too close to the meal to change it.' : undefined}
                        onClick={() => beginChange(reservation)}
                      >
                        Modify booking
                      </Button>
                      <Button
                        color="danger"
                        variant="filled"
                        disabled={!canCancel}
                        title={!canCancel ? 'A booking cannot be cancelled once its meal has started.' : undefined}
                        onClick={() => beginCancel(reservation)}
                      >
                        Cancel booking
                      </Button>
                    </div>
                    {!changeWindowOpen && (
                      <small>Too close to the meal to change it.</small>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}

      <Modal
        open={cancelOpen}
        title="Cancel booking"
        onCancel={closeCancel}
        // the booking stays in the window while it closes, as in the change window
        afterClose={() => setCancelTarget(null)}
        footer={[
          <Button key="keep" onClick={closeCancel} disabled={cancelSubmitting}>
            Keep booking
          </Button>,
          <Button key="confirm" danger type="primary" loading={cancelSubmitting} onClick={handleCancelSubmit}>
            Cancel booking
          </Button>,
        ]}
      >
        {cancelTarget && (
          <div className="confirm-window">
            <div className="change-booking-summary">
              <span><strong>Booking reference</strong>{cancelTarget.booking_reference}</span>
              <span>
                <strong>Date and time</strong>
                {formatDate(cancelTarget.date)}, {formatTimeRange(cancelTarget.start_time, cancelTarget.end_time)}
                <small>{cancelTarget.party_size} guest{cancelTarget.party_size === 1 ? '' : 's'}</small>
              </span>
            </div>
            <p>A cancelled booking cannot be restored, but you can book the same time again if there are still free seats.</p>
            {/* a line kept for the error, so the buttons do not move when it appears */}
            <p className="field-error confirm-window-error" role="alert">{cancelError}</p>
          </div>
        )}
      </Modal>

      {target && form && (
        <Modal
          open={modalOpen}
          title="Modify booking"
          width={704}
          onCancel={closeModal}
          afterClose={() => {
            setTarget(null);
            setForm(null);
          }}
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
              {target.booking_reference}
            </span>
          </div>
          <form id="change-booking-form" className="change-modal-form mh-form" onSubmit={handleChangeSubmit}>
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
                  disabledDate={date => date.isBefore(dayjs(), 'day')}
                  onChange={value => {
                    setSlots([]);
                    setSlotsDate('');
                    setSlotsLoading(true);
                    updateForm({ date: value?.format('YYYY-MM-DD') || '', slot_id: null });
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
                  value={slots.some(slot => getSlotId(slot) === Number(form.slot_id)) ? String(form.slot_id) : undefined}
                  loading={slotsLoading}
                  disabled={!form.date || slotsDate !== form.date || slots.length === 0}
                  placeholder={slotPlaceholder(slotsLoading, slots.length > 0)}
                  options={slots.map(slot => ({
                    value: String(getSlotId(slot)),
                    label: formatSlotLabel(slot),
                  }))}
                  onChange={value => updateForm({ slot_id: value })}
                />
                {fieldErrors.slot_id && (
                  <small className="field-error">{fieldErrors.slot_id}</small>
                )}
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
                  onChange={value => updateForm({ party_size: value ?? '' })}
                  aria-invalid={Boolean(fieldErrors.party_size)}
                />
                {fieldErrors.party_size && (
                  <small className="field-error">{fieldErrors.party_size}</small>
                )}
                <small className="field-hint change-capacity-hint">
                  Changing party size will release current seats and re-assign tables. If capacity
                  is insufficient, your original booking will remain unchanged.
                </small>
              </label>
              <div className="form-field requirements-field change-requirements-field">
                <div className="requirements-intro">
                  <span>
                    Allergies and diets
                  </span>
                </div>
                <RequirementsEditor
                  requirements={form.requirements}
                  onChange={requirements => updateForm({ requirements })}
                />
              </div>
            </div>
          </form>
          {/* a line kept for the error, next to the buttons, so nothing moves when it appears */}
          <p className="field-error form-error change-window-error" role="alert">
            {error && `${error} Your original booking remains unchanged.`}
          </p>
        </Modal>
      )}
    </main>
  );
}

export default CustomerReservationHistoryPage;
