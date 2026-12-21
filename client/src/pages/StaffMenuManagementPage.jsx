import { useCallback, useEffect, useMemo, useState } from 'react'
import { Button, Checkbox, DatePicker, Input, InputNumber, Modal, Select, Switch, Tag, Upload } from 'antd'
import dayjs from 'dayjs'
import { Navigate } from 'react-router'
import { apiRequest } from '../api/api.js'
import { useAuth } from '../auth/AuthContext.jsx'
import { FirstLine, FormattingTextArea, PlainText } from '../components/FormattedText.jsx'
import FormMessage from '../components/FormMessage.jsx'
import { DATE_INPUT_FORMATS, formatDate, getSlotEnd, getSlotId, getSlotStart, isAtLeast, localDateString, normalizeSlots } from '../utils/slots.js'

const staffRoles = new Set(['Employee', 'Warden'])
// the categories the server accepts (DishCategory)
const categories = ['APPETIZER', 'FIRST_COURSE', 'MAIN_COURSE', 'SINGLE_COURSE', 'SIDE_DISH', 'DESSERT', 'SNACK', 'COFFEE', 'NON_ALCOHOLIC_DRINK', 'ALCOHOLIC_DRINK']
const listFrom = (value, ...keys) => {
  if (Array.isArray(value)) return value
  for (const key of keys) if (Array.isArray(value?.[key])) return value[key]
  return []
}
const idOf = (item) => item?.id ?? item?.dishId ?? item?.slot_id ?? item?.slotId
const dishIds = (items) => (items || []).map((item) => Number(idOf(item))).filter(Number.isFinite)
const slotDate = (slot) => slot.date || slot.slot_date || slot.start_date || ''
const authHeaders = (token) => ({ Authorization: `Bearer ${token}` })

