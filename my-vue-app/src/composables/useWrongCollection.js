/**
 * useWrongCollection
 * 错题收录仓储管理（收录/取消、计数、清理、时间格式化）。
 */
import { reactive } from 'vue'
import {
  addWrongBookItem,
  fetchWrongBook,
  removeWrongBookItem
} from '../services/wrongBookApi'
import { getQuestionIdentity, getQuestionKey } from '../utils/questionIdentity'

export function useWrongCollection() {
  const wrongCollection = reactive({})

  function resolveIdentity(input) {
    const identity = getQuestionIdentity(input)
    if (!identity.questionUid && (!identity.year || !identity.questionId)) {
      return null
    }
    return identity
  }

  function resetWrongCollection() {
    Object.keys(wrongCollection).forEach((key) => {
      delete wrongCollection[key]
    })
  }

  async function syncWrongCollectionFromServer(options = {}) {
    const { preserveOnError = false } = options
    try {
      const items = await fetchWrongBook()
      resetWrongCollection()
      items.forEach((item) => {
        const key = getQuestionKey(item)
        if (!key) return
        wrongCollection[key] = {
          collected: true,
          count: Number(item?.count) || 1,
          lastTriggeredAt: Number(item?.lastTriggeredAt) || null
        }
      })
    } catch {
      if (!preserveOnError) {
        resetWrongCollection()
      }
    }
  }

  function ensureWrongMeta(key) {
    if (!wrongCollection[key]) {
      wrongCollection[key] = {
        collected: false,
        count: 0,
        lastTriggeredAt: null
      }
    }
    return wrongCollection[key]
  }

  function cloneWrongMeta(key) {
    if (!wrongCollection[key]) return null
    return { ...wrongCollection[key] }
  }

  function restoreWrongMeta(key, snapshot) {
    if (!snapshot) {
      delete wrongCollection[key]
      return
    }
    wrongCollection[key] = { ...snapshot }
  }

  function removeWrongMeta(key) {
    delete wrongCollection[key]
  }

  function queueServerSync() {
    syncWrongCollectionFromServer({ preserveOnError: true }).catch(() => {})
  }

  function markWrongCollectionByKey(input) {
    const key = getQuestionKey(input)
    if (!key) return Promise.resolve({ ok: false, action: 'noop' })
    const snapshot = cloneWrongMeta(key)
    const meta = ensureWrongMeta(key)
    meta.collected = true
    meta.count += 1
    meta.lastTriggeredAt = Date.now()

    const identity = resolveIdentity(input)
    if (!identity) {
      return Promise.resolve({ ok: true, action: 'added' })
    }
    return addWrongBookItem({
      year: identity.year,
      questionId: identity.questionId,
      questionUid: identity.questionUid,
      count: meta.count
    })
      .then(() => {
        queueServerSync()
        return { ok: true, action: 'added' }
      })
      .catch((error) => {
        restoreWrongMeta(key, snapshot)
        return { ok: false, action: 'added', error }
      })
  }

  function toggleWrongByKey(input) {
    const key = getQuestionKey(input)
    if (!key) return Promise.resolve({ ok: false, action: 'noop' })
    const meta = ensureWrongMeta(key)
    const identity = resolveIdentity(input)
    if (meta.collected) {
      const snapshot = cloneWrongMeta(key)
      removeWrongMeta(key)
      if (!identity) {
        return Promise.resolve({ ok: true, action: 'removed' })
      }
      return removeWrongBookItem({
          year: identity.year,
          questionId: identity.questionId,
          questionUid: identity.questionUid
        })
          .then(() => {
            queueServerSync()
            return { ok: true, action: 'removed' }
          })
          .catch((error) => {
            restoreWrongMeta(key, snapshot)
            return { ok: false, action: 'removed', error }
          })
    }
    return markWrongCollectionByKey(input)
  }

  function formatCollectionTime(timestamp) {
    if (!timestamp) return '--'
    return new Date(timestamp).toLocaleString('zh-CN', {
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    })
  }

  return {
    wrongCollection,
    markWrongCollectionByKey,
    toggleWrongByKey,
    formatCollectionTime,
    syncWrongCollectionFromServer,
    resetWrongCollection
  }
}
