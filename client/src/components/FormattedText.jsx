import { useRef } from 'react'
import { Button, Input } from 'antd'

// MH-10, clarification of the PO: the menu texts can have bold, italic and lists with sub-items.
// They are kept as plain text with a small part of Markdown, **bold**, *italic*, "- item" and "  - sub-item",
// and React turns the marks into tags here, so no HTML from the server ever reaches the page.
const marks = /(\*\*[^*\s](?:[^*]*[^*\s])?\*\*|\*[^*\s](?:[^*]*[^*\s])?\*)/

function inline(text) {
  // split keeps the marked parts at the odd places
  return text.split(marks).map((part, index) => index % 2 === 0 ? part
    : part.startsWith('**') ? <strong key={index}>{part.slice(2, -2)}</strong> : <em key={index}>{part.slice(1, -1)}</em>)
}

function FormattedText({ text, className = '' }) {
  const blocks = []
  for (const line of text.split('\n')) {
    const item = line.match(/^(\s*)- (.*)$/)
    const list = blocks.at(-1)?.items
    if (!item) blocks.push({ line })
    else if (item[1] && list) list.at(-1).subItems.push(item[2])
    else if (list) list.push({ text: item[2], subItems: [] })
    else blocks.push({ items: [{ text: item[2], subItems: [] }] })
  }
  return <div className={`formatted-text ${className}`}>{blocks.map((block, index) => block.items
    ? <ul key={index}>{block.items.map((item, itemIndex) => <li key={itemIndex}>{inline(item.text)}
      {item.subItems.length > 0 && <ul>{item.subItems.map((subItem, subIndex) => <li key={subIndex}>{inline(subItem)}</li>)}</ul>}</li>)}</ul>
    : block.line.trim() && <p key={index}>{inline(block.line)}</p>)}</div>
}

// one line without the marks, for the short previews of the staff pages
export function PlainText({ text }) {
  return text.replaceAll('*', '').replace(/^\s*- /gm, '')
}

// a text area with the buttons that write the marks around the selected text or in front of the selected lines
export function FormattingTextArea({ value, onChange, ...props }) {
  const ref = useRef(null)

  function edit(change) {
    const area = ref.current?.resizableTextArea?.textArea
    if (!area) return
    const { text, start, end } = change(area.selectionStart, area.selectionEnd)
    onChange(text)
    // after React has written the new text, the same words stay selected
    requestAnimationFrame(() => { area.focus(); area.setSelectionRange(start, end) })
  }
  const wrap = (mark) => edit((start, end) => {
    const words = value.slice(start, end) || 'text'
    return { text: value.slice(0, start) + mark + words + mark + value.slice(end), start: start + mark.length, end: start + mark.length + words.length }
  })
  const listItems = (prefix) => edit((start, end) => {
    const from = value.lastIndexOf('\n', start - 1) + 1
    const to = value.indexOf('\n', end) === -1 ? value.length : value.indexOf('\n', end)
    const lines = value.slice(from, to).split('\n').map((line) => prefix + line.replace(/^\s*- /, '')).join('\n')
    return { text: value.slice(0, from) + lines + value.slice(to), start: from, end: from + lines.length }
  })

  return <div className="formatting-field">
    <div className="formatting-toolbar" role="toolbar" aria-label="Formatting">
      <Button size="small" onClick={() => wrap('**')}>Bold</Button>
      <Button size="small" onClick={() => wrap('*')}>Italic</Button>
      <Button size="small" onClick={() => listItems('- ')}>List</Button>
      <Button size="small" onClick={() => listItems('  - ')}>Sub-item</Button>
    </div>
    <Input.TextArea ref={ref} value={value} onChange={(event) => onChange(event.target.value)} {...props} />
  </div>
}

export default FormattedText
