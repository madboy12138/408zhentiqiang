import { hashBlockMarkdown } from './parseGuideBlocks'

function resolveDisplayMarkdown(userBlock, officialRawMarkdown) {
  if (!userBlock) return officialRawMarkdown
  if (userBlock.displayMode === 'override' && userBlock.userOverride) {
    return userBlock.userOverride.markdown
  }
  if (userBlock.displayMode === 'ai' && userBlock.aiProcessed) {
    return userBlock.aiProcessed.markdown
  }
  if (userBlock.userOverride) return userBlock.userOverride.markdown
  return officialRawMarkdown
}

export function mergeBlocksView({ officialBlocks = [], userBlocks = [] } = {}) {
  const overridesByBlockId = new Map()
  const insertsByAnchor = new Map()
  const hiddenByBlockId = new Map()

  for (const userBlock of userBlocks) {
    if (!userBlock || userBlock.deletedAt) continue
    if (userBlock.kind === 'fork') {
      overridesByBlockId.set(userBlock.blockId, userBlock)
    } else if (userBlock.kind === 'hidden') {
      hiddenByBlockId.set(userBlock.blockId, userBlock)
    } else if (userBlock.kind === 'insert' && userBlock.anchorBlockId) {
      if (!insertsByAnchor.has(userBlock.anchorBlockId)) {
        insertsByAnchor.set(userBlock.anchorBlockId, [])
      }
      insertsByAnchor.get(userBlock.anchorBlockId).push(userBlock)
    }
  }

  for (const list of insertsByAnchor.values()) {
    list.sort((a, b) => (a.createdAt || 0) - (b.createdAt || 0))
  }

  const view = []
  let hiddenCount = 0

  for (const official of officialBlocks) {
    if (hiddenByBlockId.has(official.blockId)) {
      hiddenCount += 1
      view.push({
        kind: 'hidden-placeholder',
        blockId: official.blockId,
        official,
        userBlock: hiddenByBlockId.get(official.blockId)
      })
      continue
    }

    const override = overridesByBlockId.get(official.blockId)
    const hashChanged = Boolean(
      override?.officialHash && hashBlockMarkdown(official.rawMarkdown) !== override.officialHash
    )

    view.push({
      kind: 'official',
      blockId: official.blockId,
      official,
      userBlock: override || null,
      displayMarkdown: resolveDisplayMarkdown(override, official.rawMarkdown),
      hashChanged,
      editable: !official.isPreamble && official.hasStableAnchor
    })

    const inserts = insertsByAnchor.get(official.blockId) || []
    for (const insertBlock of inserts) {
      view.push({
        kind: 'inserted',
        blockId: insertBlock.blockId,
        official: null,
        userBlock: insertBlock,
        displayMarkdown: insertBlock.userOverride?.markdown || '',
        editable: true
      })
    }
  }

  return { items: view, hiddenCount }
}
