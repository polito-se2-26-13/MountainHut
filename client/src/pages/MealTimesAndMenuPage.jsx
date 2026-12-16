import { useEffect, useMemo, useRef, useState } from 'react'
import { CalendarOutlined } from '@ant-design/icons'
import { Button, Calendar, Popover, Tag } from 'antd'
import dayjs from 'dayjs'
import { Link, useNavigate } from 'react-router'
import { apiRequest } from '../api/api.js'
import { useAuth } from '../auth/AuthContext.jsx'
import DishDetailModal from '../components/DishDetailModal.jsx'
import FormattedText from '../components/FormattedText.jsx'
import { courseRank } from '../utils/courses.js'
import { formatDate, formatTimeRange, getSlotEnd, getSlotId, getSlotStart, isAtLeast, localDateString } from '../utils/slots.js'

const TWO_HOURS_MS = 2 * 60 * 60 * 1000
const getArray = (value, ...keys) => {
  if (Array.isArray(value)) return value
  for (const key of keys) if (Array.isArray(value?.[key])) return value[key]
  return []
}
const getRef = (slot, kind) => {
  const refs = kind === 'FIXED'
    ? [slot.fixedMenu, slot.fixed_menu, slot.fixedMenuId, slot.fixed_menu_id, slot.fixedMenu?.id]
    : [slot.alacarteMenu, slot.aLaCarteMenu, slot.alacarte_menu, slot.alacarteMenuId, slot.aLaCarteMenuId, slot.alacarte_menu_id, slot.alacarteMenu?.id, slot.aLaCarteMenu?.id]
  const ref = refs.find((value) => value != null)
  return typeof ref === 'object' ? ref.id : ref
}
const menuDishId = (dish) => Number(typeof dish === 'object' ? dish.id ?? dish.dishId : dish)
const imagePath = (dish) => dish?.image?.id || dish?.imageId ? `/api/images/${dish.image?.id ?? dish.imageId}` : ''
const pluralSeats = (count) => `${count} ${count === 1 ? 'seat' : 'seats'} available`
// the seven days of the strip, from its first one
const weekDays = (start) => Array.from({ length: 7 }, (_, index) => dayjs(start).add(index, 'day').format('YYYY-MM-DD'))
// what a day of the strip shows: its meals in the order they are served, and whether some time already has its menu
function dayInfo(response) {
  const daySlots = (Array.isArray(response) ? response : []).slice().sort((a, b) => String(a.start_time).localeCompare(String(b.start_time)))
  return { meals: [...new Set(daySlots.map((slot) => slot.meal_type).filter(Boolean))], menu: daySlots.some((slot) => getRef(slot, 'FIXED') != null || getRef(slot, 'ALACARTE') != null) }
}

