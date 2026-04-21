import { onBeforeUnmount } from 'vue'
import { readAuthSession, subscribeAuthSession } from '../adapters/authSessionStorage'
import { buildAgentThreadStreamUrl } from './agentClient'

function parseSseEventChunk(chunk) {
  const event = {
    id: '',
    name: 'message',
    dataLines: []
  }

  chunk.split('\n').forEach((rawLine) => {
    const line = rawLine.endsWith('\r') ? rawLine.slice(0, -1) : rawLine
    if (!line) return
    if (line.startsWith(':')) return

    const separatorIndex = line.indexOf(':')
    const field = separatorIndex === -1 ? line : line.slice(0, separatorIndex)
    const value = separatorIndex === -1 ? '' : line.slice(separatorIndex + 1).replace(/^ /, '')

    if (field === 'event') {
      event.name = value || 'message'
      return
    }

    if (field === 'id') {
      event.id = value
      return
    }

    if (field === 'data') {
      event.dataLines.push(value)
    }
  })

  return event
}

async function readSseStream(response, { signal, onEvent, onEventId } = {}) {
  const reader = response.body?.getReader()
  if (!reader) {
    throw new Error('事件流响应缺少 body')
  }

  const decoder = new TextDecoder()
  let buffer = ''
  let currentEvent = {
    id: '',
    name: 'message',
    dataLines: []
  }

  const emitEvent = () => {
    const hasDispatchableEvent =
      currentEvent.dataLines.length > 0 || currentEvent.id || currentEvent.name !== 'message'

    if (!hasDispatchableEvent) {
      currentEvent = {
        id: '',
        name: 'message',
        dataLines: []
      }
      return
    }

    const rawData = currentEvent.dataLines.join('\n')
    let payload = null
    if (rawData) {
      try {
        payload = JSON.parse(rawData)
      } catch {
        payload = rawData
      }
    }

    if (typeof onEvent === 'function') {
      onEvent(currentEvent.name, payload, {
        eventId: currentEvent.id
      })
    }

    if (typeof onEventId === 'function' && currentEvent.id) {
      onEventId(currentEvent.id)
    }

    currentEvent = {
      id: '',
      name: 'message',
      dataLines: []
    }
  }

  while (true) {
    const { value, done } = await reader.read()
    if (done) {
      break
    }

    buffer += decoder.decode(value, { stream: true })
    let lineBreakIndex = buffer.indexOf('\n')

    while (lineBreakIndex !== -1) {
      const rawLine = buffer.slice(0, lineBreakIndex)
      buffer = buffer.slice(lineBreakIndex + 1)
      const line = rawLine.endsWith('\r') ? rawLine.slice(0, -1) : rawLine

      if (!line) {
        emitEvent()
      } else if (line.startsWith(':')) {
        // 心跳注释行，不进入事件分发。
      } else {
        const separatorIndex = line.indexOf(':')
        const field = separatorIndex === -1 ? line : line.slice(0, separatorIndex)
        const value = separatorIndex === -1 ? '' : line.slice(separatorIndex + 1).replace(/^ /, '')

        if (field === 'event') {
          currentEvent.name = value || 'message'
        } else if (field === 'id') {
          currentEvent.id = value
        } else if (field === 'data') {
          currentEvent.dataLines.push(value)
        }
      }

      lineBreakIndex = buffer.indexOf('\n')
    }

    if (signal?.aborted) {
      reader.cancel().catch(() => {})
      break
    }
  }

  if (buffer.trim()) {
    const trailingEvent = parseSseEventChunk(buffer)
    if (trailingEvent.dataLines.length > 0 || trailingEvent.id || trailingEvent.name !== 'message') {
      currentEvent = trailingEvent
      emitEvent()
    }
  } else if (currentEvent.dataLines.length > 0 || currentEvent.id || currentEvent.name !== 'message') {
    emitEvent()
  }
}

