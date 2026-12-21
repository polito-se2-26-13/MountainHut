import { cloneElement, useEffect, useMemo, useState } from 'react';
import { AutoComplete, Button, DatePicker, Form, Input, InputNumber, Modal, Select, TimePicker } from 'antd';
import enGB from 'antd/es/date-picker/locale/en_GB';
import dayjs from 'dayjs';
import 'dayjs/locale/en-gb';
import { Navigate } from 'react-router';
import { apiRequest } from '../api/api.js';
import { useAuth } from '../auth/AuthContext.jsx';
import FormMessage from '../components/FormMessage.jsx';
import { DATE_INPUT_FORMATS, formatDate, formatSlotLabel, formatWeekRange, getSlotId, localDateString, mondayOfWeek, normalizeSlots } from '../utils/slots.js';

const staffRoles = new Set(['Employee', 'Warden']);

// in a calendar of weeks the chosen day gets a class of its own, so it stays brown in its cream week
const markChosenDay = chosen => (current, info) => (info.type === 'week' && chosen?.isSame(current, 'day')
  ? cloneElement(info.originNode, { className: `${info.originNode.props.className} week-chosen-day` })
  : info.originNode);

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

function slotCount(count) {
  return `${count} service time${count === 1 ? '' : 's'}`;
}

