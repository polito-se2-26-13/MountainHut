import { Modal, Tag } from 'antd'

function imagePath(dish) {
  const imageId = dish?.image?.id ?? dish?.imageId
  return imageId ? `/api/images/${imageId}` : ''
}

function DishDetailModal({ open, dish, context = 'ALACARTE', onClose }) {
  if (!dish) return null
  const image = imagePath(dish)
  return <Modal open={open} onCancel={onClose} footer={null} width={680} centered className="dish-detail-modal" destroyOnHidden>
    <div className="dish-detail-content">
      <div className="dish-detail-photo">{image ? <img src={image} alt={dish.name} onError={(event) => { event.currentTarget.onerror = null; event.currentTarget.src = '/DSC00277.JPG' }} /> : <img src="/DSC00277.JPG" alt="Mountain hut dining room" />}</div>
      <div className="dish-detail-body"><span className="meal-menu-label">DISH DETAIL</span><div className="dish-detail-title"><div><h2>{dish.name}</h2><Tag>{String(dish.category || 'OTHER').replaceAll('_', ' ')}</Tag></div>{context === 'ALACARTE' && <strong>{dish.currency || 'EUR'} {Number(dish.price || 0).toFixed(2)}</strong>}</div>
        {dish.description && <p className="dish-detail-description">{dish.description}</p>}
        {dish.ingredients && <div className="dish-detail-section"><strong>Ingredients</strong><p>{dish.ingredients}</p></div>}
        <div className="dish-allergen-warning"><div className="allergen-warning-heading"><span aria-hidden="true">!</span><div><strong>EU allergens</strong><small>Please check these ingredients before ordering.</small></div></div><div className="dish-detail-allergens">{dish.allergenes?.length ? dish.allergenes.map((item) => <Tag key={item.id}>{item.name}</Tag>) : <span>No declared EU allergens</span>}</div></div>
      </div>
    </div>
  </Modal>
}

export default DishDetailModal
