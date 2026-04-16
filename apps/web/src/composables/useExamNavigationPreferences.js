import { computed, ref, unref, watch } from 'vue'
import {
  clearExamNavigationPreferences,
  readExamNavigationPreferences,
  recordRecentExam,
  toggleFavoriteExam,
  writeExamNavigationPreferences
} from '../adapters/examNavigationPreferenceStorage.js'

export function useExamNavigationPreferences(scopeKey = '') {
  const scopedKey = computed(() => String(unref(scopeKey) || '').trim())
  const favoriteExamCodes = ref([])
  const recentExamCodes = ref([])

  function syncFromStorage() {
    const snapshot = readExamNavigationPreferences(scopedKey.value)
    favoriteExamCodes.value = [...snapshot.favoriteExamCodes]
    recentExamCodes.value = [...snapshot.recentExamCodes]
  }

  function persistSnapshot(snapshot) {
    const normalized = writeExamNavigationPreferences(scopedKey.value, snapshot)
    favoriteExamCodes.value = [...normalized.favoriteExamCodes]
    recentExamCodes.value = [...normalized.recentExamCodes]
    return normalized
  }

  function setFavoriteExamCodes(nextFavoriteExamCodes) {
    return persistSnapshot({
      favoriteExamCodes: nextFavoriteExamCodes,
      recentExamCodes: recentExamCodes.value
    })
  }

  function setRecentExamCodes(nextRecentExamCodes) {
    return persistSnapshot({
      favoriteExamCodes: favoriteExamCodes.value,
      recentExamCodes: nextRecentExamCodes
    })
  }

  function toggleFavorite(examCode) {
    const normalized = toggleFavoriteExam(scopedKey.value, examCode)
    favoriteExamCodes.value = [...normalized.favoriteExamCodes]
    recentExamCodes.value = [...normalized.recentExamCodes]
    return normalized
  }

  function recordRecent(examCode, options = {}) {
    const normalized = recordRecentExam(scopedKey.value, examCode, options)
    favoriteExamCodes.value = [...normalized.favoriteExamCodes]
    recentExamCodes.value = [...normalized.recentExamCodes]
    return normalized
  }

  function clearPreferences() {
    clearExamNavigationPreferences(scopedKey.value)
    favoriteExamCodes.value = []
    recentExamCodes.value = []
  }

  watch(scopedKey, syncFromStorage, { immediate: true })

  return {
    favoriteExamCodes,
    recentExamCodes,
    syncFromStorage,
    setFavoriteExamCodes,
    setRecentExamCodes,
    toggleFavorite,
    recordRecent,
    clearPreferences
  }
}
