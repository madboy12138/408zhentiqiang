import {
  STORE_NOTE_BLOCKS,
  STORE_BLOCK_SNAPSHOTS,
  STORE_ANNOTATIONS,
  STORE_ATTACHMENTS,
  getNotesDb
} from './db'
import { createNoteUid } from './noteIds'

const SNAPSHOT_PER_BLOCK_LIMIT = 50
const SNAPSHOT_TTL_MS = 30 * 24 * 60 * 60 * 1000
const TRASH_TTL_MS = 30 * 24 * 60 * 60 * 1000

function now() {
  return Date.now()
}

function normalizeScope({ userId, examCode, pointId }) {
  return {
    userId: String(userId || '').trim(),
    examCode: String(examCode || '').trim(),
    pointId: String(pointId || '').trim()
  }
}

function ensureValidScope(scope, requireUser = true) {
  const normalized = normalizeScope(scope)
  if (requireUser && !normalized.userId) {
    throw new Error('保存笔记需要先登录')
  }
  if (!normalized.examCode || !normalized.pointId) {
    throw new Error('缺少科目或知识点标识，无法定位笔记')
  }
  return normalized
}

export async function listUserBlocks(scope) {
  const { userId, examCode, pointId } = ensureValidScope(scope)
  const db = await getNotesDb()
  const records = await db.getAllFromIndex(STORE_NOTE_BLOCKS, 'byScope', [userId, examCode, pointId])
  return records.filter((record) => !record.deletedAt)
}

export async function listTrashedBlocks({ userId }) {
  const normalizedUser = String(userId || '').trim()
  if (!normalizedUser) return []
  const db = await getNotesDb()
  const all = await db.getAllFromIndex(STORE_NOTE_BLOCKS, 'byUser', normalizedUser)
  const cutoff = now() - TRASH_TTL_MS
  return all
    .filter((record) => record.deletedAt && record.deletedAt >= cutoff)
    .sort((a, b) => (b.deletedAt || 0) - (a.deletedAt || 0))
}

export async function listAnnotations(scope) {
  const { userId, examCode, pointId } = ensureValidScope(scope, false)
  if (!userId) return []
  const db = await getNotesDb()
  return db.getAllFromIndex(STORE_ANNOTATIONS, 'byScope', [userId, examCode, pointId])
}

function buildBaseUserBlock({ userId, examCode, pointId, blockId, kind, anchorBlockId, officialHash }) {
  const timestamp = now()
  return {
    id: createNoteUid(),
    userId,
    examCode,
    pointId,
    blockId,
    kind,
    anchorBlockId: anchorBlockId || null,
    displayMode: 'override',
    rawInputs: [],
    aiProcessed: null,
    userOverride: null,
    officialHash: officialHash || '',
    visibility: 'private',
    createdAt: timestamp,
    updatedAt: timestamp,
    deletedAt: 0,
    syncStatus: 'local'
  }
}

export async function createForkBlock({ scope, blockId, markdown, officialHash }) {
  const { userId, examCode, pointId } = ensureValidScope(scope)
  const record = buildBaseUserBlock({ userId, examCode, pointId, blockId, kind: 'fork', officialHash })
  record.userOverride = { markdown: String(markdown || ''), editedAt: now() }
  record.displayMode = 'override'
  const db = await getNotesDb()
  await db.put(STORE_NOTE_BLOCKS, record)
  await persistSnapshot(record)
  return record
}

export async function createInsertBlock({ scope, anchorBlockId, markdown }) {
  const { userId, examCode, pointId } = ensureValidScope(scope)
  const insertBlockId = `insert-${createNoteUid()}`
  const record = buildBaseUserBlock({
    userId,
    examCode,
    pointId,
    blockId: insertBlockId,
    kind: 'insert',
    anchorBlockId
  })
  record.userOverride = { markdown: String(markdown || ''), editedAt: now() }
  const db = await getNotesDb()
  await db.put(STORE_NOTE_BLOCKS, record)
  await persistSnapshot(record)
  return record
}

export async function createHiddenBlock({ scope, blockId, officialHash }) {
  const { userId, examCode, pointId } = ensureValidScope(scope)
  const record = buildBaseUserBlock({ userId, examCode, pointId, blockId, kind: 'hidden', officialHash })
  record.displayMode = 'raw'
  const db = await getNotesDb()
  await db.put(STORE_NOTE_BLOCKS, record)
  return record
}

export async function updateUserBlockOverride({ id, markdown }) {
  const db = await getNotesDb()
  const record = await db.get(STORE_NOTE_BLOCKS, id)
  if (!record) throw new Error('笔记块不存在或已被删除')
  record.userOverride = { markdown: String(markdown || ''), editedAt: now() }
  record.displayMode = 'override'
  record.updatedAt = now()
  record.syncStatus = 'dirty'
  await db.put(STORE_NOTE_BLOCKS, record)
  await persistSnapshot(record)
  return record
}

export async function softDeleteUserBlock(id) {
  const db = await getNotesDb()
  const record = await db.get(STORE_NOTE_BLOCKS, id)
  if (!record) return null
  record.deletedAt = now()
  record.updatedAt = record.deletedAt
  record.syncStatus = 'dirty'
  await db.put(STORE_NOTE_BLOCKS, record)
  return record
}

