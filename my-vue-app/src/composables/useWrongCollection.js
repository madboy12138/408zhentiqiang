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

export function useWrongCollection() {
  const wrongCollection = reactive({})

  function parseWrongKey(key) {
    const [yearText, questionIdText] = String(key).split('-')
    const year = Number(yearText)
    const questionId = Number(questionIdText)
    if (!Number.isFinite(year) || !Number.isFinite(questionId) || year <= 0 || questionId <= 0) {
      return null
    }
    return { year, questionId }
  }

  function resetWrongCollection() {
    Object.keys(wrongCollection).forEach((key) => {
      delete wrongCollection[key]
    })
  }

  async function syncWrongCollectionFromServer() {
    try {
      const items = await fetchWrongBook()
      resetWrongCollection()
      items.forEach((item) => {
        const year = Number(item?.year)
        const questionId = Number(item?.questionId)
        if (!Number.isFinite(year) || !Number.isFinite(questionId)) return
        const key = `${year}-${questionId}`
        wrongCollection[key] = {
          collected: true,
          count: Number(item?.count) || 1,
          lastTriggeredAt: Number(item?.lastTriggeredAt) || null
        }
      })
    } catch {
      resetWrongCollection()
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

  function markWrongCollectionByKey(key) {
    const meta = ensureWrongMeta(key)
    meta.collected = true
    meta.count += 1
    meta.lastTriggeredAt = Date.now()

    const parsed = parseWrongKey(key)
    if (!parsed) return
    addWrongBookItem({
      year: parsed.year,
      questionId: parsed.questionId,
      count: meta.count
    }).catch(() => {})
  }

  function toggleWrongByKey(key) {
    const meta = ensureWrongMeta(key)
    const parsed = parseWrongKey(key)
    if (meta.collected) {
      meta.collected = false
      if (parsed) {
        removeWrongBookItem({ year: parsed.year, questionId: parsed.questionId }).catch(() => {
          meta.collected = true
        })
      }
      return
    }
    markWrongCollectionByKey(key)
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
