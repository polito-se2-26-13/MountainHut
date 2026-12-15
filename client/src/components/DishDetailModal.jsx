import { Modal, Tag } from 'antd'
import FormattedText from './FormattedText.jsx'

function imagePath(dish) {
  const imageId = dish?.image?.id ?? dish?.imageId
  return imageId ? `/api/images/${imageId}` : ''
}

function DishDetailModal({ open, dish, context = 'ALACARTE', onClose }) {
  if (!dish) return null
  const image = imagePath(dish)
  return <Modal open={open} onCancel={onClose} footer={null} width={680} centered className="dish-detail-modal" destroyOnHidden>
    <div className="dish-detail-content">
      {image && <div className="dish-detail-photo"><img src={image} alt={dish.name} /></div>}
      <div className="dish-detail-body"><div className="dish-detail-title"><div><h2>{dish.name}</h2><Tag>{String(dish.category || 'OTHER').replaceAll('_', ' ').toLowerCase()}</Tag></div>{context === 'ALACARTE' && <strong>{dish.currency || 'EUR'} {Number(dish.price || 0).toFixed(2)}</strong>}</div>
        {dish.description && <FormattedText className="dish-detail-description" text={dish.description} />}
        {dish.ingredients && <div className="dish-detail-section"><strong>Ingredients</strong><p>{dish.ingredients}</p></div>}
        <div className="dish-allergen-warning"><strong>Allergens</strong><div className="dish-detail-allergens">{dish.allergenes?.length ? dish.allergenes.map((item) => <Tag key={item.id}>{item.name}</Tag>) : <span>No allergens</span>}</div></div>
      </div>
    </div>
  </Modal>
}

export default DishDetailModal