function MealTimesAndMenuPage() {
  const { session } = useAuth()
  const navigate = useNavigate()
  const today = localDateString()
  const [selectedDate, setSelectedDate] = useState(today)
  const [weekStart, setWeekStart] = useState(today)
  const [weekInfo, setWeekInfo] = useState({})
  const [calendarOpen, setCalendarOpen] = useState(false)
  // the days of the strip already asked for, so each one is asked once
  const askedDays = useRef(new Set())
  const [slots, setSlots] = useState([])
  const [menusById, setMenusById] = useState({})
  const [dishesById, setDishesById] = useState({})
  const [mealFilter, setMealFilter] = useState('ALL')
  const [selectedDish, setSelectedDish] = useState(null)
  const [dishContext, setDishContext] = useState('ALACARTE')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let active = true
    async function loadDay() {
      setLoading(true); setError(''); setSelectedDish(null)
      try {
        const query = new URLSearchParams({ date: selectedDate })
        const response = await apiRequest(`/slots/availability?${query.toString()}`)
        const daySlots = (Array.isArray(response) ? response : []).map((slot) => ({
          ...slot,
          slotId: slot.slot_id,
          startTime: slot.start_time,
          endTime: slot.end_time,
          mealType: slot.meal_type,
          remainingSeats: slot.remaining_seats,
          totalCapacity: slot.total_capacity,
        })).sort((a, b) => getSlotStart(a).localeCompare(getSlotStart(b)))
        const menuIds = [...new Set(daySlots.flatMap((slot) => [getRef(slot, 'FIXED'), getRef(slot, 'ALACARTE')]).filter((id) => id != null).map(Number))]
        const menuResults = await Promise.all(menuIds.map(async (id) => {
          try { return await apiRequest(`/menus/${encodeURIComponent(id)}`) }
          catch { return { id, unavailable: true } }
        }))
        const menus = Object.fromEntries(menuResults.map((menu) => [String(menu.id), menu]))
        const ids = [...new Set(menuResults.flatMap((menu) => getArray(menu.dishes).map(menuDishId)).filter(Number.isFinite))]
        let dishResults = []
        if (ids.length) {
          const result = await apiRequest('/menus/dishes/search', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(ids) })
          dishResults = getArray(result, 'dishes', 'items')
        }
        if (active) { setSlots(daySlots); setMenusById(menus); setDishesById(Object.fromEntries(dishResults.map((dish) => [String(dish.id), dish]))) }
        // the chosen day fills its own button too
        askedDays.current.add(selectedDate)
        if (active) setWeekInfo((info) => ({ ...info, [selectedDate]: dayInfo(response) }))
      } catch (requestError) {
        if (active) { setSlots([]); setMenusById({}); setDishesById({}); setError(requestError.message || 'Meal times could not be loaded.') }
      } finally { if (active) setLoading(false) }
    }
    void loadDay()
    return () => { active = false }
  }, [selectedDate, reloadKey])

  // the API gives the times of one day, about half a second each: the other days of the strip are asked for
  // only once the chosen day is on the page, so they never make it wait
  useEffect(() => {
    if (loading) return
    const days = weekDays(weekStart).filter((day) => !askedDays.current.has(day))
    days.forEach((day) => askedDays.current.add(day))
    if (!days.length) return
    void Promise.allSettled(days.map((day) => apiRequest(`/slots/availability?date=${day}`))).then((results) => {
      setWeekInfo((info) => ({ ...info, ...Object.fromEntries(results.map((result, index) => [days[index], result.status === 'fulfilled' ? dayInfo(result.value) : null])) }))
    })
  }, [weekStart, loading])

  const mealTypes = useMemo(() => [...new Set(slots.map((slot) => slot.mealType).filter(Boolean))], [slots])
  const displayedSlots = mealFilter === 'ALL' ? slots : slots.filter((slot) => slot.mealType === mealFilter)
  const isHiker = session?.isAuthenticated && session.userProfile.role === 'Hiker'

  function chooseDay(day) {
    const value = day.format('YYYY-MM-DD')
    setSelectedDate(value)
    // the strip moves only for a day out of it, and it starts from today while the day is in the next seven
    if (!weekDays(weekStart).includes(value)) setWeekStart(dayjs(value).diff(dayjs(today), 'day') < 7 ? today : value)
    setCalendarOpen(false)
  }
  function bookSlot(slot) {
    const availabilitySearch = { date: selectedDate, slotId: String(getSlotId(slot)) }
    if (isHiker) {
      void navigate('/customer/book-table', { state: { availabilitySearch } })
    } else {
      void navigate('/login', { state: { availabilitySearch } })
    }
  }

  return <main className="page meal-times-page">
    <header className="booking-header"><div>
      {/* as on the free times: a visitor has no top bar, so the name of the hut on the photo leads home */}
      {!session?.isAuthenticated && <Link className="site-nav-brand" to="/" aria-label="MountainHut home"><img src="/logo.svg" alt="" />MountainHut</Link>}
      <h1>Meal times &amp; menus</h1><p className="form-intro">The service times of a day and what the kitchen serves at each one.</p>
    </div></header>
    {/* the days of a week as buttons, each with its meals and a mark when a menu is out, and a calendar for the other days */}
    <section className="meal-date-panel" aria-label="Choose a day">
      <div className="meal-week">{weekDays(weekStart).map((day) => {
        const info = weekInfo[day]
        const meals = info ? (info.meals.length ? info.meals.join(', ') : 'No service') : ''
        return <button type="button" key={day} className={day === selectedDate ? 'active' : ''} aria-pressed={day === selectedDate} aria-label={`${formatDate(day)}${meals ? `, ${meals}` : ''}${info?.menu ? ', menu out' : ''}`} onClick={() => setSelectedDate(day)}>
          <small>{day === today ? 'Today' : dayjs(day).format('ddd')}</small>
          <strong>{dayjs(day).format('D')}<span> {dayjs(day).format('MMM')}</span></strong>
          {/* the two lines are there while the week loads too, so the buttons keep their height */}
          <em>{meals || '\u00a0'}</em>
          <i className={info?.menu ? '' : 'empty'}>Menu</i>
        </button>
      })}</div>
      <Popover trigger="click" placement="bottomRight" open={calendarOpen} onOpenChange={setCalendarOpen}
        content={<Calendar className="meal-calendar" fullscreen={false} value={dayjs(selectedDate)} disabledDate={(day) => day.isBefore(dayjs(today), 'day')} onSelect={(day, { source }) => { if (source === 'date') chooseDay(day) }} />}>
        <Button className="meal-calendar-button" icon={<CalendarOutlined />} aria-label="Choose another day" />
      </Popover>
    </section>
    <section className="meal-results" aria-live="polite">
      <div className="meal-results-heading"><h2>Service times</h2></div>
      <div className="meal-filters"><button type="button" className={mealFilter === 'ALL' ? 'active' : ''} onClick={() => setMealFilter('ALL')}>All times <span>{slots.length}</span></button>{mealTypes.map((meal) => <button key={meal} type="button" className={mealFilter === meal ? 'active' : ''} onClick={() => setMealFilter(meal)}>{meal} <span>{slots.filter((slot) => slot.mealType === meal).length}</span></button>)}</div>
      {/* the times of the day before stay, dimmed, until the new ones arrive, so the page does not jump */}
      {loading && slots.length === 0 && <output className="availability-empty">Loading the service times…</output>}
      {!loading && Boolean(error) && <div className="meal-error" role="alert"><span>{error}</span><Button onClick={() => setReloadKey((key) => key + 1)}>Try again</Button></div>}
      {!loading && !error && displayedSlots.length === 0 && <output className="availability-empty">No service times on this day.</output>}
      {displayedSlots.length > 0 && <div className={`meal-slot-list${loading ? ' availability-updating' : ''}`} aria-busy={loading}>
        {displayedSlots.map((slot) => {
          const fixedId = getRef(slot, 'FIXED'); const alaId = getRef(slot, 'ALACARTE')
          const fixedMenu = fixedId != null ? menusById[String(fixedId)] : null
          const alaMenu = alaId != null ? menusById[String(alaId)] : null
          const remaining = slot.remainingSeats ?? slot.remaining_seats ?? slot.availableSeats ?? slot.available_seats
          const bookable = slot.status === 'OPEN' && Number(remaining) > 0 && isAtLeast(selectedDate, getSlotStart(slot), TWO_HOURS_MS)
          return <article className="meal-slot-card" key={getSlotId(slot)}>
            <header className="meal-slot-header"><div className="meal-time"><div><strong>{formatTimeRange(getSlotStart(slot), getSlotEnd(slot))}</strong><span>{slot.mealType || 'Service'}</span></div></div><div className="meal-slot-status">{slot.status !== 'OPEN' && <Tag className="status-closed">{slot.status || 'SCHEDULED'}</Tag>}{remaining != null && <span className="meal-seats">{pluralSeats(Number(remaining))}</span>}{bookable ? <Button type="primary" disabled={loading} onClick={() => bookSlot(slot)}>{isHiker ? 'Book a table' : 'Sign in to book'}</Button> : <span className="meal-slot-note">{bookingCaption(slot.status)}</span>}</div></header>
            <div className="meal-menu-columns">
              {fixedMenu && <MenuCard menu={fixedMenu} dishesById={dishesById} type="FIXED" onDishClick={(dish) => { setSelectedDish(dish); setDishContext('FIXED') }} />}
              {alaMenu && <MenuCard menu={alaMenu} dishesById={dishesById} type="ALACARTE" onDishClick={(dish) => { setSelectedDish(dish); setDishContext('ALACARTE') }} />}
              {!fixedMenu && !alaMenu && <p className="meal-not-published">The menu of this time is not out yet.</p>}
            </div>
          </article>
        })}
      </div>}
    </section>
    <DishDetailModal open={Boolean(selectedDish)} dish={selectedDish} context={dishContext} onClose={() => setSelectedDish(null)} />
  </main>
}

