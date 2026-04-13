import { computed, ref } from 'vue'
import { isChoiceQuestionType } from '../question-types/registry'

export function useExamReviewWrongBook({ wrongBookStore, examCode = '', onUpdated } = {}) {
  const store = wrongBookStore
  const normalizedExamCode = String(examCode || '').trim()
  const actionErrorText = ref('')
  const isBatchAddingWrongBook = ref(false)
  const batchHintText = '仅加入已作答且判错的客观题；主观题、未答题和正确题不会加入错题本。'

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

  function isObjectiveWrongReviewItem(item) {
    const selectedOption = String(item?.selectedOption || '').trim().toUpperCase()
    const correctAnswer = String(item?.correctAnswer || item?.answer || '').trim().toUpperCase()
    return Boolean(
      isChoiceQuestionType(item?.type) && selectedOption && correctAnswer && selectedOption !== correctAnswer
    )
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

  function collectObjectiveWrongItems(items = []) {
    const seen = new Set()
    return (Array.isArray(items) ? items : []).filter((item) => {
      const questionUid = String(item?.questionUid || '').trim()
      if (!questionUid || seen.has(questionUid) || !isObjectiveWrongReviewItem(item)) return false
      seen.add(questionUid)
      return true
    })
  }

  function collectAddableObjectiveWrongItems(items = []) {
    return collectObjectiveWrongItems(items).filter((item) => {
      return !isInWrongBook(item.questionUid) && !isSavingWrongBook(item.questionUid)
    })
  }

  function canBatchAddToWrongBook(items = []) {
    return !isBatchAddingWrongBook.value && collectAddableObjectiveWrongItems(items).length > 0
  }

  function wrongBookBatchButtonLabel(items = []) {
    if (isBatchAddingWrongBook.value) return '正在加入客观错题...'

    const addableCount = collectAddableObjectiveWrongItems(items).length
    if (addableCount > 0) return `一键加入 ${addableCount} 道客观错题`

    return collectObjectiveWrongItems(items).length > 0 ? '客观错题已全部加入' : '暂无客观错题可加入'
  }

  async function syncWrongBookState() {
    try {
      await store.sync({
        ...(normalizedExamCode ? { examCode: normalizedExamCode } : {}),
        preserveOnError: true
      })
    } catch {
      // Keep current state if sync fails.
    }
  }

  async function addSingleToWrongBook(item) {
    if (!item?.questionUid || isSavingWrongBook(item.questionUid)) return

    actionErrorText.value = ''
    const wasInWrongBook = isInWrongBook(item.questionUid)
    const result = await (wasInWrongBook
      ? store.remove(item, normalizedExamCode ? { examCode: normalizedExamCode } : undefined)
      : store.add(item, {
          ...(normalizedExamCode ? { examCode: normalizedExamCode } : {}),
          count: 1
        }))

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

  async function addObjectiveWrongItemsToWrongBook(items = []) {
    if (isBatchAddingWrongBook.value) return

    const targets = collectAddableObjectiveWrongItems(items)
    if (!targets.length) return

    actionErrorText.value = ''
    isBatchAddingWrongBook.value = true

    try {
      const results = await Promise.allSettled(
        targets.map((item) => store.add(item, {
          ...(normalizedExamCode ? { examCode: normalizedExamCode } : {}),
          count: 1
        }))
      )
      let successCount = 0
      let failedCount = 0

      results.forEach((settled, index) => {
        const result = settled.status === 'fulfilled' ? settled.value : null
        if (settled.status !== 'fulfilled' || result?.ok === false) {
          failedCount += 1
          return
        }

        successCount += 1
        const item = targets[index]
        if (typeof onUpdated === 'function') {
          onUpdated({
            action: 'added',
            questionUid: item.questionUid,
            year: item.year,
            questionId: item.questionId
          })
        }
      })

      if (failedCount > 0) {
        actionErrorText.value =
          successCount > 0
            ? `已加入 ${successCount} 道，${failedCount} 道失败，请稍后重试`
            : '加入客观错题失败，请稍后重试'
      }
    } finally {
      isBatchAddingWrongBook.value = false
    }
  }

  return {
    actionErrorText,
    batchHintText,
    canBatchAddToWrongBook,
    clearActionError,
    collectAddableObjectiveWrongItems,
    collectObjectiveWrongItems,
    isBatchAddingWrongBook,
    isSavingWrongBook,
    isInWrongBook,
    wrongBookBatchButtonLabel,
    wrongBookButtonLabel,
    syncWrongBookState,
    addSingleToWrongBook,
    addObjectiveWrongItemsToWrongBook
  }
}
