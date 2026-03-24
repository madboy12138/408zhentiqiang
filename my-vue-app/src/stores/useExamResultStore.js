import { ref } from 'vue'
import { fetchExamSessionResult } from '../repositories/examRepository'

export function useExamResultStore() {
  // 结果页 store 保持极简：只关心当前会话结果快照，不承担额外导航或派生逻辑。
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
      // 每次切换 sessionId 都直接用最新结果覆盖旧快照，避免上一场考试数据残留。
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
