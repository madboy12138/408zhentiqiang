export function groupMessageParts(parts) {
  const safeParts = Array.isArray(parts) ? parts : []
  const blocks = []
  for (const part of safeParts) {
    if (part?.type === 'card') {
      const last = blocks[blocks.length - 1]
      if (last?.type === 'cards') {
        last.items.push(part)
      } else {
        blocks.push({ type: 'cards', items: [part] })
      }
      continue
    }
    blocks.push({ type: 'single', part })
  }
  return blocks
}
