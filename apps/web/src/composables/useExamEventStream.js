import { onBeforeUnmount } from 'vue'
import { buildExamStreamUrl, createExamStreamToken } from '../repositories/examRepository'

export function useExamEventStream({ onEvent, reconnectDelayMs = 3000 } = {}) {
  let eventSource = null
  let reconnectTimer = null
  let disposed = false
  let connectNonce = 0

  function clearReconnectTimer() {
    if (!reconnectTimer) return
    window.clearTimeout(reconnectTimer)
    reconnectTimer = null
  }

  function closeEventSource() {
    if (!eventSource) return
    eventSource.close()
    eventSource = null
  }

  function disconnect() {
    disposed = true
    connectNonce += 1
    clearReconnectTimer()
    closeEventSource()
  }

  function scheduleReconnect(subscription) {
    clearReconnectTimer()
    reconnectTimer = window.setTimeout(() => {
      void connect(subscription)
    }, reconnectDelayMs)
  }

  async function connect(subscription) {
    const normalizedSubscription = subscription && typeof subscription === 'object' ? subscription : null
    disconnect()

    if (!normalizedSubscription) {
      return
    }

    disposed = false
    const requestNonce = ++connectNonce

    try {
      const { token } = await createExamStreamToken(normalizedSubscription)
      if (disposed || requestNonce !== connectNonce || !token) {
        return
      }

      const stream = new EventSource(buildExamStreamUrl(token))
      eventSource = stream

      const handleMessage = (event) => {
        if (disposed || requestNonce !== connectNonce) return
        let parsed = null
        try {
          parsed = event?.data ? JSON.parse(event.data) : null
        } catch {
          parsed = null
        }
        if (typeof onEvent === 'function') {
          onEvent(event.type, parsed)
        }
      }

      stream.addEventListener('session_updated', handleMessage)
      stream.addEventListener('session_grading_completed', handleMessage)
      stream.addEventListener('session_reviewed', handleMessage)
      stream.addEventListener('ping', handleMessage)
      stream.onerror = () => {
        if (disposed || requestNonce !== connectNonce) return
        closeEventSource()
        scheduleReconnect(normalizedSubscription)
      }
    } catch {
      if (disposed || requestNonce !== connectNonce) return
      scheduleReconnect(normalizedSubscription)
    }
  }

  onBeforeUnmount(() => {
    disconnect()
  })

  return {
    connect,
    disconnect
  }
}