function StaffMenuManagementPage() {
  const { session } = useAuth()
  const token = session?.token
  const [activeTab, setActiveTab] = useState('MENU_BUILDER')
  // true only until the first answer: a reload keeps the page on screen instead of a blank wait
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  // the confirmation of the last save, in the same line as the errors
  const [done, setDone] = useState('')
  const [allergenes, setAllergenes] = useState([])
  const [dishes, setDishes] = useState([])
  const [menus, setMenus] = useState([])
  const [slots, setSlots] = useState([])
  const [filterDate, setFilterDate] = useState('')
  const [editor, setEditor] = useState(blankMenu())
  const [query, setQuery] = useState('')
  const [dishModal, setDishModal] = useState(null)
  const [dishSaving, setDishSaving] = useState(false)
  // the times that use the menu, when a change must say which of them it is for (PO #59)
  const [slotChoice, setSlotChoice] = useState(null)

  const loadData = useCallback(async () => {
    setError('')
    try {
      const [allergenResult, dishResult, menuResult, slotResult] = await Promise.all([
        apiRequest('/menus/allergenes', { headers: authHeaders(token) }),
        apiRequest('/menus/dishes/search', { method: 'POST', headers: { ...authHeaders(token), 'Content-Type': 'application/json' }, body: '[]' }),
        apiRequest('/menus', { headers: authHeaders(token) }),
        apiRequest('/slots', { headers: authHeaders(token) }),
      ])
      setAllergenes(listFrom(allergenResult, 'allergenes', 'items'))
      setDishes(listFrom(dishResult, 'dishes', 'items'))
      setMenus(listFrom(menuResult, 'menus', 'items'))
      setSlots(normalizeSlots(slotResult))
    } catch (requestError) {
      setError(requestError.message || 'Menu data could not be loaded.')
    } finally { setLoading(false) }
  }, [token])

  useEffect(() => {
    if (!token) return undefined
    queueMicrotask(() => { void loadData() })
    return undefined
  }, [loadData, token])

  const visibleDishes = useMemo(() => {
    const text = query.trim().toLocaleLowerCase()
    return dishes.filter((dish) => !text || `${dish.name} ${dish.category} ${dish.description}`.toLocaleLowerCase().includes(text))
  }, [dishes, query])
  // only the times not started yet: the server keeps the menu of the others as it was
  const visibleSlots = useMemo(() => slots.filter((slot) => isAtLeast(slotDate(slot), getSlotStart(slot), 0) && (!filterDate || slotDate(slot) === filterDate))
    .slice().sort((a, b) => `${slotDate(a)}${getSlotStart(a)}`.localeCompare(`${slotDate(b)}${getSlotStart(b)}`)), [slots, filterDate])

  function startNewMenu() { setEditor(blankMenu()); setDone('') }

  async function editMenu(menu) {
    try {
      const detail = await apiRequest(`/menus/${encodeURIComponent(menu.id)}`, { headers: authHeaders(token) })
      const menuDishes = listFrom(detail?.dishes)
      const menuSlots = listFrom(detail?.timeSlot, 'timeSlots', 'slots')
      setEditor({
        mode: 'EDIT', menuId: detail.id ?? menu.id, name: detail.name || '', isFixed: Boolean(detail.isFixed),
        price: detail.price ?? '', currency: detail.currency || 'EUR', notes: detail.notes || '',
        selectedDishIds: dishIds(menuDishes), selectedSlotIds: menuSlots.map((slot) => Number(idOf(slot))).filter(Number.isFinite),
        initialSnapshot: { dishIds: dishIds(menuDishes), slotIds: menuSlots.map((slot) => Number(idOf(slot))).filter(Number.isFinite) },
      })
      setError(''); setDone('')
    } catch (requestError) { setError(requestError.message || 'Menu could not be opened.') }
  }

  async function saveMenu(forTimeSlots) {
    if (!editor.name.trim()) return setError('Enter a menu name.')
    if (editor.isFixed && (editor.price === '' || Number(editor.price) < 0)) return setError('Enter a valid fixed menu price.')
    const baseline = editor.initialSnapshot
    const diff = (current, initial) => [
      ...current.filter((id) => !initial.includes(id)).map((id) => ({ id, action: 'ADD' })),
      ...initial.filter((id) => !current.includes(id)).map((id) => ({ id, action: 'CANCEL' })),
    ]
    // PO #59: the change of a menu served at more than one time is only for the times the employee chooses
    const before = menus.find((menu) => menu.id === editor.menuId)
    const sharedIds = baseline.slotIds.filter((id) => editor.selectedSlotIds.includes(id)
      && slots.some((slot) => Number(getSlotId(slot)) === id && isAtLeast(slotDate(slot), getSlotStart(slot), 0)))
    const changesContent = before && (before.name !== editor.name.trim() || Boolean(before.isFixed) !== editor.isFixed
      || (before.notes || '') !== editor.notes.trim() || (editor.isFixed && Number(before.price) !== Number(editor.price))
      || diff(editor.selectedDishIds, baseline.dishIds).length > 0)
    if (!forTimeSlots && sharedIds.length > 1 && changesContent) {
      return setSlotChoice({ ids: sharedIds, chosen: [], addsTimes: editor.selectedSlotIds.some((id) => !baseline.slotIds.includes(id)) })
    }
    setSaving(true); setError(''); setDone('')
    try {
      const saved = await apiRequest('/menus', {
        method: 'POST', headers: { ...authHeaders(token), 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...(editor.menuId ? { menuId: editor.menuId } : {}), name: editor.name.trim(), isFixed: editor.isFixed,
          price: editor.isFixed ? Number(editor.price) : null, currency: editor.currency || 'EUR', notes: editor.notes.trim(),
          modifyDishes: diff(editor.selectedDishIds, baseline.dishIds),
          timeSlotId: diff(editor.selectedSlotIds, baseline.slotIds), ...(forTimeSlots ? { forTimeSlots } : {}),
        }),
      })
      const savedMenu = saved?.menu || saved
      const id = savedMenu?.id ?? editor.menuId
      if (id) {
        const detail = await apiRequest(`/menus/${encodeURIComponent(id)}`, { headers: authHeaders(token) })
        const nextDishIds = dishIds(detail.dishes)
        const nextSlotIds = listFrom(detail.timeSlot, 'timeSlots', 'slots').map((slot) => Number(idOf(slot))).filter(Number.isFinite)
        setEditor({
          mode: 'EDIT', menuId: detail.id, name: detail.name || '', isFixed: Boolean(detail.isFixed), price: detail.price ?? '',
          currency: detail.currency || 'EUR', notes: detail.notes || '', selectedDishIds: nextDishIds, selectedSlotIds: nextSlotIds,
          initialSnapshot: { dishIds: nextDishIds, slotIds: nextSlotIds },
        })
      }
      await loadData()
      setDone('Menu saved.')
    } catch (requestError) { setError(requestError.message || 'Menu could not be saved.') }
    finally { setSaving(false) }
  }

  function openDish(dish = null) {
    setDishModal({ mode: dish ? 'EDIT' : 'CREATE', id: dish?.id, name: dish?.name || '', description: dish?.description || '',
      ingredients: dish?.ingredients || '', category: dish?.category || categories[0], price: dish?.price ?? '', currency: dish?.currency || 'EUR',
      imageId: dish?.image?.id ?? dish?.imageId ?? null, allergeneIds: dishIds(dish?.allergenes), imagePreview: dish?.image?.id ? `/api/images/${dish.image.id}` : '', uploading: false, error: '' })
  }

  async function saveDish() {
    if (!dishModal?.name.trim()) return setDishModal({ ...dishModal, error: 'Enter a dish name.' })
    setDishSaving(true); setDishModal({ ...dishModal, error: '' }); setDone('')
    try {
      const payload = [{ ...(dishModal.id ? { id: dishModal.id } : {}), name: dishModal.name.trim(), description: dishModal.description.trim(),
        ingredients: dishModal.ingredients.trim(), category: dishModal.category, imageId: dishModal.imageId,
        price: Number(dishModal.price || 0), currency: dishModal.currency || 'EUR', allergenes: dishModal.allergeneIds }]
      const saved = await apiRequest('/menus/dishes', { method: 'POST', headers: { ...authHeaders(token), 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })
      const savedDishes = listFrom(saved, 'dishes', 'items')
      setDishModal(null)
      await loadData()
      if (savedDishes[0]?.id) setEditor((current) => ({ ...current, selectedDishIds: [...new Set([...current.selectedDishIds, Number(savedDishes[0].id)])] }))
      setDone('Dish saved and added to this menu.')
    } catch (requestError) { setDishModal((current) => ({ ...current, error: requestError.message || 'Dish could not be saved.' })) }
    finally { setDishSaving(false) }
  }

  async function uploadImage(file) {
    setDishModal((current) => ({ ...current, uploading: true }))
    try {
      const data = new FormData(); data.append('image', file)
      const result = await apiRequest('/images', { method: 'POST', headers: authHeaders(token), body: data })
      setDishModal((current) => ({ ...current, imageId: result.id, imagePreview: `/api/images/${result.id}`, uploading: false }))
    } catch (requestError) {
      setDishModal((current) => ({ ...current, uploading: false, error: requestError.message || 'Image could not be uploaded.' }))
    }
    return false
  }

  if (!session?.isAuthenticated || !staffRoles.has(session.userProfile.role)) return <Navigate to="/login" replace />

  return <MenuManagementView {...{ activeTab, setActiveTab, loading, menus, dishes, slots, startNewMenu, editMenu, editor, setEditor, visibleDishes, openDish, query, setQuery, visibleSlots, filterDate, setFilterDate, error, done, saving, saveMenu, dishModal, setDishModal, dishSaving, uploadImage, allergenes, saveDish, slotChoice, setSlotChoice }} />
}

