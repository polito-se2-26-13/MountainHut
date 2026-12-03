import { useEffect, useMemo, useState } from 'react';
import { Button, DatePicker, Form, Input, InputNumber, Modal, Select, TimePicker } from 'antd';
import dayjs from 'dayjs';
import { Navigate } from 'react-router';
import { apiRequest } from '../api/api.js';
import { useAuth } from '../auth/AuthContext.jsx';
import { useToast } from '../components/ToastProvider.jsx';
import { getSlotId, localDateString, normalizeSlots } from '../utils/slots.js';

const staffRoles = new Set(['Employee', 'Warden']);

function slotLabel(slot) {
  const mealType = slot.mealType ? ' · ' + slot.mealType : '';
  return slot.startTime + '–' + slot.endTime + mealType;
}

// times are "HH:MM", so comparing the strings compares the times
function overlaps(a, b) {
  return a.startTime < b.endTime && a.endTime > b.startTime;
}

function keepEnterInField(event) {
  if (event.key === 'Enter' && event.target.closest('.ant-picker')) event.preventDefault();
}

function mondayOfWeek(value) {
  const date = dayjs(value);
  return date.subtract((date.day() + 6) % 7, 'day').startOf('day');
}

function formatWeekRange(weekStart) {
  return `${weekStart.format('MMM D, YYYY')} – ${weekStart.add(6, 'day').format('MMM D, YYYY')}`;
}

