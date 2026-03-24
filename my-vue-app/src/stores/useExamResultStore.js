import { ref } from 'vue'
import { fetchExamSessionResult } from '../repositories/examRepository'

export function useExamResultStore() {
  const loading = ref(false)
  const errorText = ref('')
  const result = ref(null)

  async function load(sessionId) {
    if (!sessionId) {
      result.value = null
      errorText.value = ''
      return null
    }

    loading.value = true
    errorText.value = ''

    try {
      result.value = await fetchExamSessionResult(sessionId)
      return result.value
    } catch (error) {
      result.value = null
      errorText.value = error?.message || '加载考试结果失败，请稍后重试'
      throw error
    } finally {
      loading.value = false
    }
  }

  return {
    loading,
    errorText,
    result,
    load
  }
}
