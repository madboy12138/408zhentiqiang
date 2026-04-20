import { reactive, computed } from 'vue'
import {
  listUserBlocks,
  listAnnotations,
  listTrashedBlocks,
  createForkBlock,
  createInsertBlock,
  createHiddenBlock,
  updateUserBlockOverride,
  softDeleteUserBlock,
  restoreUserBlock,
  purgeExpiredTrash,
  saveAnnotation,
  updateAnnotation,
  deleteAnnotation
} from '../notes/noteBlockRepository'
import { parseGuideBlocks, hashBlockMarkdown } from '../notes/parseGuideBlocks'
import { mergeBlocksView } from '../notes/mergeBlocksView'

let noteBlockStoreInstance

function buildViewKey({ userId, examCode, pointId }) {
  return `${userId || ''}::${examCode || ''}::${pointId || ''}`
}

function createNoteBlockStore() {
  const userBlocksByKey = reactive({})
  const annotationsByKey = reactive({})
  const trashByUser = reactive({})
  const requestStateByKey = reactive({})
  const requestErrorByKey = reactive({})
  const revealedHiddenByKey = reactive({})

  async function ensureLoaded(scope) {
    if (!scope?.userId || !scope?.examCode || !scope?.pointId) return
    const key = buildViewKey(scope)
    if (requestStateByKey[key] === 'loading') return
    requestStateByKey[key] = 'loading'
    requestErrorByKey[key] = ''
    try {
      const [blocks, annotations] = await Promise.all([
        listUserBlocks(scope),
        listAnnotations(scope)
      ])
      userBlocksByKey[key] = blocks
      annotationsByKey[key] = annotations
      requestStateByKey[key] = 'success'
    } catch (error) {
      requestErrorByKey[key] = error?.message || '加载本地笔记失败'
      requestStateByKey[key] = 'failed'
    }
  }

  function ensureTrashLoaded(userId) {
    if (!userId) return Promise.resolve()
    return listTrashedBlocks({ userId })
      .then((records) => {
        trashByUser[userId] = records
      })
      .catch(() => {
        trashByUser[userId] = []
      })
  }

  function getSnapshotState(scope) {
    const key = buildViewKey(scope)
    return {
      userBlocks: userBlocksByKey[key] || [],
      annotations: annotationsByKey[key] || [],
      requestState: requestStateByKey[key] || 'idle',
      errorText: requestErrorByKey[key] || ''
    }
  }

  function getRevealedHiddenSet(scope) {
    const key = buildViewKey(scope)
    if (!revealedHiddenByKey[key]) {
      revealedHiddenByKey[key] = new Set()
    }
    return revealedHiddenByKey[key]
  }

  function toggleHiddenReveal(scope, blockId) {
    const set = getRevealedHiddenSet(scope)
    if (set.has(blockId)) {
      set.delete(blockId)
    } else {
      set.add(blockId)
    }
  }

  function buildView(scope, contentMarkdown) {
    const officialBlocks = parseGuideBlocks(contentMarkdown)
    const { userBlocks } = getSnapshotState(scope)
    return mergeBlocksView({ officialBlocks, userBlocks })
  }

  async function beginFork({ scope, officialBlock }) {
    const record = await createForkBlock({
      scope,
      blockId: officialBlock.blockId,
      markdown: officialBlock.rawMarkdown,
      officialHash: hashBlockMarkdown(officialBlock.rawMarkdown)
    })
    await ensureLoaded(scope)
    return record
  }

  async function insertBelow({ scope, anchorBlockId, markdown = '## 我的笔记\n\n' }) {
    const record = await createInsertBlock({ scope, anchorBlockId, markdown })
    await ensureLoaded(scope)
    return record
  }

  async function hideOfficial({ scope, officialBlock }) {
    const record = await createHiddenBlock({
      scope,
      blockId: officialBlock.blockId,
      officialHash: hashBlockMarkdown(officialBlock.rawMarkdown)
    })
    await ensureLoaded(scope)
    return record
  }

  async function saveOverride({ scope, userBlockId, markdown }) {
    const record = await updateUserBlockOverride({ id: userBlockId, markdown })
    await ensureLoaded(scope)
    return record
  }

  async function trashUserBlock({ scope, userBlockId }) {
    await softDeleteUserBlock(userBlockId)
    await ensureLoaded(scope)
    await ensureTrashLoaded(scope.userId)
  }

  async function restoreTrashedBlock({ scope, userBlockId }) {
    await restoreUserBlock(userBlockId)
    await ensureLoaded(scope)
    await ensureTrashLoaded(scope.userId)
  }

  async function purgeTrash(userId) {
    await purgeExpiredTrash({ userId })
    await ensureTrashLoaded(userId)
  }

  async function addAnnotation({ scope, blockId, range, color, comment }) {
    const record = await saveAnnotation({ scope, blockId, range, color, comment })
    await ensureLoaded(scope)
    return record
  }

  async function patchAnnotation({ scope, id, patch }) {
    const record = await updateAnnotation(id, patch)
    await ensureLoaded(scope)
    return record
  }

  async function removeAnnotation({ scope, id }) {
    await deleteAnnotation(id)
    await ensureLoaded(scope)
  }

  return {
    ensureLoaded,
    ensureTrashLoaded,
    buildView,
    getSnapshotState,
    getRevealedHiddenSet,
    toggleHiddenReveal,
    beginFork,
    insertBelow,
    hideOfficial,
    saveOverride,
    trashUserBlock,
    restoreTrashedBlock,
    purgeTrash,
    addAnnotation,
    patchAnnotation,
    removeAnnotation,
    getTrashForUser(userId) {
      return trashByUser[userId] || []
    }
  }
}

export function useNoteBlockStore() {
  if (!noteBlockStoreInstance) {
    noteBlockStoreInstance = createNoteBlockStore()
  }
  return noteBlockStoreInstance
}

export function useNoteBlockView(scopeGetter, contentMarkdownGetter) {
  const store = useNoteBlockStore()
  return computed(() => {
    const scope = scopeGetter()
    const contentMarkdown = contentMarkdownGetter()
    if (!scope?.userId || !scope?.examCode || !scope?.pointId) {
      const officialBlocks = parseGuideBlocks(contentMarkdown)
      return mergeBlocksView({ officialBlocks, userBlocks: [] })
    }
    return store.buildView(scope, contentMarkdown)
  })
}
