function normalizeSelection(value, selection = {}) {
  const source = String(value || '')
  const fallback = source.length
  const start = Number.isInteger(selection.start) ? Math.max(0, Math.min(selection.start, source.length)) : fallback
  const end = Number.isInteger(selection.end) ? Math.max(start, Math.min(selection.end, source.length)) : start

  return {
    source,
    start,
    end
  }
}

function wrapSelection(value, selection, prefix, suffix, placeholder) {
  const { source, start, end } = normalizeSelection(value, selection)
  const selected = start === end ? placeholder : source.slice(start, end)
  const nextValue = `${source.slice(0, start)}${prefix}${selected}${suffix}${source.slice(end)}`
  const selectionStart = start + prefix.length
  const selectionEnd = selectionStart + selected.length

  return {
    value: nextValue,
    selectionStart,
    selectionEnd
  }
}

function buildBlockBoundary(before, after) {
  const prefix = before ? (before.endsWith('\n\n') ? '' : before.endsWith('\n') ? '\n' : '\n\n') : ''
  const suffix = after ? (after.startsWith('\n\n') ? '' : after.startsWith('\n') ? '\n' : '\n\n') : ''
  return { prefix, suffix }
}

function insertBlock(value, selection, open, close, placeholder) {
  const { source, start, end } = normalizeSelection(value, selection)
  const before = source.slice(0, start)
  const after = source.slice(end)
  const selected = source.slice(start, end).trim() || placeholder
  const { prefix, suffix } = buildBlockBoundary(before, after)
  const block = `${prefix}${open}\n${selected}\n${close}${suffix}`
  const contentStart = before.length + prefix.length + open.length + 1
  const nextValue = `${before}${block}${after}`

  return {
    value: nextValue,
    selectionStart: contentStart,
    selectionEnd: contentStart + selected.length
  }
}

function prefixLines(value, selection, createPrefix, placeholder) {
  const { source, start, end } = normalizeSelection(value, selection)
  const before = source.slice(0, start)
  const after = source.slice(end)
  const rawSelection = source.slice(start, end)
  const content = rawSelection || placeholder
  const lines = String(content)
    .split('\n')
    .map((line, index) => `${createPrefix(index)}${line || placeholder}`)
  const prefixedContent = lines.join('\n')
  const { prefix, suffix } = buildBlockBoundary(before, after)
  const nextValue = `${before}${prefix}${prefixedContent}${suffix}${after}`
  const selectionStart = before.length + prefix.length

  return {
    value: nextValue,
    selectionStart,
    selectionEnd: selectionStart + prefixedContent.length
  }
}

export function applyMarkdownToolbarAction(value, selection, action) {
  if (action === 'bold') {
    return wrapSelection(value, selection, '**', '**', '加粗内容')
  }
  if (action === 'italic') {
    return wrapSelection(value, selection, '*', '*', '强调内容')
  }
  if (action === 'inlineCode') {
    return wrapSelection(value, selection, '`', '`', 'code')
  }
  if (action === 'codeBlock') {
    return insertBlock(value, selection, '```', '```', '代码块')
  }
  if (action === 'formula') {
    return insertBlock(value, selection, '$$', '$$', '公式')
  }
  if (action === 'bulletList') {
    return prefixLines(value, selection, () => '- ', '列表项')
  }
  if (action === 'orderedList') {
    return prefixLines(value, selection, (index) => `${index + 1}. `, '列表项')
  }

  const fallback = normalizeSelection(value, selection)
  return {
    value: fallback.source,
    selectionStart: fallback.start,
    selectionEnd: fallback.end
  }
}
