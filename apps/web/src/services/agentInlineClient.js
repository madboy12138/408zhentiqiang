import { requestAgentJson } from './agentClient'

function randomByte() {
  return Math.floor(Math.random() * 256) & 0xff
}

function bytesToUuid(bytes) {
  bytes[6] = (bytes[6] & 0x0f) | 0x40
  bytes[8] = (bytes[8] & 0x3f) | 0x80
  const hex = Array.from(bytes, (value) => value.toString(16).padStart(2, '0'))
  return [
    hex.slice(0, 4).join(''),
    hex.slice(4, 6).join(''),
    hex.slice(6, 8).join(''),
    hex.slice(8, 10).join(''),
    hex.slice(10, 16).join('')
  ].join('-')
}

export function createInlineIdempotencyKey() {
  const cryptoApi = globalThis.crypto
  if (cryptoApi && typeof cryptoApi.randomUUID === 'function') {
    return cryptoApi.randomUUID()
  }

  const bytes = new Uint8Array(16)
  if (cryptoApi && typeof cryptoApi.getRandomValues === 'function') {
    cryptoApi.getRandomValues(bytes)
  } else {
    for (let index = 0; index < bytes.length; index += 1) {
      bytes[index] = randomByte()
    }
  }
  return bytesToUuid(bytes)
}

export async function createHomeInlineThread({ parentThreadId }) {
  const normalizedParentThreadId = String(parentThreadId || '').trim()
  if (!normalizedParentThreadId) {
    throw new Error('缺少工作台线程')
  }

  return requestAgentJson(`/api/v1/threads/${encodeURIComponent(normalizedParentThreadId)}/inline`, {
    method: 'POST',
    defaultErrorMessage: '创建 Agent 对话失败，请稍后重试'
  })
}

export async function postInlineMessage({
  threadId,
  text,
  idempotencyKey = createInlineIdempotencyKey(),
  sourceChipId = '',
  sourceChipSetId = ''
}) {
  const normalizedThreadId = String(threadId || '').trim()
  if (!normalizedThreadId) {
    throw new Error('缺少 inline thread')
  }

  const textPart = { type: 'text', text: String(text || '') }
  if (sourceChipId) textPart.source_chip_id = String(sourceChipId)
  if (sourceChipSetId) textPart.source_chip_set_id = String(sourceChipSetId)

  return requestAgentJson(`/api/v1/threads/${encodeURIComponent(normalizedThreadId)}/messages`, {
    method: 'POST',
    data: {
      role: 'user',
      content: [textPart],
      idempotency_key: idempotencyKey
    },
    headers: {
      'Idempotency-Key': idempotencyKey
    },
    defaultErrorMessage: '发送消息失败，请稍后重试'
  })
}

export async function cancelInlineTurn({ threadId }) {
  const normalizedThreadId = String(threadId || '').trim()
  if (!normalizedThreadId) {
    throw new Error('缺少 inline thread')
  }

  return requestAgentJson(
    `/api/v1/threads/${encodeURIComponent(normalizedThreadId)}/turns:cancel`,
    {
      method: 'POST',
      defaultErrorMessage: '停止回复失败，请稍后重试'
    }
  )
}
