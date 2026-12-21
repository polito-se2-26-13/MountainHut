import { useRef } from 'react'
import { BoldOutlined, ItalicOutlined, MenuUnfoldOutlined, UnorderedListOutlined } from '@ant-design/icons'
import { Button, Input, Tooltip } from 'antd'

// MH-10, clarification of the PO: the menu texts can have bold, italic and lists with sub-items.
// They are kept as plain text with a small part of Markdown, **bold**, *italic*, "- item" and "  - sub-item",
// and React turns the marks into tags here, so no HTML from the server ever reaches the page.
const marks = /(\*{1,3}[^*\s](?:[^*]*[^*\s])?\*{1,3})/

function inline(text) {
  // split keeps the marked parts at the odd places: 1 star is italic, 2 bold, 3 both, the same on the two sides
  return text.split(marks).map((part, index) => {
    const stars = part.match(/^\**/)[0].length
    if (index % 2 === 0 || !part.endsWith('*'.repeat(stars)) || part.endsWith('*'.repeat(stars + 1))) return part
    const words = part.slice(stars, -stars)
    return stars === 1 ? <em key={index}>{words}</em> : <strong key={index}>{stars === 3 ? <em>{words}</em> : words}</strong>
  })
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
  return text.replaceAll('*', '').replace(/^[ \t]*- /gm, '')
}

// how many stars the text ends with, counted one by one because /\**$/ gets slow on long texts
function endStars(text) {
  let count = 0
  while (text[text.length - 1 - count] === '*') count++
  return count
}

// only the first line, with its bold and italic, for the saved menus of the staff page
export function FirstLine({ text }) {
  return inline(text.split('\n').find((line) => line.trim())?.replace(/^\s*- /, '') ?? '')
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
  // the stars already around the selected words count too, so Bold on bold words takes the bold away
  const wrap = (size) => edit((start, end) => {
    let from = start, to = end
    while (value[from - 1] === '*') from--
    while (value[to] === '*') to++
    const selected = value.slice(from, to)
    const lead = selected.match(/^\**/)[0].length, trail = endStars(selected)
    // stars on one side only belong to other words
    if (!lead || !trail) { from = start; to = end }
    const marked = value.slice(from, to), head = marked.match(/^\**/)[0].length
    const words = marked.slice(head, Math.max(head, marked.length - endStars(marked))) || 'text'
    // 1 star is italic, 2 bold, 3 both; more than 3 is a slip, read as bold
    const stars = !lead || !trail ? 0 : Math.min(lead, trail) > 3 ? 2 : Math.min(lead, trail)
    const has = size === 2 ? stars >= 2 : stars % 2 === 1
    const marks = '*'.repeat(has ? stars - size : stars + size)
    const text = value.slice(0, from) + marks + words + marks + value.slice(to)
    return { text, start: from + marks.length, end: from + marks.length + words.length }
  })
  const listItems = (prefix) => edit((start, end) => {
    const from = value.lastIndexOf('\n', start - 1) + 1
    const to = value.indexOf('\n', end) === -1 ? value.length : value.indexOf('\n', end)
    const lines = value.slice(from, to).split('\n').map((line) => prefix + line.replace(/^\s*- /, '')).join('\n')
    return { text: value.slice(0, from) + lines + value.slice(to), start: from, end: from + lines.length }
  })

  return <div className="formatting-field">
    <div className="formatting-toolbar" role="toolbar" aria-label="Formatting">
      <Tooltip title="Bold"><Button type="text" size="small" icon={<BoldOutlined />} aria-label="Bold" onClick={() => wrap(2)} /></Tooltip>
      <Tooltip title="Italic"><Button type="text" size="small" icon={<ItalicOutlined />} aria-label="Italic" onClick={() => wrap(1)} /></Tooltip>
      <Tooltip title="List"><Button type="text" size="small" icon={<UnorderedListOutlined />} aria-label="List" onClick={() => listItems('- ')} /></Tooltip>
      <Tooltip title="Sub-item"><Button type="text" size="small" icon={<MenuUnfoldOutlined />} aria-label="Sub-item" onClick={() => listItems('  - ')} /></Tooltip>
    </div>
    <Input.TextArea ref={ref} variant="borderless" value={value} onChange={(event) => onChange(event.target.value)} {...props} />
    <div className="formatting-preview" aria-live="polite">
      <span className="field-hint">What guests see</span>
      {value.trim() ? <FormattedText text={value} /> : <span className="field-hint">Nothing yet.</span>}
    </div>
  </div>
}

export default FormattedText
