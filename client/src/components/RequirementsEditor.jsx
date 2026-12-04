/* eslint-disable react-refresh/only-export-components */
import { Button, Checkbox, Input, Radio } from 'antd'

// the cards need a stable key, the requirements of the API have no id
let lastId = 0

// added: only a card the user adds grows in, not the saved ones when the change window opens
export function newRequirement() {
  return { id: ++lastId, has_allergy: false, description: '', added: true }
}

export function withIds(requirements) {
  return requirements.map((item) => ({ ...item, id: ++lastId }))
}

export function requirementsBody(requirements) {
  return requirements
    .filter((item) => item.description.trim())
    .map((item) => ({ has_allergy: item.has_allergy, description: item.description.trim() }))
}

// first a No or Yes, the most common answer being No; the rows appear only with Yes
function RequirementsEditor({ requirements, onChange }) {
  function update(id, changes) {
    onChange(requirements.map((item) => item.id === id ? { ...item, ...changes } : item))
  }

  return (
    <>
      <div className="requirements-question">
        <span>Anyone with an allergy or a special diet?</span>
        <Radio.Group
          optionType="button"
          buttonStyle="solid"
          aria-label="Anyone with an allergy or a special diet?"
          value={requirements.length > 0 ? 'yes' : 'no'}
          onChange={(event) => onChange(event.target.value === 'yes' ? [newRequirement()] : [])}
          options={[{ label: 'No', value: 'no' }, { label: 'Yes', value: 'yes' }]}
        />
      </div>
      {requirements.length > 0 && (
        <div className="requirement-list">
          {requirements.map((requirement, index) => (
            <article className={requirement.added ? 'requirement-card requirement-card-added' : 'requirement-card'} key={requirement.id}>
              <label className="form-field">
                <span className="sr-only">Requirement {index + 1} description</span>
                <Input className="mh-control" value={requirement.description} placeholder={index === 0 ? 'e.g. 1 vegan, peanut allergy' : 'e.g. 2 vegetarians'} onChange={(event) => update(requirement.id, { description: event.target.value })} />
              </label>
              <Checkbox className="allergy-checkbox" checked={requirement.has_allergy} onChange={(event) => update(requirement.id, { has_allergy: event.target.checked })}>
                <span aria-hidden="true">⚠️ </span>This requirement involves an allergy
              </Checkbox>
              <Button className="requirement-remove" type="text" htmlType="button" aria-label={`Remove requirement ${index + 1}`} onClick={() => onChange(requirements.filter((item) => item.id !== requirement.id))}>×</Button>
            </article>
          ))}
          <Button className="requirement-add" htmlType="button" onClick={() => onChange([...requirements, newRequirement()])}>+ Add another</Button>
        </div>
      )}
    </>
  )
}

export default RequirementsEditor
