import { computed, ref, unref, watch } from 'vue'
import {
  clearExamNavigationPreferences,
  readExamNavigationPreferences,
  recordLastVisitedQuestion,
  recordRecentExam,
  toggleFavoriteExam,
  writeExamNavigationPreferences
} from '../adapters/examNavigationPreferenceStorage.js'

export function useExamNavigationPreferences(scopeKey = '') {
  const scopedKey = computed(() => String(unref(scopeKey) || '').trim())
  const favoriteExamCodes = ref([])
  const recentExamCodes = ref([])
  const lastVisitedQuestion = ref(null)

  function syncFromStorage() {
    const snapshot = readExamNavigationPreferences(scopedKey.value)
    favoriteExamCodes.value = [...snapshot.favoriteExamCodes]
    recentExamCodes.value = [...snapshot.recentExamCodes]
    lastVisitedQuestion.value = snapshot.lastVisitedQuestion ? { ...snapshot.lastVisitedQuestion } : null
  }

  function applyNormalized(normalized) {
    favoriteExamCodes.value = [...normalized.favoriteExamCodes]
    recentExamCodes.value = [...normalized.recentExamCodes]
    lastVisitedQuestion.value = normalized.lastVisitedQuestion ? { ...normalized.lastVisitedQuestion } : null
    return normalized
  }

  function persistSnapshot(snapshot) {
    return applyNormalized(writeExamNavigationPreferences(scopedKey.value, snapshot))
  }

  function setFavoriteExamCodes(nextFavoriteExamCodes) {
    return persistSnapshot({
      favoriteExamCodes: nextFavoriteExamCodes,
      recentExamCodes: recentExamCodes.value,
      lastVisitedQuestion: lastVisitedQuestion.value
    })
  }

  function setRecentExamCodes(nextRecentExamCodes) {
    return persistSnapshot({
      favoriteExamCodes: favoriteExamCodes.value,
      recentExamCodes: nextRecentExamCodes,
      lastVisitedQuestion: lastVisitedQuestion.value
    })
  }

  function toggleFavorite(examCode) {
    return applyNormalized(toggleFavoriteExam(scopedKey.value, examCode))
  }

  function recordRecent(examCode, options = {}) {
    return applyNormalized(recordRecentExam(scopedKey.value, examCode, options))
  }

  function recordLastVisited(question) {
    return applyNormalized(recordLastVisitedQuestion(scopedKey.value, question))
  }

  function clearPreferences() {
    clearExamNavigationPreferences(scopedKey.value)
    favoriteExamCodes.value = []
    recentExamCodes.value = []
    lastVisitedQuestion.value = null
  }

  watch(scopedKey, syncFromStorage, { immediate: true })

  return {
    favoriteExamCodes,
    recentExamCodes,
    lastVisitedQuestion,
    syncFromStorage,
    setFavoriteExamCodes,
    setRecentExamCodes,
    toggleFavorite,
    recordRecent,
    recordLastVisited,
    clearPreferences
  }
}
