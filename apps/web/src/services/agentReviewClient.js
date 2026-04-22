import { requestAgentJson } from './agentClient'

function normalizeThread(payload = {}) {
  return {
    id: String(payload?.id || ''),
    user_id: Number(payload?.user_id || 0),
    kind: String(payload?.kind || ''),
    parent_thread_id: payload?.parent_thread_id ?? null,
    title: payload?.title ?? null,
    created_at: String(payload?.created_at || ''),
    updated_at: String(payload?.updated_at || '')
  }
}

export async function createAgentReviewThread({ parentThreadId, planTaskId }) {
  const payload = await requestAgentJson('/api/v1/threads', {
    method: 'POST',
    data: {
      kind: 'review',
      client: 'web',
      parent_thread_id: String(parentThreadId || ''),
      ref: planTaskId
        ? {
            plan_task_id: String(planTaskId || '')
          }
        : undefined
    },
    defaultErrorMessage: '创建复习线程失败，请稍后重试'
  })

  return normalizeThread(payload)
}