export async function restoreUserBlock(id) {
  const db = await getNotesDb()
  const record = await db.get(STORE_NOTE_BLOCKS, id)
  if (!record) return null
  record.deletedAt = 0
  record.updatedAt = now()
  record.syncStatus = 'dirty'
  await db.put(STORE_NOTE_BLOCKS, record)
  return record
}

export async function purgeExpiredTrash({ userId }) {
  const normalizedUser = String(userId || '').trim()
  if (!normalizedUser) return 0
  const db = await getNotesDb()
  const all = await db.getAllFromIndex(STORE_NOTE_BLOCKS, 'byUser', normalizedUser)
  const cutoff = now() - TRASH_TTL_MS
  const tx = db.transaction([STORE_NOTE_BLOCKS, STORE_BLOCK_SNAPSHOTS, STORE_ATTACHMENTS], 'readwrite')
  let purged = 0
  for (const record of all) {
    if (record.deletedAt && record.deletedAt < cutoff) {
      await tx.objectStore(STORE_NOTE_BLOCKS).delete(record.id)
      purged += 1
      const snapshotStore = tx.objectStore(STORE_BLOCK_SNAPSHOTS)
      const snapshots = await snapshotStore.index('byUserBlock').getAllKeys(record.id)
      for (const key of snapshots) {
        await snapshotStore.delete(key)
      }
      const attachmentStore = tx.objectStore(STORE_ATTACHMENTS)
      const attachments = await attachmentStore.index('byOwner').getAllKeys(record.id)
      for (const key of attachments) {
        await attachmentStore.delete(key)
      }
    }
  }
  await tx.done
  return purged
}

async function persistSnapshot(record) {
  if (!record?.id) return
  const db = await getNotesDb()
  const snapshot = {
    id: createNoteUid(),
    userBlockId: record.id,
    snapshotAt: now(),
    content: {
      displayMode: record.displayMode,
      markdown: record.userOverride?.markdown || ''
    }
  }
  await db.put(STORE_BLOCK_SNAPSHOTS, snapshot)
  await trimSnapshots(record.id)
}

async function trimSnapshots(userBlockId) {
  const db = await getNotesDb()
  const snapshots = await db.getAllFromIndex(STORE_BLOCK_SNAPSHOTS, 'byUserBlock', userBlockId)
  snapshots.sort((a, b) => (b.snapshotAt || 0) - (a.snapshotAt || 0))
  const cutoff = now() - SNAPSHOT_TTL_MS
  const expiredByAge = snapshots.filter((s) => (s.snapshotAt || 0) < cutoff)
  const overflow = snapshots.slice(SNAPSHOT_PER_BLOCK_LIMIT)
  const toDelete = new Set([...expiredByAge, ...overflow].map((s) => s.id))
  if (!toDelete.size) return
  const tx = db.transaction(STORE_BLOCK_SNAPSHOTS, 'readwrite')
  for (const id of toDelete) {
    await tx.store.delete(id)
  }
  await tx.done
}

export async function listBlockSnapshots(userBlockId) {
  const db = await getNotesDb()
  const snapshots = await db.getAllFromIndex(STORE_BLOCK_SNAPSHOTS, 'byUserBlock', userBlockId)
  return snapshots.sort((a, b) => (b.snapshotAt || 0) - (a.snapshotAt || 0))
}

export async function restoreSnapshot({ userBlockId, snapshotId }) {
  const db = await getNotesDb()
  const snapshot = await db.get(STORE_BLOCK_SNAPSHOTS, snapshotId)
  const record = await db.get(STORE_NOTE_BLOCKS, userBlockId)
  if (!snapshot || !record) return null
  record.userOverride = { markdown: snapshot.content.markdown, editedAt: now() }
  record.displayMode = snapshot.content.displayMode || 'override'
  record.updatedAt = now()
  record.syncStatus = 'dirty'
  await db.put(STORE_NOTE_BLOCKS, record)
  await persistSnapshot(record)
  return record
}

export async function saveAnnotation({ scope, blockId, range, color, comment }) {
  const { userId, examCode, pointId } = ensureValidScope(scope)
  const db = await getNotesDb()
  const annotation = {
    id: createNoteUid(),
    userId,
    examCode,
    pointId,
    blockId,
    range: {
      startOffset: Number(range?.startOffset || 0),
      endOffset: Number(range?.endOffset || 0),
      quote: String(range?.quote || '')
    },
    color: color || 'yellow',
    comment: comment ? String(comment) : '',
    createdAt: now(),
    updatedAt: now(),
    syncStatus: 'local'
  }
  await db.put(STORE_ANNOTATIONS, annotation)
  return annotation
}

export async function updateAnnotation(id, patch = {}) {
  const db = await getNotesDb()
  const record = await db.get(STORE_ANNOTATIONS, id)
  if (!record) return null
  const updated = {
    ...record,
    ...(patch.color ? { color: patch.color } : {}),
    ...(Object.prototype.hasOwnProperty.call(patch, 'comment') ? { comment: String(patch.comment || '') } : {}),
    updatedAt: now(),
    syncStatus: 'dirty'
  }
  await db.put(STORE_ANNOTATIONS, updated)
  return updated
}

export async function deleteAnnotation(id) {
  const db = await getNotesDb()
  await db.delete(STORE_ANNOTATIONS, id)
}
