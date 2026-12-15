import { useCallback, useEffect, useMemo, useState } from 'react'
import { Button, Checkbox, Empty, Input, InputNumber, Modal, Select, Spin, Switch, Tag, Upload } from 'antd'
import { Navigate } from 'react-router'
import { apiRequest } from '../api/api.js'
import { useAuth } from '../auth/AuthContext.jsx'
import { useToast } from '../components/ToastProvider.jsx'
import { formatDate, getSlotEnd, getSlotId, getSlotStart, isAtLeast, localDateString, normalizeSlots } from '../utils/slots.js'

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
  const notify = useToast()
  const token = session?.token
  const [activeTab, setActiveTab] = useState('MENU_BUILDER')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [allergenes, setAllergenes] = useState([])
  const [dishes, setDishes] = useState([])
  const [menus, setMenus] = useState([])
  const [slots, setSlots] = useState([])
  const [filterDate, setFilterDate] = useState('')
  const [editor, setEditor] = useState(blankMenu())
  const [query, setQuery] = useState('')
  const [dishModal, setDishModal] = useState(null)
  const [dishSaving, setDishSaving] = useState(false)

  const loadData = useCallback(async () => {
    setLoading(true)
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
  const visibleSlots = useMemo(() => slots.filter((slot) => !filterDate || slotDate(slot) === filterDate)
    .slice().sort((a, b) => `${slotDate(a)}${getSlotStart(a)}`.localeCompare(`${slotDate(b)}${getSlotStart(b)}`)), [slots, filterDate])

  function startNewMenu() { setEditor(blankMenu()) }

  async function editMenu(menu) {
    setLoading(true)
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
      setError('')
    } catch (requestError) { setError(requestError.message || 'Menu could not be opened.') }
    finally { setLoading(false) }
  }

  async function saveMenu() {
    if (!editor.name.trim()) return setError('Enter a menu name.')
    if (editor.isFixed && (editor.price === '' || Number(editor.price) < 0)) return setError('Enter a valid fixed menu price.')
    const baseline = editor.initialSnapshot
    const diff = (current, initial) => [
      ...current.filter((id) => !initial.includes(id)).map((id) => ({ id, action: 'ADD' })),
      ...initial.filter((id) => !current.includes(id)).map((id) => ({ id, action: 'CANCEL' })),
    ]
    setSaving(true); setError('')
    try {
      const saved = await apiRequest('/menus', {
        method: 'POST', headers: { ...authHeaders(token), 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...(editor.menuId ? { menuId: editor.menuId } : {}), name: editor.name.trim(), isFixed: editor.isFixed,
          price: editor.isFixed ? Number(editor.price) : null, currency: editor.currency || 'EUR', notes: editor.notes.trim(),
          modifyDishes: diff(editor.selectedDishIds, baseline.dishIds),
          timeSlotId: diff(editor.selectedSlotIds, baseline.slotIds),
        }),
      })
      const savedMenu = saved?.menu || saved
      const id = savedMenu?.id ?? editor.menuId
      setMenus((old) => [savedMenu, ...old.filter((item) => item.id !== id && item.id !== editor.menuId)])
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
      notify('Menu saved.', 'success')
    } catch (requestError) { setError(requestError.message || 'Menu could not be saved.') }
    finally { setSaving(false) }
  }

  function openDish(dish = null) {
    setDishModal({ mode: dish ? 'EDIT' : 'CREATE', id: dish?.id, name: dish?.name || '', description: dish?.description || '',
      ingredients: dish?.ingredients || '', category: dish?.category || categories[0], price: dish?.price ?? '', currency: dish?.currency || 'EUR',
      imageId: dish?.image?.id ?? dish?.imageId ?? null, allergeneIds: dishIds(dish?.allergenes), imagePreview: dish?.image?.id ? `/api/images/${dish.image.id}` : '', uploading: false })
  }

  async function saveDish() {
    if (!dishModal?.name.trim()) return setError('Enter a dish name.')
    setDishSaving(true); setError('')
    try {
      const payload = [{ ...(dishModal.id ? { id: dishModal.id } : {}), name: dishModal.name.trim(), description: dishModal.description.trim(),
        ingredients: dishModal.ingredients.trim(), category: dishModal.category, imageId: dishModal.imageId,
        price: Number(dishModal.price || 0), currency: dishModal.currency || 'EUR', allergenes: dishModal.allergeneIds }]
      const saved = await apiRequest('/menus/dishes', { method: 'POST', headers: { ...authHeaders(token), 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })
      const savedDishes = listFrom(saved, 'dishes', 'items')
      setDishModal(null)
      await loadData()
      if (savedDishes[0]?.id) setEditor((current) => ({ ...current, selectedDishIds: [...new Set([...current.selectedDishIds, Number(savedDishes[0].id)])] }))
      notify('Dish saved.', 'success')
    } catch (requestError) { setError(requestError.message || 'Dish could not be saved.') }
    finally { setDishSaving(false) }
  }

  async function uploadImage(file) {
    setDishModal((current) => ({ ...current, uploading: true }))
    try {
      const data = new FormData(); data.append('image', file)
      const result = await apiRequest('/images', { method: 'POST', headers: authHeaders(token), body: data })
      setDishModal((current) => ({ ...current, imageId: result.id, imagePreview: `/api/images/${result.id}`, uploading: false }))
    } catch (requestError) {
      setDishModal((current) => ({ ...current, uploading: false })); setError(requestError.message || 'Image could not be uploaded.')
    }
    return false
  }

  if (!session?.isAuthenticated || !staffRoles.has(session.userProfile.role)) return <Navigate to="/login" replace />
  const imageUrl = (dish) => dish.image?.id || dish.imageId ? `/api/images/${dish.image?.id ?? dish.imageId}` : ''

  return <main className="page menu-management-page">
    <header className="menu-page-header">
      <div><p className="menu-eyebrow">STAFF WORKSPACE</p><h1>Menus & dishes</h1><p>Build seasonal menus, keep dish details current and assign menus to upcoming service times.</p></div>
      <span className="menu-header-mark" aria-hidden="true">✳</span>
    </header>
    <nav className="menu-tabs" aria-label="Menu management sections">
      <button type="button" className={activeTab === 'MENU_BUILDER' ? 'active' : ''} onClick={() => setActiveTab('MENU_BUILDER')}>Menu builder <span>{menus.length}</span></button>
      <button type="button" className={activeTab === 'DISH_LIBRARY' ? 'active' : ''} onClick={() => setActiveTab('DISH_LIBRARY')}>Dish & allergen library <span>{dishes.length}</span></button>
    </nav>
    {error && <div className="menu-error" role="alert">{error}<button type="button" onClick={() => setError('')} aria-label="Dismiss">×</button></div>}
    {loading ? <div className="menu-loading"><Spin /><span>Loading your menu workspace…</span></div> : activeTab === 'MENU_BUILDER' ? <div className="menu-builder-layout">
      <aside className="menu-sidebar">
        <div className="menu-sidebar-heading"><div><span className="menu-step">01 / LIBRARY</span><h2>Saved menus</h2></div><Button type="primary" onClick={startNewMenu}>＋ New</Button></div>
        <p className="menu-sidebar-intro">Reuse a previous menu or start with a blank menu.</p>
        <div className="saved-menu-list">{menus.map((menu) => <button key={menu.id} type="button" onClick={() => void editMenu(menu)} className={`saved-menu-card ${editor.menuId === menu.id ? 'selected' : ''}`}>
          <span className="saved-menu-icon">{menu.isFixed ? '€' : '≋'}</span><span className="saved-menu-copy"><strong>{menu.name}</strong><small>{menu.isFixed ? `Fixed price · ${menu.currency || 'EUR'} ${Number(menu.price || 0).toFixed(2)}` : 'À la carte'}</small>{menu.notes && <small className="saved-menu-notes">{menu.notes}</small>}</span><span className="saved-menu-arrow">›</span>
        </button>)}{menus.length === 0 && <p className="menu-empty-hint">No menus saved yet. Create the first one.</p>}</div>
      </aside>
      <section className="menu-editor" aria-labelledby="menu-editor-title">
        <div className="menu-editor-top"><div><span className="menu-step">02 / MENU BUILDER</span><h2 id="menu-editor-title">{editor.mode === 'EDIT' ? 'Edit menu' : 'Create a menu'}</h2><p>Set the menu details, choose dishes and connect future service times.</p></div><span className="menu-draft-badge">{editor.isFixed ? 'FIXED PRICE' : 'À LA CARTE'}</span></div>
        <div className="menu-form-section"><div className="menu-section-title"><span>1</span><div><h3>Menu details</h3><p>Name your menu and choose how it is priced.</p></div></div>
          <div className="menu-fields"><label className="menu-field menu-field-wide"><span>Menu name</span><Input value={editor.name} maxLength={100} placeholder="e.g. Alpine Sunday lunch" onChange={(e) => setEditor({ ...editor, name: e.target.value })} /></label>
            <label className="menu-field menu-field-wide"><span>Notes <small>Optional</small></span><Input.TextArea value={editor.notes} rows={2} placeholder="What's included, seasonal notes, or service details" onChange={(e) => setEditor({ ...editor, notes: e.target.value })} /></label>
            <div className="pricing-toggle"><span className="pricing-icon">€</span><div><strong>Fixed price menu</strong><small>One price for the complete selection</small></div><Switch checked={editor.isFixed} onChange={(checked) => setEditor({ ...editor, isFixed: checked })} /></div>
            {editor.isFixed && <div className="price-fields"><label className="menu-field"><span>Menu price</span><InputNumber min={0} precision={2} value={editor.price === '' ? null : Number(editor.price)} onChange={(value) => setEditor({ ...editor, price: value ?? '' })} addonAfter="€" /></label><label className="menu-field"><span>Currency</span><Select value={editor.currency} onChange={(currency) => setEditor({ ...editor, currency })} options={[{ value: 'EUR', label: 'EUR · Euro' }]} /></label></div>}
          </div>
        </div>
        <div className="menu-form-section"><div className="menu-section-title"><span>2</span><div><h3>Menu dishes <em>{editor.selectedDishIds.length}</em></h3><p>Choose dishes from the shared library.</p></div><Button onClick={() => openDish()}>＋ Quick create dish</Button></div>
          <Input className="dish-search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search dishes or categories…" allowClear />
          <div className="menu-dish-picker">{visibleDishes.map((dish) => { const checked = editor.selectedDishIds.includes(Number(dish.id)); return <label key={dish.id} className={`menu-dish-option ${checked ? 'checked' : ''}`}>
            <Checkbox checked={checked} onChange={(e) => setEditor({ ...editor, selectedDishIds: e.target.checked ? [...new Set([...editor.selectedDishIds, Number(dish.id)])] : editor.selectedDishIds.filter((id) => id !== Number(dish.id)) })} />
            {imageUrl(dish) ? <img src={imageUrl(dish)} alt="" /> : <span className="dish-thumb-placeholder">✳</span>}
            <span className="dish-option-copy"><strong>{dish.name}</strong><small>{String(dish.category || 'OTHER').replaceAll('_', ' ').toLowerCase()}</small><span className="dish-allergens">{(dish.allergenes || []).map((item) => <Tag key={item.id}>{item.name}</Tag>)}</span></span>
            <span className="dish-price">{dish.currency || 'EUR'} {Number(dish.price || 0).toFixed(2)}</span>
          </label> })}{visibleDishes.length === 0 && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="No matching dishes in the library" />}</div>
        </div>
        <div className="menu-form-section"><div className="menu-section-title"><span>3</span><div><h3>Future service times</h3><p>Changes can only be made before a service time starts.</p></div></div>
          <label className="menu-field slot-date-filter"><span>Filter by date</span><input type="date" min={localDateString()} value={filterDate} onChange={(e) => setFilterDate(e.target.value)} /></label>
          <div className="menu-slot-list">{visibleSlots.map((slot) => { const id = Number(getSlotId(slot)); const past = !isAtLeast(slotDate(slot), getSlotStart(slot), 0); const checked = editor.selectedSlotIds.includes(id); const fixedRef = slot.fixed_menu_id ?? slot.fixedMenuId ?? slot.fixedMenu?.id; const alaCarteRef = slot.alacarte_menu_id ?? slot.alacarteMenuId ?? slot.aLaCarteMenuId ?? slot.aLaCarteMenu?.id ?? slot.alacarteMenu?.id; const boundId = editor.isFixed ? fixedRef : alaCarteRef; const canSelect = !past && (!boundId || Number(boundId) === Number(editor.menuId));
            return <label key={id} className={`menu-slot-option ${past ? 'locked' : ''}`}><Checkbox disabled={!canSelect} checked={checked} onChange={(e) => setEditor({ ...editor, selectedSlotIds: e.target.checked ? [...new Set([...editor.selectedSlotIds, id])] : editor.selectedSlotIds.filter((value) => value !== id) })} />
              <span className="slot-date-chip">{slotDate(slot) ? formatDate(slotDate(slot)) : 'Service'}</span><span className="slot-time-copy"><strong>{getSlotStart(slot)} – {getSlotEnd(slot)}</strong><small>{past ? 'History locked' : boundId ? (Number(boundId) === Number(editor.menuId) ? 'This menu is assigned' : 'Another menu is assigned') : 'Available for assignment'}</small></span><span className="slot-lock" aria-hidden="true">{past ? '⌑' : '›'}</span></label>
          })}{visibleSlots.length === 0 && <p className="menu-empty-hint">No service times{filterDate ? ' on this date' : ' found'}.</p>}</div>
        </div>
        <div className="menu-save-row"><span>Menu changes are saved to a new version when historical times are linked.</span><Button type="primary" loading={saving} onClick={() => void saveMenu()}>Save menu <span aria-hidden="true">→</span></Button></div>
      </section>
    </div> : <section className="dish-library-panel"><div className="dish-library-heading"><div><span className="menu-step">REFERENCE LIBRARY</span><h2>Dishes & allergens</h2><p>Reusable dish details and their EU allergen information.</p></div><Button type="primary" onClick={() => openDish()}>＋ Add dish</Button></div>
      <div className="dish-library-grid">{dishes.map((dish) => <article className="dish-library-card" key={dish.id}><div className="dish-card-image">{imageUrl(dish) ? <img src={imageUrl(dish)} alt={dish.name} /> : <span>✳</span>}<Tag>{String(dish.category || 'OTHER').replaceAll('_', ' ')}</Tag></div><div className="dish-card-body"><div className="dish-card-title"><h3>{dish.name}</h3><strong>{dish.currency || 'EUR'} {Number(dish.price || 0).toFixed(2)}</strong></div><p>{dish.description || dish.ingredients || 'No description provided.'}</p><div className="dish-card-allergens">{(dish.allergenes || []).map((item) => <Tag key={item.id}>{item.name}</Tag>)}{!dish.allergenes?.length && <small>No listed allergens</small>}</div><Button onClick={() => openDish(dish)}>Edit dish <span aria-hidden="true">↗</span></Button></div></article>)}{dishes.length === 0 && <Empty description="Add a dish to begin your library" />}</div>
      <div className="allergene-note"><span>ⓘ</span><div><strong>EU allergen reference list</strong><p>The allergen list is provided by the system. Select all allergens present in each dish when editing.</p><div>{allergenes.map((item) => <Tag key={item.id}>{item.name}</Tag>)}</div></div></div>
    </section>}
    <Modal title={<div className="dish-modal-heading"><span className="menu-step">DISH LIBRARY</span><h2>{dishModal?.mode === 'EDIT' ? 'Edit dish' : 'Add a dish'}</h2><p>Dish details and allergen information</p></div>} open={Boolean(dishModal)} onCancel={() => !dishSaving && setDishModal(null)} footer={null} width={650} destroyOnHidden>
      {dishModal && <div className="dish-form"><div className="dish-photo-row"><div className="dish-photo-preview">{dishModal.imagePreview ? <img src={dishModal.imagePreview} alt="Dish preview" /> : <span>✳</span>}</div><div><strong>Dish photo</strong><p>Add a clear photo to help identify this dish.</p><Upload accept="image/*" showUploadList={false} beforeUpload={uploadImage}><Button loading={dishModal.uploading}>{dishModal.imageId ? 'Replace photo' : 'Upload photo'}</Button></Upload></div></div>
        <label className="menu-field"><span>Dish name</span><Input value={dishModal.name} onChange={(e) => setDishModal({ ...dishModal, name: e.target.value })} /></label>
        <label className="menu-field"><span>Description</span><Input.TextArea rows={2} value={dishModal.description} onChange={(e) => setDishModal({ ...dishModal, description: e.target.value })} /></label>
        <label className="menu-field"><span>Ingredients</span><Input.TextArea rows={2} value={dishModal.ingredients} onChange={(e) => setDishModal({ ...dishModal, ingredients: e.target.value })} /></label>
        <div className="price-fields"><label className="menu-field"><span>Category</span><Select value={dishModal.category} onChange={(category) => setDishModal({ ...dishModal, category })} options={categories.map((category) => ({ value: category, label: category.replaceAll('_', ' ') }))} /></label><label className="menu-field"><span>Price · EUR</span><InputNumber min={0} precision={2} value={dishModal.price === '' ? null : Number(dishModal.price)} onChange={(price) => setDishModal({ ...dishModal, price: price ?? '' })} /></label></div>
        <div className="allergene-picker"><div><strong>EU allergens</strong><small>Select every allergen in this dish.</small></div><div className="allergene-options">{allergenes.map((item) => <Checkbox key={item.id} checked={dishModal.allergeneIds.includes(Number(item.id))} onChange={(e) => setDishModal({ ...dishModal, allergeneIds: e.target.checked ? [...new Set([...dishModal.allergeneIds, Number(item.id)])] : dishModal.allergeneIds.filter((id) => id !== Number(item.id)) })}>{item.name}</Checkbox>)}</div></div>
        <div className="dish-modal-actions"><Button onClick={() => setDishModal(null)}>Cancel</Button><Button type="primary" loading={dishSaving} onClick={() => void saveDish()}>Save dish</Button></div>
      </div>}
    </Modal>
  </main>
}

function blankMenu() { return { mode: 'NEW', menuId: null, name: '', isFixed: false, price: '', currency: 'EUR', notes: '', selectedDishIds: [], selectedSlotIds: [], initialSnapshot: { dishIds: [], slotIds: [] } } }

export default StaffMenuManagementPage
