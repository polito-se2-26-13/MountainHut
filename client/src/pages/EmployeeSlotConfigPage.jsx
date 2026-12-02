import { useEffect, useMemo, useState } from 'react';
import { AutoComplete, Button, DatePicker, Form, Input, InputNumber, Modal, Select, TimePicker } from 'antd';
import dayjs from 'dayjs';
import { Navigate } from 'react-router';
import { apiRequest } from '../api/api.js';
import { useAuth } from '../auth/AuthContext.jsx';
import { useToast } from '../components/ToastProvider.jsx';
import { DATE_INPUT_FORMATS, formatDate, formatSlotLabel, getSlotId, localDateString, normalizeSlots } from '../utils/slots.js';

const staffRoles = new Set(['Employee', 'Warden']);

// times are "HH:MM", so comparing the strings compares the times
function overlaps(a, b) {
  return a.startTime < b.endTime && a.endTime > b.startTime;
}

function areaOf(table) {
  return table.location?.trim() || 'Other tables';
}

function keepEnterInField(event) {
  if (event.key === 'Enter' && event.target.closest('.ant-picker')) event.preventDefault();
}

function EmployeeSlotConfigPage() {
  const { session } = useAuth();
  const notify = useToast();
  const [slotDate, setSlotDate] = useState(localDateString());
  // the same object until the date changes: a new one at every render makes the picker drop what is being typed
  const slotDay = useMemo(() => (slotDate ? dayjs(slotDate) : null), [slotDate]);
  const [timeSlots, setTimeSlots] = useState([]);
  const [tables, setTables] = useState([]);
  // until the tables arrive the page says so, instead of "No tables yet"
  const [tablesLoaded, setTablesLoaded] = useState(false);
  const [selectedTimeId, setSelectedTimeId] = useState('');
  const [selectedTableIds, setSelectedTableIds] = useState([]);
  const [copySourceOptions, setCopySourceOptions] = useState([]);
  const [selectedSourceSlotId, setSelectedSourceSlotId] = useState('');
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
    }).finally(() => { if (active) setTablesLoaded(true); });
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
      // the chosen tables stay: preparing the next day often starts from the same ones
      setSelectedSourceSlotId('');
      setSelectedTimeId('');
    }).catch(error => {
      if (active) notify(error.message || 'Could not load the slots saved on this date.');
    }).finally(() => { if (active) setIsLoading(false); });
    return () => { active = false; };
  }, [session, slotDate, notify]);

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
  // the saved slots of every day whose tables can be reused (MH-02: "reused from previous slots", PO #17),
  // the closest to the chosen date first, an earlier day before a later one; a slot with no tables has nothing to give
  const sourceSlots = useMemo(() => timeSlots
    .filter(slot => !slot.isDraft && slot.date && slot.tableCount !== 0)
    .map(slot => ({ slot, distance: Math.abs(dayjs(slot.date).diff(dayjs(slotDate), 'day')), later: slot.date > slotDate }))
    .sort((a, b) => a.distance - b.distance || a.later - b.later || a.slot.startTime.localeCompare(b.slot.startTime))
    .map(item => item.slot), [timeSlots, slotDate]);
  // the menu shows only the week before the chosen day and the day itself, grouped by day, the closest day first,
  // each slot with its number of tables; the slot the tables came from is kept in it also when it is older
  const sourceGroups = useMemo(() => {
    const from = dayjs(slotDate).subtract(7, 'day').format('YYYY-MM-DD');
    const shown = sourceSlots
      .filter(slot => (slot.date >= from && slot.date <= slotDate) || String(slot.id) === String(selectedSourceSlotId))
      .sort((a, b) => b.date.localeCompare(a.date) || a.startTime.localeCompare(b.startTime));
    const days = new Map();
    for (const slot of shown) {
      if (!days.has(slot.date)) days.set(slot.date, { label: formatDate(slot.date), options: [] });
      days.get(slot.date).options.push({
        value: String(slot.id),
        // a server older than tableCount gives no number: then the line says only the time
        label: Number.isInteger(slot.tableCount)
          ? `${formatSlotLabel(slot)} · ${slot.tableCount} ${slot.tableCount === 1 ? 'table' : 'tables'}`
          : formatSlotLabel(slot),
        search: `${formatDate(slot.date)} ${formatSlotLabel(slot)}`,
      });
    }
    return [...days.values()];
  }, [sourceSlots, slotDate, selectedSourceSlotId]);
  const selectedTables = tables.filter(table => selectedTableIds.includes(String(table.id)));
  const totalCapacity = selectedTables.reduce((total, table) => total + table.capacity, 0);
  // the tables shown under their area, in the order the areas first appear
  const tableAreas = [...new Set(tables.map(areaOf))];
  // the areas typed so far, offered when a new table is defined
  const knownAreas = [...new Set(tables.map(table => (table.location || '').trim()).filter(Boolean))];

  if (!session?.isAuthenticated || !staffRoles.has(session.userProfile.role)) return <Navigate to="/login" replace />;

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
    // "terrace" or "Terrace " joins the existing Terrace instead of starting a second area
    const typedArea = (values.location || '').trim();
    const draftTable = {
      id: `draft-table-${Date.now()}`,
      tableNumber: values.tableNumber.trim(),
      capacity: values.capacity,
      location: knownAreas.find(area => area.toLowerCase() === typedArea.toLowerCase()) || typedArea,
      isDraft: true,
    };
    setTables(current => [...current, draftTable]);
    setSelectedTableIds(current => [...current, String(draftTable.id)]);
    setNewTableOpen(false);
    newTableForm.resetFields();
    notify('Table added to this unsaved configuration.', 'success');
  }

  // a service time starts from the tables it had the last time it was saved, on any day: the employee only checks them
  function chooseTime(id) {
    setSelectedTimeId(id);
    const chosen = timeSlots.find(slot => String(slot.id) === String(id));
    const key = slot => `${slot.startTime}-${slot.endTime}-${slot.mealType ?? ''}`;
    // the last day before the chosen one with this time; only when there is none, the closest day after it
    const same = chosen ? sourceSlots.filter(slot => key(slot) === key(chosen)) : [];
    const lastTime = same.filter(slot => slot.date < slotDate).sort((a, b) => b.date.localeCompare(a.date))[0] ?? same[0];
    if (lastTime) applyTablesOf(lastTime);
  }

  // the tables of a saved slot become the selection, matched by their exact name (the server does not tell
  // "T1" and "t1" apart, but the page lists the names as they were saved), never an unsaved table of this page
  async function applyTablesOf(source) {
    if (!source) return;
    setSelectedSourceSlotId(String(source.id));
    const auth = { headers: { Authorization: `Bearer ${session.token}` } };
    try {
      const saved = normalizeSlots(await apiRequest(`/slots?date=${encodeURIComponent(source.date)}`, auth));
      const names = (saved.find(slot => String(getSlotId(slot)) === String(source.id))?.tables ?? []).map(table => table.tableNumber);
      if (!names.length) { notify('That slot has no tables, so the selection stays as it is.'); return; }
      let known = tables.filter(table => !table.isDraft);
      if (names.some(name => !known.some(table => table.tableNumber === name))) {
        // a table added by a colleague after this page was opened
        known = await apiRequest('/slots/tables', auth);
        setTables(current => [...known, ...current.filter(table => table.isDraft)]);
      }
      const ids = known.filter(table => names.includes(table.tableNumber)).map(table => String(table.id));
      setSelectedTableIds(ids);
      if (ids.length < names.length) notify(`${names.length - ids.length} of its tables could not be found, check the selection.`);
    } catch (error) { notify(error.message || 'Could not read the tables of that slot.'); }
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
      notify(`Saved for ${formatDate(slotDate)}.`, 'success');
      const savedSlots = await apiRequest(`/slots?date=${encodeURIComponent(slotDate)}`, { headers: { Authorization: `Bearer ${session.token}` } });
      setCopySourceOptions(normalizeSlots(savedSlots));
      // the slot just saved can now give its tables to the next ones
      const times = await apiRequest('/slots/times', { headers: { Authorization: `Bearer ${session.token}` } });
      setTimeSlots(current => [...(Array.isArray(times) ? times : []), ...current.filter(slot => slot.isDraft)]);
      setSelectedSourceSlotId('');
      // the saved time is now greyed out, so it does not stay selected
      setSelectedTimeId('');
    } catch (error) { notify(error.message || 'Could not save this time slot.'); }
    finally { setIsSaving(false); }
  }

  return (
    <main className="page slot-page">
      <header className="slot-page-header">
        <div>
          <h1>Times &amp; tables</h1>
          <p className="form-intro">Open a time on a day and choose the tables it uses.</p>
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
          </div>
          <div className="slot-form-grid">
            <label className="form-field">
              <span>Date <span className="required-mark">*</span></span>
              <DatePicker
                className="mh-control"
                format={DATE_INPUT_FORMATS}
                value={slotDay}
                disabledDate={date => date.isBefore(dayjs(localDateString()), 'day')}
                onChange={date => setSlotDate(date ? date.format('YYYY-MM-DD') : '')}
                allowClear={false}
              />
            </label>
            <label className="form-field">
              <span>Service time <span className="required-mark">*</span></span>
              <Select
                className="mh-control"
                value={selectedTimeId || undefined}
                placeholder={isLoading ? 'Loading service times…' : 'Choose a service time'}
                onChange={chooseTime}
                loading={isLoading}
                options={availableTimeSlots.map(slot => ({
                  value: String(slot.id),
                  label: formatSlotLabel(slot),
                  // greyed out when it overlaps a slot already saved on this date: the backend refuses it,
                  // and the same times would only save that slot again (changing a slot is MH-19)
                  disabled: copySourceOptions.some(saved => overlaps(slot, saved)),
                }))}
              />
            </label>
            <div className="form-field slot-definition-action">
              <span aria-hidden="true">&nbsp;</span>
              <Button className="add-table-button define-slot-button" htmlType="button" onClick={() => setNewTimeOpen(true)}>
                + New service time
              </Button>
            </div>
          </div>
        </section>

        <section className="slot-panel" aria-labelledby="tables-title">
          <div className="section-heading">
            <div><span className="section-step">02</span><h2 id="tables-title">Tables</h2></div>
          </div>
          <label className="form-field slot-source-field">
            <span>Start from the tables of</span>
            <Select
              className="mh-control"
              showSearch
              filterOption={(typed, option) => (option.search || '').toLowerCase().includes(typed.toLowerCase())}
              value={selectedSourceSlotId || undefined}
              // the chosen slot is shown with its day, which in the menu is the title of the group
              labelRender={({ value }) => {
                const slot = sourceSlots.find(item => String(item.id) === String(value));
                return slot ? `${formatDate(slot.date)} ${formatSlotLabel(slot)}` : value;
              }}
              placeholder={sourceGroups.length ? 'Choose a slot of the week before' : 'No saved slots in the week before'}
              onChange={id => applyTablesOf(sourceSlots.find(slot => String(slot.id) === String(id)))}
              disabled={!sourceGroups.length}
              options={sourceGroups}
            />
          </label>
          {tables.length ? <fieldset className="table-list" aria-label="Defined tables">
            {tableAreas.map(area => <div className="table-area" key={area}>
              <h3 className="table-area-title">{area}</h3>
              <div className="table-area-cards">
                {tables.filter(table => areaOf(table) === area).map(table => {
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
                    <span>{table.capacity} seats</span>
                  </button>;
                })}
              </div>
            </div>)}
          </fieldset> : <div className="empty-tables" aria-busy={!tablesLoaded}>
            {tablesLoaded
              ? <><strong>No tables yet</strong><span>Add one with + New table.</span></>
              : <span>Loading tables…</span>}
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
            <Button className="add-table-button" htmlType="button" onClick={() => setNewTableOpen(true)}>+ New table</Button>
          </div>
        </section>

        <footer className="slot-form-footer">
          <span>{selectedTables.length} {selectedTables.length === 1 ? 'table' : 'tables'} · {totalCapacity} seats</span>
          <Button className="submit-button save-slot-button" type="primary" htmlType="submit" loading={isSaving}>Save</Button>
        </footer>
      </Form>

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
          <Form.Item name="location" label="Area (optional)">
            <AutoComplete
              placeholder="e.g. Terrace"
              options={knownAreas.map(area => ({ value: area }))}
              filterOption={(typed, option) => option.value.toLowerCase().includes(typed.toLowerCase())}
            />
          </Form.Item>
          <Button type="primary" htmlType="submit">Create table</Button>
        </Form>
      </Modal>
    </main>
  );
}

export default EmployeeSlotConfigPage;
