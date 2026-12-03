import dayjs from 'dayjs'

// one way to write a day in every page: Tue 8 Dec 2026
export const DATE_FORMAT = 'ddd D MMM YYYY'
// a picker shows 8 Dec 2026 and also takes a typed 2026-12-08 or 08/12/2026;
// no weekday there, because antd cannot read a typed ddd back and then never calls onChange
export const DATE_INPUT_FORMATS = ['D MMM YYYY', 'YYYY-MM-DD', 'DD/MM/YYYY']

export function formatDate(date) {
  return date ? dayjs(date).format(DATE_FORMAT) : ''
}

// 12:00 – 13:30, without the seconds a time may carry
export function formatTimeRange(start, end) {
  return `${start.slice(0, 5)} – ${end.slice(0, 5)}`
}

// GET /api/slots answers with a list of SlotDetail, in camelCase
export function normalizeSlots(response) {
  return Array.isArray(response) ? response : []
}

export function getSlotId(slot) {
  return slot.slotId
}

export function getSlotStart(slot) {
  return slot.startTime
}

export function getSlotEnd(slot) {
  return slot.endTime
}

// Dinner 19:00 – 20:30, the meal first as on a menu board; only the times when the slot has no meal
export function formatSlotLabel(slot) {
  return `${slot.mealType ? `${slot.mealType} ` : ''}${formatTimeRange(slot.startTime, slot.endTime)}`
}

// today in the browser's time zone, as YYYY-MM-DD (toISOString alone would give the UTC day)
export function localDateString() {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}

// only a hint for the page: the server checks the deadline in Europe/Rome time and decides
export function isAtLeast(date, time, ms) {
  return Date.parse(`${date}T${time}`) - Date.now() >= ms
}
