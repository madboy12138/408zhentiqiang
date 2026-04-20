import { openDB } from 'idb'

const DB_NAME = 'zhentiqiang-notes'
const DB_VERSION = 1

export const STORE_NOTE_BLOCKS = 'noteBlocks'
export const STORE_ANNOTATIONS = 'annotations'
export const STORE_ATTACHMENTS = 'attachments'
export const STORE_BLOCK_SNAPSHOTS = 'blockSnapshots'

let dbPromise = null

function createDatabase() {
  if (typeof indexedDB === 'undefined') {
    return Promise.reject(new Error('当前浏览器不支持 IndexedDB，笔记功能无法使用'))
  }

  return openDB(DB_NAME, DB_VERSION, {
    upgrade(db) {
      if (!db.objectStoreNames.contains(STORE_NOTE_BLOCKS)) {
        const store = db.createObjectStore(STORE_NOTE_BLOCKS, { keyPath: 'id' })
        store.createIndex('byScope', ['userId', 'examCode', 'pointId'])
        store.createIndex('byBlockId', ['userId', 'examCode', 'pointId', 'blockId'])
        store.createIndex('byUser', 'userId')
        store.createIndex('byUpdatedAt', 'updatedAt')
        store.createIndex('byTrashState', ['userId', 'deletedAt'])
      }

      if (!db.objectStoreNames.contains(STORE_ANNOTATIONS)) {
        const store = db.createObjectStore(STORE_ANNOTATIONS, { keyPath: 'id' })
        store.createIndex('byScope', ['userId', 'examCode', 'pointId'])
        store.createIndex('byBlock', ['userId', 'examCode', 'pointId', 'blockId'])
      }

      if (!db.objectStoreNames.contains(STORE_ATTACHMENTS)) {
        const store = db.createObjectStore(STORE_ATTACHMENTS, { keyPath: 'id' })
        store.createIndex('byOwner', 'ownerBlockId')
        store.createIndex('byUser', 'userId')
      }

      if (!db.objectStoreNames.contains(STORE_BLOCK_SNAPSHOTS)) {
        const store = db.createObjectStore(STORE_BLOCK_SNAPSHOTS, { keyPath: 'id' })
        store.createIndex('byUserBlock', 'userBlockId')
        store.createIndex('bySnapshotAt', 'snapshotAt')
      }
    }
  })
}

export function getNotesDb() {
  if (!dbPromise) {
    dbPromise = createDatabase().catch((error) => {
      dbPromise = null
      throw error
    })
  }
  return dbPromise
}

export async function resetNotesDbForTesting() {
  if (typeof indexedDB === 'undefined') return
  if (dbPromise) {
    const db = await dbPromise.catch(() => null)
    if (db) db.close()
  }
  dbPromise = null
  await new Promise((resolve) => {
    const request = indexedDB.deleteDatabase(DB_NAME)
    request.onsuccess = () => resolve()
    request.onerror = () => resolve()
    request.onblocked = () => resolve()
  })
}