function MenuManagementView({ activeTab, setActiveTab, loading, menus, dishes, slots, startNewMenu, editMenu, editor, setEditor, visibleDishes, openDish, query, setQuery, visibleSlots, filterDate, setFilterDate, error, done, saving, saveMenu, dishModal, setDishModal, dishSaving, uploadImage, allergenes, saveDish, slotChoice, setSlotChoice }) {
  return <main className="page menu-management-page">
    <header className="slot-page-header">
      <div><h1>Menus &amp; dishes</h1><p className="form-intro">Put the dishes of the hut into menus and choose the service times that serve them.</p></div>
    </header>
    <nav className="menu-tabs" aria-label="Menus and dishes">
      <button type="button" className={activeTab === 'MENU_BUILDER' ? 'active' : ''} onClick={() => setActiveTab('MENU_BUILDER')}>Menus <span>{menus.length}</span></button>
      <button type="button" className={activeTab === 'DISH_LIBRARY' ? 'active' : ''} onClick={() => setActiveTab('DISH_LIBRARY')}>Dishes <span>{dishes.length}</span></button>
    </nav>
    {loading && <output className="availability-empty">Loading the menus and dishes…</output>}
    {!loading && activeTab === 'MENU_BUILDER' && <div className="menu-builder-layout">
      <aside className="menu-sidebar slot-panel">
        <div className="menu-sidebar-heading"><h2>Saved menus</h2><Button onClick={startNewMenu}>+ New</Button></div>
        <p className="menu-sidebar-intro">Open a menu to change it, or start a new one.</p>
        <div className="saved-menu-list">{menus.map((menu) => <button key={menu.id} type="button" onClick={() => void editMenu(menu)} className={`saved-menu-card ${editor.menuId === menu.id ? 'selected' : ''}`}>
          <span className="saved-menu-copy"><strong>{menu.name}</strong><small>{menu.isFixed ? `Fixed price, ${menu.currency || 'EUR'} ${Number(menu.price || 0).toFixed(2)}` : 'À la carte'}</small>{menu.notes && <small className="saved-menu-notes"><FirstLine text={menu.notes} /></small>}</span>
        </button>)}{menus.length === 0 && <p className="menu-empty-hint">No menus saved yet. Create the first one.</p>}</div>
      </aside>
      {/* the saved menus are a list, only the steps of the editor are numbered, each in its panel like the other pages */}
      <div className="menu-editor">
        <section className="slot-panel" aria-labelledby="menu-details-title">
          <div className="section-heading"><div><span className="section-step">01</span><h2 id="menu-details-title">Menu details</h2></div><p>{editor.mode === 'EDIT' ? 'Changing a saved menu' : 'A new menu'}</p></div>
          <div className="menu-fields"><label className="form-field form-field-wide"><span>Menu name</span><Input value={editor.name} maxLength={100} placeholder="e.g. Alpine Sunday lunch" onChange={(e) => setEditor({ ...editor, name: e.target.value })} /></label>
            <div className="pricing-toggle"><div><strong>Fixed price menu</strong><small>One price for the whole menu</small></div><Switch checked={editor.isFixed} onChange={(checked) => setEditor({ ...editor, isFixed: checked })} /></div>
            {editor.isFixed && <div className="price-fields"><label className="form-field"><span>Price per person</span><InputNumber min={0} precision={2} value={editor.price === '' ? null : Number(editor.price)} onChange={(value) => setEditor({ ...editor, price: value ?? '' })} /></label><label className="form-field"><span>Currency</span><Select value={editor.currency} onChange={(currency) => setEditor({ ...editor, currency })} options={[{ value: 'EUR', label: 'Euro' }]} /></label></div>}
            <div className="form-field form-field-wide"><label htmlFor="menu-notes">Notes <span className="optional-mark">(optional)</span></label><FormattingTextArea id="menu-notes" value={editor.notes} rows={3} placeholder="e.g. Wine and water included" onChange={(notes) => setEditor({ ...editor, notes })} /></div>
          </div>
        </section>
        <section className="slot-panel" aria-labelledby="menu-dishes-title">
          <div className="section-heading"><div><span className="section-step">02</span><h2 id="menu-dishes-title">Dishes <em>{editor.selectedDishIds.length}</em></h2></div><Button onClick={() => openDish()}>+ New dish</Button></div>
          <Input className="dish-search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search dishes or categories…" allowClear />
          <div className="menu-dish-picker">{visibleDishes.map((dish) => { const checked = editor.selectedDishIds.includes(Number(dish.id)); return <label key={dish.id} className={`menu-dish-option ${checked ? 'checked' : ''}`}>
            <Checkbox checked={checked} onChange={(e) => setEditor({ ...editor, selectedDishIds: e.target.checked ? [...new Set([...editor.selectedDishIds, Number(dish.id)])] : editor.selectedDishIds.filter((id) => id !== Number(dish.id)) })} />
            {imageUrl(dish) ? <img src={imageUrl(dish)} alt="" /> : <span className="dish-thumb-placeholder" />}
            <span className="dish-option-copy"><strong>{dish.name}</strong><small>{String(dish.category || 'OTHER').replaceAll('_', ' ').toLowerCase()}</small><span className="dish-allergens">{(dish.allergenes || []).map((item) => <Tag key={item.id}>{item.name}</Tag>)}</span></span>
            <span className="dish-price">{dish.currency || 'EUR'} {Number(dish.price || 0).toFixed(2)}</span>
          </label> })}{visibleDishes.length === 0 && <p className="menu-empty-hint">{query ? 'No dish matches the search.' : 'No dishes yet.'}</p>}</div>
        </section>
        <section className="slot-panel" aria-labelledby="menu-times-title">
          <div className="section-heading"><div><span className="section-step">03</span><h2 id="menu-times-title">Service times</h2></div><p>A time that has already started keeps the menu it had.</p></div>
          <label className="form-field slot-date-filter"><span>Date</span><DatePicker className="mh-control" format={DATE_INPUT_FORMATS} value={filterDate ? dayjs(filterDate) : null} disabledDate={(day) => day.isBefore(dayjs(localDateString()), 'day')} onChange={(day) => setFilterDate(day ? day.format('YYYY-MM-DD') : '')} /></label>
          <div className="menu-slot-list">{visibleSlots.map((slot) => { const id = Number(getSlotId(slot)); const checked = editor.selectedSlotIds.includes(id); const fixedRef = slot.fixed_menu_id ?? slot.fixedMenuId ?? slot.fixedMenu?.id; const alaCarteRef = slot.alacarte_menu_id ?? slot.alacarteMenuId ?? slot.aLaCarteMenuId ?? slot.aLaCarteMenu?.id ?? slot.alacarteMenu?.id; const boundId = editor.isFixed ? fixedRef : alaCarteRef; const canSelect = !boundId || Number(boundId) === Number(editor.menuId);
            return <label key={id} className="menu-slot-option"><Checkbox disabled={!canSelect} checked={checked} onChange={(e) => setEditor({ ...editor, selectedSlotIds: e.target.checked ? [...new Set([...editor.selectedSlotIds, id])] : editor.selectedSlotIds.filter((value) => value !== id) })} />
              <span className="slot-date-chip">{slotDate(slot) ? formatDate(slotDate(slot)) : 'Service'}</span><span className="slot-time-copy"><strong>{getSlotStart(slot)} – {getSlotEnd(slot)}</strong><small>{menuAssignmentLabel(boundId, editor.menuId)}</small></span></label>
          })}{visibleSlots.length === 0 && <p className="menu-empty-hint">No service times{filterDate ? ' on this date' : ' found'}.</p>}</div>
          <footer className="slot-form-footer"><FormMessage error={error} done={done} /><Button className="submit-button save-slot-button" type="primary" loading={saving} onClick={() => void saveMenu()}>Save menu</Button></footer>
        </section>
      </div>
    </div>}
    {!loading && activeTab === 'DISH_LIBRARY' && <section className="dish-library-panel slot-panel"><div className="dish-library-heading"><div><h2>Dishes &amp; allergens</h2><p>The dishes of the hut, ready to go into menus.</p></div><Button onClick={() => openDish()}>+ New dish</Button></div>
      <div className="dish-library-grid">{dishes.map((dish) => <article className="dish-library-card" key={dish.id}><div className="dish-card-image">{imageUrl(dish) ? <img src={imageUrl(dish)} alt={dish.name} /> : null}<Tag>{String(dish.category || 'OTHER').replaceAll('_', ' ').toLowerCase()}</Tag></div><div className="dish-card-body"><div className="dish-card-title"><h3>{dish.name}</h3><strong>{dish.currency || 'EUR'} {Number(dish.price || 0).toFixed(2)}</strong></div><p>{dish.description ? <PlainText text={dish.description} /> : dish.ingredients || 'No description yet.'}</p><div className="dish-card-allergens">{(dish.allergenes || []).map((item) => <Tag key={item.id}>{item.name}</Tag>)}{!dish.allergenes?.length && <small>No allergens</small>}</div><Button onClick={() => openDish(dish)}>Edit dish</Button></div></article>)}{dishes.length === 0 && <p className="menu-empty-hint">No dishes yet.</p>}</div>
    </section>}
    <Modal title={dishModal?.mode === 'EDIT' ? 'Edit dish' : 'New dish'} open={Boolean(dishModal)} onCancel={() => !dishSaving && setDishModal(null)} footer={null} width={650} destroyOnHidden>
      {dishModal && <div className="dish-form"><div className="dish-photo-row"><div className="dish-photo-preview">{dishModal.imagePreview ? <img src={dishModal.imagePreview} alt="Dish preview" /> : null}</div><div><strong>Photo</strong><p>Guests see it next to the dish.</p><Upload accept="image/*" showUploadList={false} beforeUpload={uploadImage}><Button loading={dishModal.uploading}>{dishModal.imageId ? 'Replace photo' : 'Upload photo'}</Button></Upload></div></div>
        <label className="form-field"><span>Dish name</span><Input value={dishModal.name} onChange={(e) => setDishModal({ ...dishModal, name: e.target.value })} /></label>
        <div className="form-field"><label htmlFor="dish-description">Description</label><FormattingTextArea id="dish-description" rows={3} value={dishModal.description} onChange={(description) => setDishModal({ ...dishModal, description })} /></div>
        <label className="form-field"><span>Ingredients</span><Input.TextArea rows={2} value={dishModal.ingredients} onChange={(e) => setDishModal({ ...dishModal, ingredients: e.target.value })} /></label>
        <div className="price-fields"><label className="form-field"><span>Category</span><Select value={dishModal.category} onChange={(category) => setDishModal({ ...dishModal, category })} options={categories.map((category) => ({ value: category, label: category.charAt(0) + category.slice(1).replaceAll('_', ' ').toLowerCase() }))} /></label><label className="form-field"><span>Price in euro</span><InputNumber min={0} precision={2} value={dishModal.price === '' ? null : Number(dishModal.price)} onChange={(price) => setDishModal({ ...dishModal, price: price ?? '' })} /></label></div>
        <div className="allergene-picker"><div><strong>Allergens</strong><small>Tick every allergen in the dish.</small></div><div className="allergene-options">{allergenes.map((item) => <Checkbox key={item.id} checked={dishModal.allergeneIds.includes(Number(item.id))} onChange={(e) => setDishModal({ ...dishModal, allergeneIds: e.target.checked ? [...new Set([...dishModal.allergeneIds, Number(item.id)])] : dishModal.allergeneIds.filter((id) => id !== Number(item.id)) })}>{item.name}</Checkbox>)}</div></div>
        {/* the error of the dish stays in its window, next to Save dish */}
        <p className="field-error form-error" role="alert">{dishModal.error}</p>
        <div className="dish-modal-actions"><Button onClick={() => setDishModal(null)}>Cancel</Button><Button type="primary" loading={dishSaving} onClick={() => void saveDish()}>Save dish</Button></div>
      </div>}
    </Modal>
    <Modal title="Which times get the changes?" open={Boolean(slotChoice)} onCancel={() => setSlotChoice(null)} footer={null} destroyOnHidden>
      {slotChoice && <div className="slot-choice">
        <p className="form-intro">This menu is served at more than one time. Tick the times that get the changes, the others keep the menu as it was.</p>
        <div className="menu-slot-list">{slotChoice.ids.map((id) => { const slot = slots.find((item) => Number(getSlotId(item)) === id); return <label key={id} className="menu-slot-option">
          <Checkbox checked={slotChoice.chosen.includes(id)} onChange={(e) => setSlotChoice({ ...slotChoice, chosen: e.target.checked ? [...slotChoice.chosen, id] : slotChoice.chosen.filter((value) => value !== id) })} />
          <span className="slot-date-chip">{formatDate(slotDate(slot))}</span><span className="slot-time-copy"><strong>{getSlotStart(slot)} – {getSlotEnd(slot)}</strong></span></label> })}</div>
        {/* with no time ticked the changes go only to the times just added to the menu */}
        <div className="dish-modal-actions"><Button onClick={() => setSlotChoice(null)}>Cancel</Button><Button type="primary" disabled={!slotChoice.chosen.length && !slotChoice.addsTimes} onClick={() => { setSlotChoice(null); void saveMenu(slotChoice.chosen) }}>Save menu</Button></div>
      </div>}
    </Modal>
  </main>
}

function imageUrl(dish) {
  const id = dish.image?.id ?? dish.imageId
  return id ? `/api/images/${id}` : ''
}

function menuAssignmentLabel(boundId, menuId) {
  if (!boundId) return 'No menu yet'
  return Number(boundId) === Number(menuId) ? 'This menu is assigned' : 'Another menu is assigned'
}

function blankMenu() { return { mode: 'NEW', menuId: null, name: '', isFixed: false, price: '', currency: 'EUR', notes: '', selectedDishIds: [], selectedSlotIds: [], initialSnapshot: { dishIds: [], slotIds: [] } } }

export default StaffMenuManagementPage
