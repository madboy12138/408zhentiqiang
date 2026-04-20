const BLOCK_ID_COMMENT = /^\s*<!--\s*block-id:\s*([A-Za-z0-9_-]+)\s*-->\s*$/
const HEADING_LINE = /^(#{2,3})\s+(.*)$/

function createFallbackBlockId(heading, order) {
  const safe = String(heading || 'block')
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9\u4e00-\u9fa5]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 48)
  return `fallback-${order}-${safe || 'untitled'}`
}

export function parseGuideBlocks(markdown = '') {
  const source = typeof markdown === 'string' ? markdown : ''
  const lines = source.split(/\r?\n/)

  const blocks = []
  let pendingBlockId = ''
  let preambleBuffer = []
  let current = null
  let order = 0

  function flushCurrent() {
    if (!current) return
    current.rawMarkdown = current.bodyLines.join('\n').trimEnd()
    delete current.bodyLines
    blocks.push(current)
    current = null
  }

  for (const line of lines) {
    const anchorMatch = line.match(BLOCK_ID_COMMENT)
    if (anchorMatch) {
      pendingBlockId = anchorMatch[1]
      continue
    }

    const headingMatch = line.match(HEADING_LINE)
    if (headingMatch) {
      flushCurrent()
      const level = headingMatch[1].length
      const heading = headingMatch[2].trim()
      order += 1
      const blockId = pendingBlockId || createFallbackBlockId(heading, order)
      const hasStableAnchor = Boolean(pendingBlockId)
      pendingBlockId = ''

      if (preambleBuffer.length && !blocks.length) {
        const preambleText = preambleBuffer.join('\n').trim()
        if (preambleText) {
          blocks.push({
            blockId: '__preamble__',
            level: 1,
            heading: '',
            rawMarkdown: preambleText,
            order: 0,
            hasStableAnchor: false,
            isPreamble: true
          })
        }
        preambleBuffer = []
      }

      current = {
        blockId,
        level,
        heading,
        rawMarkdown: '',
        order,
        hasStableAnchor,
        isPreamble: false,
        bodyLines: [line]
      }
      continue
    }

    if (current) {
      current.bodyLines.push(line)
    } else {
      preambleBuffer.push(line)
    }
  }

  flushCurrent()

  if (!blocks.length && preambleBuffer.length) {
    const preambleText = preambleBuffer.join('\n').trim()
    if (preambleText) {
      blocks.push({
        blockId: '__preamble__',
        level: 1,
        heading: '',
        rawMarkdown: preambleText,
        order: 0,
        hasStableAnchor: false,
        isPreamble: true
      })
    }
  }

  return blocks
}

export function hashBlockMarkdown(markdown = '') {
  const source = String(markdown || '')
  let hash = 0
  for (let i = 0; i < source.length; i += 1) {
    hash = (hash * 31 + source.charCodeAt(i)) | 0
  }
  return `h${(hash >>> 0).toString(36)}_${source.length}`
}
