import { reactive } from 'vue'
import { resolveKnowledgeGuide } from '../repositories/knowledgeGuideRepository'

let knowledgeGuideStore

function buildGuideCacheKey({ examCode = '', section = '', chapterId = '', pointId = '' } = {}) {
  return [
    String(examCode || '').trim(),
    String(section || '').trim(),
    String(chapterId || '').trim(),
    String(pointId || '').trim()
  ].join('::')
}

function createKnowledgeGuideStore() {
  const guideByKey = reactive({})
  const requestStateByKey = reactive({})
  const requestErrorByKey = reactive({})
  const pendingRequestByKey = reactive({})

  async function ensureGuide(params, options = {}) {
    const { force = false } = options
    const key = buildGuideCacheKey(params)
    if (!params?.examCode || !params?.section) {
      guideByKey[key] = { guide: null, resolvedKind: '', hasExactMatch: false }
      requestStateByKey[key] = 'idle'
      requestErrorByKey[key] = ''
      return guideByKey[key]
    }

    if (!force && requestStateByKey[key] === 'success') {
      return guideByKey[key]
    }

    if (pendingRequestByKey[key] && !force) {
      return pendingRequestByKey[key]
    }

    requestStateByKey[key] = 'loading'
    requestErrorByKey[key] = ''

    const requestPromise = resolveKnowledgeGuide(params)
      .then((payload) => {
        guideByKey[key] = payload
        requestStateByKey[key] = 'success'
        requestErrorByKey[key] = ''
        return payload
      })
      .catch((error) => {
        guideByKey[key] = { guide: null, resolvedKind: '', hasExactMatch: false }
        requestStateByKey[key] = 'failed'
        requestErrorByKey[key] = error?.message || '获取知识点讲解失败，请稍后重试'
        throw error
      })
      .finally(() => {
        delete pendingRequestByKey[key]
      })

    pendingRequestByKey[key] = requestPromise
    return requestPromise
  }

  function getGuideState(params) {
    const key = buildGuideCacheKey(params)
    const cached = guideByKey[key] || { guide: null, resolvedKind: '', hasExactMatch: false }
    return {
      ...cached,
      requestState: requestStateByKey[key] || 'idle',
      errorText: requestErrorByKey[key] || ''
    }
  }

  return {
    ensureGuide,
    getGuideState
  }
}

export function useKnowledgeGuideStore() {
  if (!knowledgeGuideStore) {
    knowledgeGuideStore = createKnowledgeGuideStore()
  }

  return knowledgeGuideStore
}
