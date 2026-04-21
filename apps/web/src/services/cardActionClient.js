import { postCardAction } from './agentClient'

export function createIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  throw new Error('当前环境不支持 crypto.randomUUID')
}

export async function submitCardActionRequest({ cardId, actionId = 'submit', payload }) {
  return postCardAction({
    cardId,
    actionId,
    payload,
    idempotencyKey: createIdempotencyKey()
  })
}