export function createAgentSseClient({ reconnectDelayMs = 2000, onEvent, onStatus } = {}) {
  let eventController = null
  let reconnectTimer = null
  let disposed = false
  let connectNonce = 0
  let lastEventId = ''
  let currentThreadId = ''
  let authSessionUnsubscribe = null
  let reconnectCount = 0

  function clearReconnectTimer() {
    if (!reconnectTimer) return
    window.clearTimeout(reconnectTimer)
    reconnectTimer = null
  }

  function closeEventController() {
    if (!eventController) return
    eventController.abort()
    eventController = null
  }

  function detachAuthSessionSubscription() {
    if (!authSessionUnsubscribe) return
    authSessionUnsubscribe()
    authSessionUnsubscribe = null
  }

  function cleanupConnection() {
    clearReconnectTimer()
    closeEventController()
    detachAuthSessionSubscription()
  }

  function disconnect() {
    connectNonce += 1
    reconnectCount = 0
    cleanupConnection()
    if (typeof onStatus === 'function') {
      onStatus('idle', '')
    }
  }

  function dispose() {
    disposed = true
    disconnect()
  }

  function scheduleReconnect(threadId) {
    if (disposed) return
    clearReconnectTimer()
    reconnectTimer = window.setTimeout(() => {
      void connect({ threadId })
    }, reconnectDelayMs)
  }

  function ensureAuthSessionSubscription() {
    if (authSessionUnsubscribe) return
    authSessionUnsubscribe = subscribeAuthSession((session) => {
      if (!session?.accessToken) {
        disconnect()
      }
    })
  }

  async function connect({ threadId, lastEventId: initialLastEventId } = {}) {
    const normalizedThreadId = String(threadId || '').trim()
    if (!normalizedThreadId || disposed) return

    connectNonce += 1
    const requestNonce = connectNonce
    if (currentThreadId !== normalizedThreadId) {
      currentThreadId = normalizedThreadId
      lastEventId = String(initialLastEventId || '').trim()
    }
    reconnectCount = 0
    cleanupConnection()
    ensureAuthSessionSubscription()

    const session = readAuthSession()
    if (!session?.accessToken) {
      if (typeof onStatus === 'function') {
        onStatus('idle', '请先登录')
      }
      cleanupConnection()
      return
    }

    const controller = new AbortController()
    eventController = controller
    const url = buildAgentThreadStreamUrl(normalizedThreadId)
    const headers = {
      Authorization: `Bearer ${session.accessToken}`,
      Accept: 'text/event-stream',
      'Cache-Control': 'no-cache',
      ...(lastEventId ? { 'Last-Event-ID': lastEventId } : {})
    }

    if (typeof onStatus === 'function') {
      onStatus(reconnectCount > 0 ? 'reconnecting' : 'connecting', reconnectCount > 0 ? '重新连接中' : '连接中')
    }

    try {
      const response = await fetch(url, {
        method: 'GET',
        headers,
        signal: controller.signal
      })

      if (disposed || requestNonce !== connectNonce || controller.signal.aborted) {
        return
      }

      if (!response.ok) {
        throw new Error(`SSE 连接失败 (${response.status})`)
      }

      if (typeof onStatus === 'function') {
        onStatus('connected', '已连接')
      }

      await readSseStream(response, {
        signal: controller.signal,
        onEvent(eventName, payload, meta) {
          if (disposed || requestNonce !== connectNonce || controller.signal.aborted) return
          if (typeof onEvent === 'function') {
            onEvent(eventName, payload, meta)
          }
          if (meta?.eventId) {
            lastEventId = String(meta.eventId)
          }
        },
        onEventId(eventId) {
          lastEventId = String(eventId || lastEventId)
        }
      })

      if (disposed || requestNonce !== connectNonce || controller.signal.aborted) {
        return
      }

      reconnectCount += 1
      if (typeof onStatus === 'function') {
        onStatus('reconnecting', '连接已中断，正在重连')
      }
      scheduleReconnect(normalizedThreadId)
    } catch (error) {
      if (disposed || requestNonce !== connectNonce || controller.signal.aborted) {
        return
      }

      reconnectCount += 1
      if (typeof onStatus === 'function') {
        onStatus('reconnecting', error?.message || '连接中断，正在重连')
      }
      scheduleReconnect(normalizedThreadId)
    }
  }

  onBeforeUnmount(() => {
    dispose()
  })

  return {
    connect,
    disconnect,
    getLastEventId: () => lastEventId,
    dispose
  }
}