function EmployeeSlotConfigPage() {
  const { session } = useAuth();
  const notify = useToast();
  const [slotDate, setSlotDate] = useState(localDateString());
  const [timeSlots, setTimeSlots] = useState([]);
  const [tables, setTables] = useState([]);
  const [selectedTimeId, setSelectedTimeId] = useState('');
  const [selectedTableIds, setSelectedTableIds] = useState([]);
  const [copySourceOptions, setCopySourceOptions] = useState([]);
  const [selectedSourceSlotId, setSelectedSourceSlotId] = useState('');
  const [savedSlots, setSavedSlots] = useState([]);
  const [scheduleLoading, setScheduleLoading] = useState(true);
  const [scheduleLoadError, setScheduleLoadError] = useState('');
  const [scheduleReloadKey, setScheduleReloadKey] = useState(0);
  const [sourceWeekDate, setSourceWeekDate] = useState(localDateString());
  const [targetWeekDate, setTargetWeekDate] = useState(() => (
    mondayOfWeek(localDateString()).add(7, 'day').format('YYYY-MM-DD')
  ));
  const [copyConfirmOpen, setCopyConfirmOpen] = useState(false);
  const [isCopyingWeek, setIsCopyingWeek] = useState(false);
  const [copyWeekError, setCopyWeekError] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [newTimeOpen, setNewTimeOpen] = useState(false);
  const [newTableOpen, setNewTableOpen] = useState(false);
  const [newTimeForm] = Form.useForm();
  const [newTableForm] = Form.useForm();

  // service times and tables are the same on every date: load them once,
  // so a new time or table not saved yet is not lost when the date changes
  useEffect(() => {
    if (!session?.isAuthenticated || !staffRoles.has(session.userProfile.role)) return undefined;
    let active = true;
    Promise.all([
      apiRequest('/slots/times', { headers: { Authorization: `Bearer ${session.token}` } }),
      apiRequest('/slots/tables', { headers: { Authorization: `Bearer ${session.token}` } }),
    ]).then(([times, physicalTables]) => {
      if (!active) return;
      setTimeSlots(Array.isArray(times) ? times : []);
      setTables(Array.isArray(physicalTables) ? physicalTables : []);
    }).catch(error => {
      if (active) notify(error.message || 'Could not load service times and tables.');
    });
    return () => { active = false; };
  }, [session, notify]);

  // only the slots already saved change with the date
  useEffect(() => {
    if (!session?.isAuthenticated || !staffRoles.has(session.userProfile.role)) return undefined;
    let active = true;
    queueMicrotask(() => { if (active) setIsLoading(true); });
    apiRequest(`/slots?date=${encodeURIComponent(slotDate)}`, { headers: { Authorization: `Bearer ${session.token}` } }).then(savedSlots => {
      if (!active) return;
      setCopySourceOptions(normalizeSlots(savedSlots));
      setSelectedSourceSlotId('');
      setSelectedTableIds([]);
      setSelectedTimeId('');
    }).catch(error => {
      if (active) notify(error.message || 'Could not load the slots saved on this date.');
    }).finally(() => { if (active) setIsLoading(false); });
    return () => { active = false; };
  }, [session, slotDate, notify, scheduleReloadKey]);

  useEffect(() => {
    if (!session?.isAuthenticated || !staffRoles.has(session.userProfile.role)) return undefined;
    let active = true;
    queueMicrotask(() => {
      if (active) {
        setScheduleLoading(true);
        setScheduleLoadError('');
      }
    });
    apiRequest('/slots', { headers: { Authorization: `Bearer ${session.token}` } }).then(response => {
      if (active) setSavedSlots(normalizeSlots(response));
    }).catch(error => {
      if (!active) return;
      setScheduleLoadError(error.message || 'Could not load saved weekly schedules.');
      notify(error.message || 'Could not load saved weekly schedules.');
    }).finally(() => {
      if (active) setScheduleLoading(false);
    });
    return () => { active = false; };
  }, [session, notify, scheduleReloadKey]);

  // /slots/times lists every saved slot of every date, but a service time is reused on any date:
  // keep one entry per start, end and meal
  const availableTimeSlots = useMemo(() => {
    const byTime = new Map();
    for (const slot of timeSlots) {
      const key = `${slot.startTime}-${slot.endTime}-${slot.mealType ?? ''}`;
      if (!byTime.has(key)) byTime.set(key, slot);
    }
    return [...byTime.values()].sort((a, b) => a.startTime.localeCompare(b.startTime));
  }, [timeSlots]);
  const selectedTables = tables.filter(table => selectedTableIds.includes(String(table.id)));
  const totalCapacity = selectedTables.reduce((total, table) => total + table.capacity, 0);
  const sourceWeekStart = useMemo(() => mondayOfWeek(sourceWeekDate), [sourceWeekDate]);
  const targetWeekStart = useMemo(() => mondayOfWeek(targetWeekDate), [targetWeekDate]);
  const sourceWeekSlots = useMemo(() => {
    const firstDate = sourceWeekStart.format('YYYY-MM-DD');
    const lastDate = sourceWeekStart.add(6, 'day').format('YYYY-MM-DD');
    return savedSlots
      .filter(slot => slot.date >= firstDate && slot.date <= lastDate)
      .sort((a, b) => a.date.localeCompare(b.date) || a.startTime.localeCompare(b.startTime));
  }, [savedSlots, sourceWeekStart]);
  // the saved slots the copy deletes in the destination week
  const targetWeekSlotCount = savedSlots.filter(slot => mondayOfWeek(slot.date).isSame(targetWeekStart, 'day')).length;
  const currentWeekStart = mondayOfWeek(localDateString());
  const sameSourceAndTargetWeek = sourceWeekStart.isSame(targetWeekStart, 'day');

  if (!session?.isAuthenticated || !staffRoles.has(session.userProfile.role)) return <Navigate to="/login" replace />;

  function copyWeeklySchedule() {
    setCopyWeekError('');
    setCopyConfirmOpen(true);
  }

  function closeCopyConfirmation() {
    if (isCopyingWeek) return;
    setCopyConfirmOpen(false);
    setCopyWeekError('');
  }

  function buildCopyWeekPayload() {
    return sourceWeekSlots.map(slot => ({
      date: targetWeekStart
        .add((dayjs(slot.date).day() + 6) % 7, 'day')
        .format('YYYY-MM-DD'),
      startTime: slot.startTime,
      endTime: slot.endTime,
      ...(slot.mealType ? { mealType: slot.mealType } : {}),
      tables: slot.tables.map(table => ({
        tableNumber: table.tableNumber,
        seats: table.seats,
      })),
    }));
  }

  async function confirmCopyWeeklySchedule() {
    setIsCopyingWeek(true);
    setCopyWeekError('');
    try {
      const response = await apiRequest('/slots/copy-week', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${session.token}`,
        },
        body: JSON.stringify(buildCopyWeekPayload()),
      });
      notify(`${response.slotAdded} slot${response.slotAdded === 1 ? '' : 's'} copied to the destination week.`, 'success');
      setScheduleReloadKey(current => current + 1);
      setCopyConfirmOpen(false);
    } catch (error) {
      setCopyWeekError(error.message || 'Could not copy the weekly schedule.');
    } finally {
      setIsCopyingWeek(false);
    }
  }

  function createTime(values) {
    const draftSlot = {
      id: `draft-time-${Date.now()}`,
      date: slotDate,
      startTime: values.startTime.format('HH:mm'),
      endTime: values.endTime.format('HH:mm'),
      mealType: values.mealType,
      isDraft: true,
    };
    if (copySourceOptions.some(saved => overlaps(draftSlot, saved))) {
      newTimeForm.setFields([{ name: 'startTime', errors: ['This time overlaps a slot already saved on this date.'] }]);
      return;
    }
    setTimeSlots(current => [...current, draftSlot]);
    setSelectedTimeId(String(draftSlot.id));
    setNewTimeOpen(false);
    newTimeForm.resetFields();
    notify('Service time added to this unsaved configuration.', 'success');
  }

  function createTable(values) {
    const duplicate = tables.some(table => table.tableNumber.trim().toLowerCase() === values.tableNumber.trim().toLowerCase());
    if (duplicate) {
      newTableForm.setFields([{ name: 'tableNumber', errors: ['This table number already exists.'] }]);
      return;
    }
    const draftTable = {
      id: `draft-table-${Date.now()}`,
      tableNumber: values.tableNumber.trim(),
      capacity: values.capacity,
      location: (values.location || '').trim(),
      isDraft: true,
    };
    setTables(current => [...current, draftTable]);
    setSelectedTableIds(current => [...current, String(draftTable.id)]);
    setNewTableOpen(false);
    newTableForm.resetFields();
    notify('Table added to this unsaved configuration.', 'success');
  }

  function copyTables() {
    if (!selectedSourceSlotId) { notify('Choose a saved time slot to copy first.'); return; }
    const source = copySourceOptions.find(slot => String(getSlotId(slot)) === String(selectedSourceSlotId));
    if (!source) { notify('The selected saved time slot is no longer available.'); return; }
    const ids = new Set(source.tables.map(table => String(table.id ?? table.tableId ?? '')));
    const numbers = new Set(source.tables.map(table => String(table.tableNumber).toLowerCase()));
    setSelectedTableIds(tables.filter(table => ids.has(String(table.id)) || numbers.has(String(table.tableNumber).toLowerCase())).map(table => String(table.id)));
    notify(`Selected ${source.tables.length} table${source.tables.length === 1 ? '' : 's'} from the saved slot.`, 'success');
  }

  async function handleSubmit() {
    const selectedTime = timeSlots.find(slot => String(slot.id) === String(selectedTimeId));
    if (!selectedTime) { notify('Choose a defined service time first.'); return; }
    if (!selectedTables.length) { notify('Select at least one table for this time slot.'); return; }
    setIsSaving(true);
    try {
      await apiRequest('/slots', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${session.token}` },
        body: JSON.stringify({
          date: slotDate,
          startTime: selectedTime.startTime,
          endTime: selectedTime.endTime,
          ...(selectedTime.mealType ? { mealType: selectedTime.mealType } : {}),
          tables: selectedTables.map(table => ({
            tableNumber: table.tableNumber,
            seats: table.capacity,
            ...(table.location ? { location: table.location } : {}),
          })),
        }),
      });
      notify('Time slot and table configuration saved.', 'success');
      const savedSlotsForDate = await apiRequest(`/slots?date=${encodeURIComponent(slotDate)}`, { headers: { Authorization: `Bearer ${session.token}` } });
      const normalizedSlots = normalizeSlots(savedSlotsForDate);
      setCopySourceOptions(normalizedSlots);
      setSavedSlots(current => [
        ...current.filter(slot => slot.date !== slotDate),
        ...normalizedSlots,
      ]);
      // the saved time is now greyed out, so it does not stay selected
      setSelectedTimeId('');
    } catch (error) { notify(error.message || 'Could not save this time slot.'); }
    finally { setIsSaving(false); }
  }

  return (
    <main className="page slot-page">
      <header className="slot-page-header">
        <div>
          <p className="eyebrow">MOUNTAINHUT · EMPLOYEE TOOLS</p>
          <h1>Service slots &amp; table setup</h1>
          <p className="form-intro">Choose a defined service time and the physical tables available on that date.</p>
        </div>
        <div className="capacity-card" aria-live="polite">
          <span>Total capacity</span>
          <strong>{totalCapacity}</strong>
          <small>seats in this slot</small>
        </div>
      </header>

      <Form className="slot-form mh-form" onFinish={handleSubmit} onKeyDown={keepEnterInField} noValidate>
        <section className="slot-panel" aria-labelledby="slot-details-title">
          <div className="section-heading">
            <div><span className="section-step">01</span><h2 id="slot-details-title">Service time</h2></div>
            <p>Choose a saved service time or define a new one.</p>
          </div>
          <div className="slot-form-grid">
            <label className="form-field">
              <span>Date <span className="required-mark">*</span></span>
              <DatePicker
                className="mh-control"
                format="YYYY-MM-DD"
                value={slotDate ? dayjs(slotDate) : null}
                onChange={date => setSlotDate(date ? date.format('YYYY-MM-DD') : '')}
                allowClear={false}
              />
            </label>
            <label className="form-field">
              <span>Defined service time <span className="required-mark">*</span></span>
              <Select
                className="mh-control"
                value={selectedTimeId || undefined}
                placeholder={isLoading ? 'Loading service times…' : 'Choose a service time'}
                onChange={setSelectedTimeId}
                loading={isLoading}
                options={availableTimeSlots.map(slot => ({
                  value: String(slot.id),
                  label: slotLabel(slot),
                  // greyed out when it overlaps a slot already saved on this date: the backend refuses it,
                  // and the same times would only save that slot again (changing a slot is MH-19)
                  disabled: copySourceOptions.some(saved => overlaps(slot, saved)),
                }))}
              />
            </label>
            <div className="form-field slot-definition-action">
              <span aria-hidden="true">&nbsp;</span>
              <Button className="add-table-button define-slot-button" htmlType="button" onClick={() => setNewTimeOpen(true)}>
                + Define a new slot
              </Button>
            </div>
          </div>
        </section>

        <section className="slot-panel" aria-labelledby="tables-title">
          <div className="section-heading">
            <div><span className="section-step">02</span><h2 id="tables-title">Available tables</h2></div>
            <p>Table capacity is fixed when the physical table is created.</p>
          </div>
          <div className="copy-toolbar">
            <label className="form-field copy-select-field">
              <span>Copy table selection from a saved slot</span>
              <Select
                className="mh-control"
                value={selectedSourceSlotId || undefined}
                placeholder={copySourceOptions.length ? 'Choose a saved time slot' : 'No saved slots for this date'}
                onChange={setSelectedSourceSlotId}
                disabled={isLoading || !copySourceOptions.length}
                options={copySourceOptions.map(slot => ({ value: String(getSlotId(slot)), label: `${slot.date} ${slotLabel(slot)}` }))}
              />
            </label>
            <Button className="secondary-button copy-button" htmlType="button" onClick={copyTables} disabled={isLoading || !copySourceOptions.length}>
              Copy table selection
            </Button>
          </div>
          {tables.length ? <fieldset className="table-list" aria-label="Defined tables">
            {tables.map(table => {
              const id = String(table.id);
              const selected = selectedTableIds.includes(id);
              return <button
                className={`table-row table-choice-card${selected ? ' table-choice-card-selected' : ''}`}
                type="button"
                key={table.id}
                aria-pressed={selected}
                onClick={() => setSelectedTableIds(current => selected ? current.filter(other => other !== id) : [...current, id])}
              >
                <span className="table-index">{table.tableNumber}</span>
                <span>{table.capacity} seats{table.location ? ` · ${table.location}` : ''}</span>
              </button>;
            })}
          </fieldset> : <div className="empty-tables">
            <strong>No defined tables yet</strong>
            <span>Create a physical table to add it to the checklist.</span>
          </div>}
          <div className="table-actions">
            <Button
              className="secondary-button clear-selection-button"
              htmlType="button"
              onClick={() => setSelectedTableIds([])}
              disabled={!selectedTableIds.length}
            >
              Clear selection
            </Button>
            <Button className="add-table-button" htmlType="button" onClick={() => setNewTableOpen(true)}>+ Define a new table</Button>
          </div>
        </section>

        <footer className="slot-form-footer">
          <span>Selected tables: {selectedTables.length} · Capacity: {totalCapacity} seats</span>
          <Button className="submit-button save-slot-button" type="primary" htmlType="submit" loading={isSaving}>Save time slot</Button>
        </footer>
      </Form>

      <section className="slot-panel copy-week-panel" aria-labelledby="copy-week-title">
        <div className="section-heading">
          <div><span className="section-step">03</span><h2 id="copy-week-title">Copy a weekly schedule</h2></div>
          <p>Copy service times and table layouts to another week.</p>
        </div>
        <div className="copy-week-grid">
          <label className="form-field">
            <span>Source week (choose any date in the week)</span>
            <DatePicker
              className="mh-control"
              format="YYYY-MM-DD"
              value={dayjs(sourceWeekDate)}
              onChange={date => setSourceWeekDate(date?.format('YYYY-MM-DD') || localDateString())}
              allowClear={false}
            />
          </label>
          <label className="form-field">
            <span>Destination week (choose any date in the week)</span>
            <DatePicker
              className="mh-control"
              format="YYYY-MM-DD"
              value={dayjs(targetWeekDate)}
              disabledDate={date => mondayOfWeek(date).isBefore(currentWeekStart.add(7, 'day'), 'day')}
              onChange={date => setTargetWeekDate(date?.format('YYYY-MM-DD') || currentWeekStart.add(7, 'day').format('YYYY-MM-DD'))}
              allowClear={false}
            />
          </label>
        </div>
        <div className="copy-week-details" aria-live="polite">
          {/* one line for every message, so the note and the button below do not move */}
          {scheduleLoadError
            ? <p className="field-error">{scheduleLoadError}</p>
            : sameSourceAndTargetWeek
              ? <p className="field-error">Choose a different destination week.</p>
              // after a copy the old count stays until the new one arrives
              : scheduleLoading && !savedSlots.length
                ? <p>Loading saved schedules…</p>
                : <p>
                  {sourceWeekSlots.length
                    ? `${sourceWeekSlots.length} slot${sourceWeekSlots.length === 1 ? '' : 's'} will be copied from ${formatWeekRange(sourceWeekStart)}.`
                    : `No saved slots in ${formatWeekRange(sourceWeekStart)}.`}
                </p>}
          <p className="copy-week-note">The destination week must not have started. Existing slots are replaced; weeks with bookings cannot be copied over.</p>
        </div>
        <Button
          className="submit-button copy-week-submit"
          type="primary"
          htmlType="button"
          loading={isCopyingWeek}
          disabled={scheduleLoading || Boolean(scheduleLoadError) || isCopyingWeek || !sourceWeekSlots.length || sameSourceAndTargetWeek}
          onClick={copyWeeklySchedule}
        >
          Copy week
        </Button>
      </section>

      <Modal
        className="copy-week-confirm-modal"
        open={copyConfirmOpen}
        onCancel={closeCopyConfirmation}
        aria-label="Confirm weekly schedule copy"
        footer={null}
        centered
        width={540}
        closable={!isCopyingWeek}
        mask={{ closable: !isCopyingWeek }}
        keyboard={!isCopyingWeek}
        destroyOnHidden
      >
        <div className="copy-week-modal-content">
          <div className="copy-week-modal-heading">
            <span className="copy-week-modal-icon" aria-hidden="true">↻</span>
            <div>
              <p className="eyebrow">WEEKLY SCHEDULE</p>
              <h2>Copy this schedule?</h2>
            </div>
          </div>
          <p className="copy-week-modal-intro">
            Review the source and destination before applying this schedule.
          </p>
          <div className="copy-week-route" aria-label="Schedule copy dates">
            <div className="copy-week-route-card">
              <span className="copy-week-route-label">FROM</span>
              <strong>{formatWeekRange(sourceWeekStart)}</strong>
              <span>{sourceWeekSlots.length} source slot{sourceWeekSlots.length === 1 ? '' : 's'}</span>
            </div>
            <span className="copy-week-route-arrow" aria-hidden="true">→</span>
            <div className="copy-week-route-card copy-week-route-destination">
              <span className="copy-week-route-label">TO</span>
              <strong>{formatWeekRange(targetWeekStart)}</strong>
              <span>{targetWeekSlotCount ? `${targetWeekSlotCount} saved slot${targetWeekSlotCount === 1 ? '' : 's'} will be replaced` : 'No saved slots yet'}</span>
            </div>
          </div>
          <div className="copy-week-modal-warning">
            <span className="copy-week-warning-icon" aria-hidden="true">!</span>
            <div>
              <strong>The destination schedule will be replaced</strong>
              <p>Existing slots and table layouts will be overwritten. Copying is blocked if the week has bookings.</p>
            </div>
          </div>
          {/* a line kept for the error, so the buttons do not move when it appears */}
          <p className="field-error copy-week-modal-error" role="alert">{copyWeekError}</p>
          <div className="copy-week-modal-actions">
            <Button className="copy-week-cancel-button" onClick={closeCopyConfirmation} disabled={isCopyingWeek}>
              Cancel
            </Button>
            <Button
              className="submit-button copy-week-confirm-button"
              type="primary"
              loading={isCopyingWeek}
              onClick={confirmCopyWeeklySchedule}
            >
              Confirm copy
            </Button>
          </div>
        </div>
      </Modal>

      <Modal title="Define a new service time" open={newTimeOpen} onCancel={() => setNewTimeOpen(false)} footer={null} destroyOnHidden>
        <Form form={newTimeForm} layout="vertical" onFinish={createTime}>
          <Form.Item name="startTime" label="Starting time" rules={[{ required: true }]}>
            <TimePicker className="mh-control" format="HH:mm" />
          </Form.Item>
          <Form.Item
            name="endTime"
            label="Ending time"
            rules={[{ required: true }, ({ getFieldValue }) => ({
              validator(_, value) {
                const start = getFieldValue('startTime');
                return !start || !value || value.isAfter(start)
                  ? Promise.resolve()
                  : Promise.reject(new Error('End time must be later than start time.'));
              },
            })]}
          >
            <TimePicker className="mh-control" format="HH:mm" />
          </Form.Item>
          <Form.Item name="mealType" label="Meal type" rules={[{ required: true }]}>
            <Select options={['Lunch', 'Dinner', 'Snack'].map(value => ({ value, label: value }))} />
          </Form.Item>
          <Button type="primary" htmlType="submit">Create service time</Button>
        </Form>
      </Modal>

      <Modal title="Define a new table" open={newTableOpen} onCancel={() => setNewTableOpen(false)} footer={null} destroyOnHidden>
        <Form form={newTableForm} layout="vertical" onFinish={createTable}>
          <Form.Item name="tableNumber" label="Table number" rules={[{ required: true }, { whitespace: true, message: 'Enter a table number.' }]}>
            <Input placeholder="e.g. T10" />
          </Form.Item>
          <Form.Item name="capacity" label="Fixed seats" rules={[{ required: true }]}>
            <InputNumber min={1} step={1} className="mh-control" />
          </Form.Item>
          <Form.Item name="location" label="Location (optional)">
            <Input placeholder="e.g. Terrace" />
          </Form.Item>
          <Button type="primary" htmlType="submit">Create table</Button>
        </Form>
      </Modal>
    </main>
  );
}

export default EmployeeSlotConfigPage;