function MenuCard({ menu, dishesById, type, onDishClick }) {
  const ids = getArray(menu.dishes).map(menuDishId).filter(Number.isFinite)
  const grouped = {}
  for (const id of ids) {
    const dish = dishesById[String(id)]
    if (!dish) continue
    const category = dish.category || 'OTHER'
    if (!grouped[category]) grouped[category] = []
    grouped[category].push(dish)
  }
  const entries = Object.entries(grouped).sort(([a], [b]) => courseRank(a) - courseRank(b))
  // the empty squares keep the names in line only when some dish of the menu has a photo
  const photos = entries.some(([, dishes]) => dishes.some(imagePath))
  const fixed = type === 'FIXED'
  return <section className={`meal-menu-card ${fixed ? 'fixed' : 'alacarte'}`}>
    <div className="meal-menu-card-head"><div><h3>{menu.name}</h3><span className="meal-menu-label">{fixed ? 'Fixed price menu' : 'À la carte'}</span></div>{fixed && <strong className="fixed-price"><small>{menu.currency || 'EUR'}</small> {Number(menu.price || 0).toFixed(2)}<span>per person</span></strong>}</div>
    {menu.unavailable && <p className="menu-dishes-unavailable">This menu could not be loaded.</p>}
    {!menu.unavailable && <>
      {menu.notes && <FormattedText className="meal-menu-notes" text={menu.notes} />}
      {entries.length > 0 && entries.map(([category, dishes]) => <div className="meal-dish-group" key={category}><span className="dish-category-label">{category.replaceAll('_', ' ').toLowerCase()}</span><div className="meal-dish-list">{dishes.map((dish) => <button className={`meal-dish-row${photos ? '' : ' no-photo'}`} type="button" key={dish.id} onClick={() => onDishClick(dish)}>
        {imagePath(dish) ? <img src={imagePath(dish)} alt="" /> : photos && <span className="meal-dish-thumb-fallback" aria-hidden="true" />}
        <span className="meal-dish-copy"><strong>{dish.name}</strong><span className="meal-dish-tags">{(dish.allergenes || []).slice(0, 3).map((allergene) => <Tag key={allergene.id}>{allergene.name}</Tag>)}{(dish.allergenes || []).length > 3 && <small>+{dish.allergenes.length - 3}</small>}{!dish.allergenes?.length && <small>No allergens</small>}</span></span>
        {!fixed && <strong className="meal-dish-price">{dish.currency || 'EUR'} {Number(dish.price || 0).toFixed(2)}</strong>}
      </button>)}</div></div>)}
      {entries.length === 0 && <p className="menu-dishes-unavailable">The dishes of this menu are not out yet.</p>}
    </>}
  </section>
}

function bookingCaption(status) {
  if (status !== 'OPEN') return 'This service time is closed for booking.'
  return 'Online bookings close 2 hours before service.'
}

export default MealTimesAndMenuPage
