const COLOR_STYLES = {
  yellow: 'background: rgba(250, 204, 21, 0.35);',
  red: 'background: rgba(248, 113, 113, 0.35);',
  green: 'background: rgba(74, 222, 128, 0.35);',
  blue: 'background: rgba(96, 165, 250, 0.35);'
}

function escapeForRegex(text = '') {
  return String(text).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

function escapeHtml(text = '') {
  return String(text)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
}

function buildMarker(annotation) {
  const color = COLOR_STYLES[annotation.color] || COLOR_STYLES.yellow
  const title = annotation.comment ? `title="${escapeHtml(annotation.comment)}"` : ''
  return {
    open: `<mark class="note-annotation" data-annotation-id="${escapeHtml(annotation.id)}" data-annotation-color="${escapeHtml(annotation.color || 'yellow')}" style="${color}" ${title}>`,
    close: '</mark>'
  }
}

export function applyAnnotationsToHtml(html = '', annotations = []) {
  if (!annotations || !annotations.length) return html

  let output = html
  for (const annotation of annotations) {
    const quote = annotation?.range?.quote
    if (!quote) continue

    const safeQuote = escapeHtml(quote)
    if (!safeQuote.trim()) continue

    const { open, close } = buildMarker(annotation)
    const pattern = new RegExp(`(?<!<[^>]*)(${escapeForRegex(safeQuote)})(?![^<]*>)`)
    if (!pattern.test(output)) continue
    output = output.replace(pattern, `${open}$1${close}`)
  }
  return output
}
