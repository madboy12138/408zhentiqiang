import { computed, ref } from 'vue'

export function useExamReviewWrongBook({ wrongBookStore, onUpdated } = {}) {
  const store = wrongBookStore
  const actionErrorText = ref('')

  const wrongBookByUid = computed(() => {
    return Object.entries(store.itemsByKey).reduce((map, [key, meta]) => {
      if (meta?.collected && key) {
        map[key] = true
      }
      return map
    }, {})
  })

  function clearActionError() {
    actionErrorText.value = ''
  }

  function isSavingWrongBook(questionUid) {
    return Boolean(store.savingByKey[String(questionUid || '')])
  }

  function isInWrongBook(questionUid) {
    return Boolean(questionUid && wrongBookByUid.value[String(questionUid)])
  }

  function wrongBookButtonLabel(item) {
    const questionUid = item?.questionUid || ''
    if (!questionUid) return '加入错题本'
    if (isSavingWrongBook(questionUid)) {
      return isInWrongBook(questionUid) ? '正在移出错题本...' : '正在加入错题本...'
    }
    return isInWrongBook(questionUid) ? '已加入错题本' : '加入错题本'
  }

  async function syncWrongBookState() {
    try {
      await store.sync({ preserveOnError: true })
    } catch {
      // Keep current state if sync fails.
    }
  }

  async function addSingleToWrongBook(item) {
    if (!item?.questionUid || isSavingWrongBook(item.questionUid)) return

    actionErrorText.value = ''
    const wasInWrongBook = isInWrongBook(item.questionUid)
    const result = await (wasInWrongBook ? store.remove(item) : store.add(item, { count: 1 }))

    if (result?.ok === false) {
      actionErrorText.value = result?.error?.message || (wasInWrongBook ? '取消加入错题本失败，请稍后重试' : '加入错题本失败，请稍后重试')
      return
    }

    if (typeof onUpdated === 'function') {
      onUpdated({
        action: wasInWrongBook ? 'removed' : 'added',
        questionUid: item.questionUid,
        year: item.year,
        questionId: item.questionId
      })
    }
  }

  return {
    actionErrorText,
    clearActionError,
    isSavingWrongBook,
    isInWrongBook,
    wrongBookButtonLabel,
    syncWrongBookState,
    addSingleToWrongBook
  }
}
