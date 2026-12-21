import { useEffect, useState } from 'react';
import { Button, Modal } from 'antd';
import dayjs from 'dayjs';
import { Navigate } from 'react-router';
import { apiRequest } from '../api/api.js';
import { useAuth } from '../auth/AuthContext.jsx';
import ChangeBookingModal from '../components/ChangeBookingModal.jsx';
import { formatDate, formatTimeRange, isAtLeast } from '../utils/slots.js';

const CHANGE_WINDOW_MS = 48 * 60 * 60 * 1000;

// CONFIRMED becomes Confirmed, as a label and not a shout
function statusLabel(status) {
  return status ? status[0] + status.slice(1).toLowerCase() : 'Unknown';
}

// the latest service first, and on the same day the later time first
function newestFirst(a, b) {
  return `${b.date} ${b.start_time}`.localeCompare(`${a.date} ${a.start_time}`);
}

function CustomerReservationHistoryPage() {
  const { session } = useAuth();
  const [reservations, setReservations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [target, setTarget] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelSubmitting, setCancelSubmitting] = useState(false);
  const [cancelError, setCancelError] = useState('');
  const [loadError, setLoadError] = useState('');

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

  if (!session?.isAuthenticated || session.userProfile.role !== 'Hiker')
    return <Navigate to="/login" replace />;

  function beginChange(reservation) {
    setTarget(reservation);
    setModalOpen(true);
  }

  function changeSaved(updated) {
    setReservations(list =>
      list
        // the confirmation goes on the card that changed, and only there
        .map(item => (item.id === updated.id ? { ...updated, done: 'Booking updated. A confirmation email is on its way.' } : { ...item, done: '' }))
        .sort(newestFirst)
    );
    setModalOpen(false);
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
        item.booking_reference === reference
          ? { ...item, status: 'CANCELLED', justCancelled: true, done: 'Booking cancelled. The seats are free again.' }
          : { ...item, done: '' }
      )));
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
                  {reservation.done && <span className="form-done" role="alert">{reservation.done}</span>}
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

      {target && (
        <ChangeBookingModal
          booking={target}
          open={modalOpen}
          token={session.token}
          action="change"
          windowMs={CHANGE_WINDOW_MS}
          timeRule="at least 48 hours from now"
          onClose={() => setModalOpen(false)}
          afterClose={() => setTarget(null)}
          onSaved={changeSaved}
        />
      )}
    </main>
  );
}

export default CustomerReservationHistoryPage;
