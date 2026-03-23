import { ref } from 'vue'
import { addWrongBookItem, fetchWrongBook, removeWrongBookItem } from '../services/wrongBookApi'

export function useExamReviewWrongBook({ onUpdated } = {}) {
  const actionErrorText = ref('')
  const savingWrongBookByUid = ref({})
  const wrongBookByUid = ref({})

  function clearActionError() {
    actionErrorText.value = ''
  }

  function isSavingWrongBook(questionUid) {
    return Boolean(savingWrongBookByUid.value[questionUid])
  }

  function isInWrongBook(questionUid) {
    return Boolean(questionUid && wrongBookByUid.value[questionUid])
  }

  function wrongBookButtonLabel(item) {
    if (!item?.questionUid) return '加入错题本'
    if (isSavingWrongBook(item.questionUid)) {
      return isInWrongBook(item.questionUid) ? '正在移出错题本...' : '正在加入错题本...'
    }
    return isInWrongBook(item.questionUid) ? '已加入错题本' : '加入错题本'
  }

  async function syncWrongBookState() {
    try {
      const items = await fetchWrongBook()
      wrongBookByUid.value = items.reduce((map, item) => {
        if (item?.questionUid) map[item.questionUid] = true
        return map
      }, {})
    } catch {
      wrongBookByUid.value = wrongBookByUid.value || {}
    }
  }

  async function addSingleToWrongBook(item) {
    if (!item?.questionUid || isSavingWrongBook(item.questionUid)) return

    const wasInWrongBook = isInWrongBook(item.questionUid)
    savingWrongBookByUid.value = {
      ...savingWrongBookByUid.value,
      [item.questionUid]: true
    }
    actionErrorText.value = ''

    try {
      if (wasInWrongBook) {
        await removeWrongBookItem({
          year: item.year,
          questionId: item.questionId,
          questionUid: item.questionUid
        })
        const nextWrongBookByUid = { ...wrongBookByUid.value }
        delete nextWrongBookByUid[item.questionUid]
        wrongBookByUid.value = nextWrongBookByUid
      } else {
        await addWrongBookItem({
          year: item.year,
          questionId: item.questionId,
          questionUid: item.questionUid,
          count: 1
        })
        wrongBookByUid.value = {
          ...wrongBookByUid.value,
          [item.questionUid]: true
        }
      }

      if (typeof onUpdated === 'function') {
        onUpdated({
          action: wasInWrongBook ? 'removed' : 'added',
          questionUid: item.questionUid,
          year: item.year,
          questionId: item.questionId
        })
      }
    } catch (error) {
      actionErrorText.value = error?.message || (wasInWrongBook ? '取消加入错题本失败，请稍后重试' : '加入错题本失败，请稍后重试')
    } finally {
      savingWrongBookByUid.value = {
        ...savingWrongBookByUid.value,
        [item.questionUid]: false
      }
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