function EmployeeSlotConfigPage() {
  const { session } = useAuth();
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
  const [savedSlots, setSavedSlots] = useState([]);
  const [scheduleLoading, setScheduleLoading] = useState(true);
  const [scheduleLoadError, setScheduleLoadError] = useState('');
  const [scheduleReloadKey, setScheduleReloadKey] = useState(0);
  // any day of the week to copy, chosen on a calendar like the week the copy goes to
  const [sourceDay, setSourceDay] = useState('');
  // any day of the week the copy goes to, next Monday unless chosen otherwise
  const [targetDay, setTargetDay] = useState(() => mondayOfWeek(localDateString()).add(7, 'day').format('YYYY-MM-DD'));
  const [copyConfirmOpen, setCopyConfirmOpen] = useState(false);
  const [isCopyingWeek, setIsCopyingWeek] = useState(false);
  const [copyWeekError, setCopyWeekError] = useState('');
  // how the last copy went, next to Copy week until the weeks change
  const [copyDone, setCopyDone] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  // the error of the slot form stays next to Save until something in the form changes
  const [formError, setFormError] = useState('');
  // the confirmation next to Save, in the line of the errors
  const [formDone, setFormDone] = useState('');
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
      if (active) setFormError(error.message || 'Could not load service times and tables.');
    }).finally(() => { if (active) setTablesLoaded(true); });
    return () => { active = false; };
  }, [session]);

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
      if (active) setFormError(error.message || 'Could not load the service times saved on this date.');
    }).finally(() => { if (active) setIsLoading(false); });
    return () => { active = false; };
  }, [session, slotDate, scheduleReloadKey]);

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
    }).finally(() => {
      if (active) setScheduleLoading(false);
    });
    return () => { active = false; };
  }, [session, scheduleReloadKey]);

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
  // saved slots with tables to reuse (MH-02, PO #17), the closest to the chosen date first, an earlier day before a later one
  const sourceSlots = useMemo(() => timeSlots
    .filter(slot => !slot.isDraft && slot.date && slot.tableCount !== 0)
    .map(slot => ({ slot, distance: Math.abs(dayjs(slot.date).diff(dayjs(slotDate), 'day')), later: slot.date > slotDate }))
    .sort((a, b) => a.distance - b.distance || a.later - b.later || a.slot.startTime.localeCompare(b.slot.startTime))
    .map(item => item.slot), [timeSlots, slotDate]);
  // the menu: the week before the chosen day and the day itself, by day, plus the slot the tables came from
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
          ? `${formatSlotLabel(slot)} with ${slot.tableCount} ${slot.tableCount === 1 ? 'table' : 'tables'}`
          : formatSlotLabel(slot),
        search: `${formatDate(slot.date)} ${formatSlotLabel(slot)}`,
      });
    }
    return [...days.values()];
  }, [sourceSlots, slotDate, selectedSourceSlotId]);
  const selectedTables = tables.filter(table => selectedTableIds.includes(String(table.id)));
  const totalCapacity = selectedTables.reduce((total, table) => total + table.capacity, 0);
  const chosenText = selectedTables.length
    ? `${selectedTables.length} ${selectedTables.length === 1 ? 'table' : 'tables'} chosen, ${totalCapacity} seats`
    : 'No tables chosen';
  // the tables shown under their area, in the order the areas first appear
  const tableAreas = [...new Set(tables.map(areaOf))];
  // the areas typed so far, offered when a new table is defined
  const knownAreas = [...new Set(tables.map(table => (table.location || '').trim()).filter(Boolean))];
  // the saved slots of every week, by its Monday
  const slotsByWeek = useMemo(() => {
    const weeks = new Map();
    for (const slot of savedSlots) {
      const monday = mondayOfWeek(slot.date).format('YYYY-MM-DD');
      if (!weeks.has(monday)) weeks.set(monday, []);
      weeks.get(monday).push(slot);
    }
    return weeks;
  }, [savedSlots]);
  const sourceWeek = sourceDay ? mondayOfWeek(sourceDay).format('YYYY-MM-DD') : '';
  const sourceWeekSlots = slotsByWeek.get(sourceWeek) ?? [];
  // the same object until the day changes, as for the date of the slot
  const sourceDayValue = useMemo(() => (sourceDay ? dayjs(sourceDay) : null), [sourceDay]);
  const targetDayValue = useMemo(() => (targetDay ? dayjs(targetDay) : null), [targetDay]);
  const targetWeek = targetDay ? mondayOfWeek(targetDay).format('YYYY-MM-DD') : '';
  // the saved slots the copy deletes in the destination week
  const targetWeekSlotCount = slotsByWeek.get(targetWeek)?.length ?? 0;
  const savedWeeksLoading = scheduleLoading && !savedSlots.length;
  const nextMonday = mondayOfWeek(localDateString()).add(7, 'day');
  function chooseSourceDay(day) {
    setSourceDay(day);
    setCopyDone('');
    // a week is not copied onto itself
    if (day && mondayOfWeek(day).format('YYYY-MM-DD') === targetWeek) setTargetDay('');
  }

  if (!session?.isAuthenticated || !staffRoles.has(session.userProfile.role)) return <Navigate to="/login" replace />;

  function copyWeeklySchedule() {
    setCopyWeekError('');
    setCopyDone('');
    setCopyConfirmOpen(true);
  }

  function closeCopyConfirmation() {
    if (isCopyingWeek) return;
    setCopyConfirmOpen(false);
    setCopyWeekError('');
  }

  function buildCopyWeekPayload() {
    return sourceWeekSlots.map(slot => ({
      date: dayjs(targetWeek)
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
      setCopyDone(`${response.slotAdded} service time${response.slotAdded === 1 ? '' : 's'} copied to ${formatWeekRange(targetWeek)}.`);
      setCopyConfirmOpen(false);
      setScheduleReloadKey(current => current + 1);
      // the copied slots can now give their tables to the next ones, as after a save
      const times = await apiRequest('/slots/times', { headers: { Authorization: `Bearer ${session.token}` } });
      setTimeSlots(current => [...(Array.isArray(times) ? times : []), ...current.filter(slot => slot.isDraft)]);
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
      newTimeForm.setFields([{ name: 'startTime', errors: ['This time overlaps a service time already saved on this date.'] }]);
      return;
    }
    setTimeSlots(current => [...current, draftSlot]);
    setSelectedTimeId(String(draftSlot.id));
    setNewTimeOpen(false);
    newTimeForm.resetFields();
    setFormError(''); setFormDone('Service time added, save to keep it.');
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
    setFormError(''); setFormDone('Table added, save to keep it.');
  }

  // a service time starts from the tables it had the last time it was saved, on any day: the employee only checks them
  function chooseTime(id) {
    setFormError(''); setFormDone('');
    setSelectedTimeId(id);
    const chosen = timeSlots.find(slot => String(slot.id) === String(id));
    const key = slot => `${slot.startTime}-${slot.endTime}-${slot.mealType ?? ''}`;
    // the last day before the chosen one with this time; only when there is none, the closest day after it
    const same = chosen ? sourceSlots.filter(slot => key(slot) === key(chosen)) : [];
    const lastTime = same.filter(slot => slot.date < slotDate).sort((a, b) => b.date.localeCompare(a.date))[0] ?? same[0];
    if (lastTime) void applyTablesOf(lastTime);
  }

  // the tables of a saved slot become the selection, by their exact saved name, never an unsaved table of this page
  async function applyTablesOf(source) {
    if (!source) return;
    setFormError(''); setFormDone('');
    setSelectedSourceSlotId(String(source.id));
    const auth = { headers: { Authorization: `Bearer ${session.token}` } };
    try {
      const saved = normalizeSlots(await apiRequest(`/slots?date=${encodeURIComponent(source.date)}`, auth));
      const names = (saved.find(slot => String(getSlotId(slot)) === String(source.id))?.tables ?? []).map(table => table.tableNumber);
      if (!names.length) { setFormError('That service time has no tables, so the selection stays as it is.'); return; }
      let known = tables.filter(table => !table.isDraft);
      if (names.some(name => !known.some(table => table.tableNumber === name))) {
        // a table added by a colleague after this page was opened
        known = await apiRequest('/slots/tables', auth);
        setTables(current => [...known, ...current.filter(table => table.isDraft)]);
      }
      const ids = known.filter(table => names.includes(table.tableNumber)).map(table => String(table.id));
      setSelectedTableIds(ids);
      if (ids.length < names.length) setFormError(`${names.length - ids.length} of its tables could not be found, check the selection.`);
    } catch (error) { setFormError(error.message || 'Could not read the tables of that service time.'); }
  }

  async function handleSubmit() {
    setFormError(''); setFormDone('');
    const selectedTime = timeSlots.find(slot => String(slot.id) === String(selectedTimeId));
    if (!selectedTime) { setFormError('Choose a defined service time first.'); return; }
    if (!selectedTables.length) { setFormError('Select at least one table for this service time.'); return; }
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
      setFormDone(`Saved for ${formatDate(slotDate)}.`);
      const savedForDate = normalizeSlots(await apiRequest(`/slots?date=${encodeURIComponent(slotDate)}`, { headers: { Authorization: `Bearer ${session.token}` } }));
      setCopySourceOptions(savedForDate);
      // the week to copy counts it too
      setSavedSlots(current => [...current.filter(slot => slot.date !== slotDate), ...savedForDate]);
      // the slot just saved can now give its tables to the next ones
      const times = await apiRequest('/slots/times', { headers: { Authorization: `Bearer ${session.token}` } });
      setTimeSlots(current => [...(Array.isArray(times) ? times : []), ...current.filter(slot => slot.isDraft)]);
      setSelectedSourceSlotId('');
      // the saved time is now greyed out, so it does not stay selected
      setSelectedTimeId('');
    } catch (error) { setFormError(error.message || 'Could not save this service time.'); }
    finally { setIsSaving(false); }
  }

  return (
    <main className="page slot-page">
      <header className="slot-page-header">
        <div>
          <h1>Times &amp; tables</h1>
          <p className="form-intro">Open a time on a day and choose the tables it uses.</p>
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
                onChange={date => { setSlotDate(date ? date.format('YYYY-MM-DD') : ''); setFormError(''); setFormDone(''); }}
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
            {/* the total next to the tables while they are chosen */}
            <p className="tables-chosen" aria-live="polite">{chosenText}</p>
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
                return slot ? `${formatSlotLabel(slot)} on ${formatDate(slot.date)}` : value;
              }}
              // while the saved times load it does not say there are none
              placeholder={sourceGroups.length || !tablesLoaded ? 'Choose one of the week before' : 'None saved in the week before'}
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
                    onClick={() => { setSelectedTableIds(current => selected ? current.filter(other => other !== id) : [...current, id]); setFormError(''); setFormDone(''); }}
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
              onClick={() => { setSelectedTableIds([]); setFormError(''); setFormDone(''); }}
              disabled={!selectedTableIds.length}
            >
              Clear selection
            </Button>
            <Button className="add-table-button" htmlType="button" onClick={() => setNewTableOpen(true)}>+ New table</Button>
          </div>
          {/* Save at the bottom of its panel, like Copy week in the next one */}
          <footer className="slot-form-footer">
            {/* always there, empty without an error, so Save does not move when one appears */}
            <FormMessage error={formError} done={formDone} />
            <Button className="submit-button save-slot-button" type="primary" htmlType="submit" loading={isSaving}>Save</Button>
          </footer>
        </section>
      </Form>

      <section className="slot-panel copy-week-panel" aria-labelledby="copy-week-title">
        <div className="section-heading">
          <div><h2 id="copy-week-title">Copy a whole week</h2></div>
        </div>
        <div className="copy-week-grid">
          <label className="form-field">
            <span>Week to copy</span>
            <DatePicker
              className="mh-control"
              // the calendar lights up the whole week under the mouse and the one chosen, without week numbers
              picker="week"
              showWeek={false}
              format={DATE_INPUT_FORMATS}
              locale={enGB}
              value={sourceDayValue}
              cellRender={markChosenDay(sourceDayValue)}
              placeholder="Choose a week"
              // only the weeks with saved service times can be chosen
              disabledDate={date => !slotsByWeek.has(mondayOfWeek(date).format('YYYY-MM-DD'))}
              onChange={date => chooseSourceDay(date ? date.format('YYYY-MM-DD') : '')}
            />
            <small className="field-hint">
              {savedWeeksLoading ? 'Loading the saved weeks…' : scheduleLoadError ? 'Could not load the saved weeks' : sourceWeek ? `${formatWeekRange(sourceWeek)}, ${slotCount(sourceWeekSlots.length)}` : slotsByWeek.size ? 'Any day of a week with saved service times' : 'No service times saved yet'}
            </small>
          </label>
          <label className="form-field">
            <span>Into the week of</span>
            <DatePicker
              className="mh-control"
              picker="week"
              showWeek={false}
              format={DATE_INPUT_FORMATS}
              // British English only here, so the rows of the calendar go from Monday to Sunday like the weeks copied
              locale={enGB}
              value={targetDayValue}
              cellRender={markChosenDay(targetDayValue)}
              placeholder="Choose a week"
              // a week that has started cannot be replaced, and a week is not copied onto itself
              disabledDate={date => date.isBefore(nextMonday, 'day') || mondayOfWeek(date).format('YYYY-MM-DD') === sourceWeek}
              onChange={date => { setTargetDay(date ? date.format('YYYY-MM-DD') : ''); setCopyDone(''); }}
            />
            <small className="field-hint">
              {targetWeek
                ? `${formatWeekRange(targetWeek)}, ${targetWeekSlotCount ? `${slotCount(targetWeekSlotCount)} will be replaced` : 'no service times yet'}`
                : 'Any day of a week that has not started'}
            </small>
          </label>
        </div>
        <footer className="copy-week-footer">
          {/* after a copy its result takes the place of the hint, next to the button */}
          <span className={copyDone ? 'form-done' : undefined} role="status">{copyDone || 'Every day goes to the same day of the other week, with its times and tables.'}</span>
          <Button
            className="submit-button save-slot-button"
            type="primary"
            htmlType="button"
            disabled={!sourceWeek || !targetWeek || !sourceWeekSlots.length || scheduleLoading}
            onClick={copyWeeklySchedule}
          >
            Copy week
          </Button>
        </footer>
      </section>

      <Modal
        open={copyConfirmOpen}
        title="Copy a week"
        onCancel={closeCopyConfirmation}
        footer={[
          <Button key="keep" onClick={closeCopyConfirmation} disabled={isCopyingWeek}>
            Cancel
          </Button>,
          <Button key="copy" type="primary" loading={isCopyingWeek} onClick={confirmCopyWeeklySchedule}>
            Copy week
          </Button>,
        ]}
      >
        <div className="confirm-window">
          <div className="change-booking-summary">
            <span>
              <strong>Week to copy</strong>
              {sourceWeek && formatWeekRange(sourceWeek)}
              <small>{slotCount(sourceWeekSlots.length)}</small>
            </span>
            <span>
              <strong>Into the week</strong>
              {targetWeek && formatWeekRange(targetWeek)}
              <small>{targetWeekSlotCount ? `${slotCount(targetWeekSlotCount)} replaced` : 'No service times yet'}</small>
            </span>
          </div>
          <p>The service times saved now in the second week are deleted and replaced by the copy. A week with bookings cannot be replaced.</p>
          {/* a line kept for the error, so the buttons do not move when it appears */}
          <p className="field-error confirm-window-error" role="alert">{copyWeekError}</p>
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
