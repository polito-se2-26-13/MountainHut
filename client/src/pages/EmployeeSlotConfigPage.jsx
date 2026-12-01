import { useEffect, useMemo, useState } from 'react';
import { Button, DatePicker, Form, Input, InputNumber, Modal, Select, TimePicker } from 'antd';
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
      setSelectedSourceSlotId('');
      setSelectedTableIds([]);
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
  const selectedTables = tables.filter(table => selectedTableIds.includes(String(table.id)));
  const totalCapacity = selectedTables.reduce((total, table) => total + table.capacity, 0);
  // the tables shown under their area, in the order the areas first appear
  const tableAreas = [...new Set(tables.map(areaOf))];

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
      notify(`Saved for ${formatDate(slotDate)}.`, 'success');
      const savedSlots = await apiRequest(`/slots?date=${encodeURIComponent(slotDate)}`, { headers: { Authorization: `Bearer ${session.token}` } });
      setCopySourceOptions(normalizeSlots(savedSlots));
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
                onChange={setSelectedTimeId}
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
          <div className="copy-toolbar">
            <label className="form-field copy-select-field">
              <span>Copy table selection from a saved slot</span>
              <Select
                className="mh-control"
                value={selectedSourceSlotId || undefined}
                placeholder={copySourceOptions.length ? 'Choose a saved time slot' : 'No saved slots for this date'}
                onChange={setSelectedSourceSlotId}
                disabled={isLoading || !copySourceOptions.length}
                options={copySourceOptions.map(slot => ({ value: String(getSlotId(slot)), label: `${formatDate(slot.date)} ${formatSlotLabel(slot)}` }))}
              />
            </label>
            <Button className="secondary-button copy-button" htmlType="button" onClick={copyTables} disabled={isLoading || !copySourceOptions.length}>
              Copy table selection
            </Button>
          </div>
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
            <Input placeholder="e.g. Terrace" />
          </Form.Item>
          <Button type="primary" htmlType="submit">Create table</Button>
        </Form>
      </Modal>
    </main>
  );
}

export default EmployeeSlotConfigPage;
