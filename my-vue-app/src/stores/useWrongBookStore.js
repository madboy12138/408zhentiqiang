import { reactive, ref } from 'vue'
import {
  addWrongBookItem,
  fetchWrongBook,
  removeWrongBookItem
} from '../repositories/wrongBookRepository'
import { getQuestionIdentity, getQuestionKey } from '../utils/questionIdentity'

// 错题本 store 维护的是“题目是否已收藏”及其附带元数据。
// 这里统一处理本地乐观更新、接口回滚和时间/次数展示，避免组件层重复拼装。

let wrongBookStore

function createWrongBookStore() {
  const itemsByKey = reactive({})
  const loading = ref(false)
  const errorText = ref('')
  const savingByKey = reactive({})

  function reset() {
    Object.keys(itemsByKey).forEach((key) => {
      delete itemsByKey[key]
    })
  }

  function clearSaving(key) {
    if (!key) return
    delete savingByKey[key]
  }

  function ensureIdentity(input) {
    const identity = getQuestionIdentity(input)
    if (!identity.questionUid && (!identity.year || !identity.questionId)) {
      return null
    }
    return identity
  }

  function ensureMetaByKey(key) {
    // 所有入口先补齐默认元数据，后续 add/remove/toggle 就能按统一结构操作。
    if (!itemsByKey[key]) {
      itemsByKey[key] = {
        collected: false,
        count: 0,
        lastTriggeredAt: null
      }
    }
    return itemsByKey[key]
  }

  function getMeta(input, fallbackYear = null) {
    return itemsByKey[getQuestionKey(input, fallbackYear)] || null
  }

  function isCollected(input, fallbackYear = null) {
    return Boolean(getMeta(input, fallbackYear)?.collected)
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

  async function sync(options = {}) {
    const { preserveOnError = false } = options
    loading.value = true
    errorText.value = ''

    try {
      // 同步时以服务端快照为准，重建整份错题本映射，避免本地残留脏状态。
      const items = await fetchWrongBook()
      reset()

      items.forEach((item) => {
        const key = getQuestionKey(item)
        if (!key) return

        itemsByKey[key] = {
          collected: true,
          count: Math.max(1, Number(item?.count || 0)),
          lastTriggeredAt: Number(item?.lastTriggeredAt || 0) || null
        }
      })
    } catch (error) {
      errorText.value = error?.message || '同步错题本失败，请稍后重试'
      if (!preserveOnError) {
        reset()
      }
      throw error
    } finally {
      loading.value = false
    }
  }

  async function add(input, options = {}) {
    const { fallbackYear = null, count = null } = options
    const key = getQuestionKey(input, fallbackYear)
    if (!key) return { ok: false, action: 'noop' }

    // 先做乐观更新，让题板上的收藏反馈立即生效；接口失败时再回滚快照。
    const snapshot = itemsByKey[key] ? { ...itemsByKey[key] } : null
    const meta = ensureMetaByKey(key)
    const nextCount = Math.max(1, Number(count ?? meta.count + 1) || 1)
    meta.collected = true
    meta.count = nextCount
    meta.lastTriggeredAt = Date.now()
    savingByKey[key] = true

    const identity = ensureIdentity(input)
    if (!identity) {
      clearSaving(key)
      return { ok: true, action: 'added' }
    }

    try {
      await addWrongBookItem({
        year: identity.year,
        questionId: identity.questionId,
        questionUid: identity.questionUid,
        count: nextCount
      })
      return { ok: true, action: 'added' }
    } catch (error) {
      if (snapshot) {
        itemsByKey[key] = snapshot
      } else {
        delete itemsByKey[key]
      }
      errorText.value = error?.message || '加入错题本失败，请稍后重试'
      return { ok: false, action: 'added', error }
    } finally {
      clearSaving(key)
    }
  }

  async function remove(input, options = {}) {
    const { fallbackYear = null } = options
    const key = getQuestionKey(input, fallbackYear)
    if (!key) return { ok: false, action: 'noop' }

    // 移除同样走乐观更新，先从本地列表里摘掉，失败再恢复原状态。
    const snapshot = itemsByKey[key] ? { ...itemsByKey[key] } : null
    delete itemsByKey[key]
    savingByKey[key] = true

    const identity = ensureIdentity(input)
    if (!identity) {
      clearSaving(key)
      return { ok: true, action: 'removed' }
    }

    try {
      await removeWrongBookItem({
        year: identity.year,
        questionId: identity.questionId,
        questionUid: identity.questionUid
      })
      return { ok: true, action: 'removed' }
    } catch (error) {
      if (snapshot) {
        itemsByKey[key] = snapshot
      }
      errorText.value = error?.message || '移出错题本失败，请稍后重试'
      return { ok: false, action: 'removed', error }
    } finally {
      clearSaving(key)
    }
  }

  async function toggle(input, options = {}) {
    if (isCollected(input, options.fallbackYear)) {
      return await remove(input, options)
    }
    return await add(input, options)
  }

  return {
    itemsByKey,
    loading,
    errorText,
    savingByKey,
    sync,
    reset,
    add,
    remove,
    toggle,
    isCollected,
    getMeta,
    formatCollectionTime
  }
}

export function useWrongBookStore() {
  if (!wrongBookStore) {
    wrongBookStore = createWrongBookStore()
  }

  return wrongBookStore
}
