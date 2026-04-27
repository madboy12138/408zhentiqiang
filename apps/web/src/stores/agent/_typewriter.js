const CHARS_PER_SECOND = 60

const queuedParts = new Map()

let frameId = 0
let lastFrameAt = 0

function toText(value) {
  return String(value ?? '')
}

function setDisplayText(part, text) {
  if (!part) return
  if (!Object.prototype.propertyIsEnumerable.call(part, 'displayText') && 'displayText' in part) {
    part.displayText = toText(text)
    return
  }
  Object.defineProperty(part, 'displayText', {
    value: toText(text),
    writable: true,
    configurable: true,
    enumerable: false
  })
}

function isFinalMessage(message) {
  const status = String(message?.status || '')
  if (status === 'cancelled' || status === 'error') return true
  const stopReason = String(message?.stopReason || '')
  return status === 'done' && Boolean(stopReason) && stopReason !== 'complete'
}

function requestFrame(callback) {
  if (typeof globalThis.requestAnimationFrame === 'function') {
    return globalThis.requestAnimationFrame(callback)
  }
  return globalThis.setTimeout(() => {
    callback(globalThis.performance?.now?.() ?? Date.now())
  }, 16)
}

function cancelFrame(id) {
  if (typeof globalThis.cancelAnimationFrame === 'function') {
    globalThis.cancelAnimationFrame(id)
    return
  }
  globalThis.clearTimeout(id)
}

function stopFrameIfIdle() {
  if (queuedParts.size || !frameId) return
  cancelFrame(frameId)
  frameId = 0
  lastFrameAt = 0
}

function scheduleFrame() {
  if (frameId || !queuedParts.size) return
  frameId = requestFrame(tick)
}

function tick(now) {
  frameId = 0

  if (!queuedParts.size) {
    lastFrameAt = 0
    return
  }

  const elapsedSeconds = lastFrameAt ? Math.max(0, now - lastFrameAt) / 1000 : 0
  lastFrameAt = now

  for (const [part, entry] of queuedParts) {
    if (isFinalMessage(entry.message)) {
      flushImmediately(part)
      continue
    }

    const targetText = toText(part?.text)
    const displayText = toText(part?.displayText)

    if (displayText.length >= targetText.length) {
      setDisplayText(part, targetText)
      queuedParts.delete(part)
      continue
    }

    entry.pendingChars += elapsedSeconds * CHARS_PER_SECOND
    const charsToAppend = Math.floor(entry.pendingChars)
    if (charsToAppend <= 0) continue

    const nextLength = Math.min(targetText.length, displayText.length + charsToAppend)
    entry.pendingChars -= nextLength - displayText.length
    setDisplayText(part, targetText.slice(0, nextLength))

    if (nextLength >= targetText.length) {
      queuedParts.delete(part)
    }
  }

  if (queuedParts.size) {
    scheduleFrame()
  } else {
    lastFrameAt = 0
  }
}

export function register({ part, message } = {}) {
  if (!part) return

  const targetText = toText(part.text)
  const displayText = toText(part.displayText)

  if (isFinalMessage(message) || displayText.length >= targetText.length) {
    setDisplayText(part, targetText)
    queuedParts.delete(part)
    stopFrameIfIdle()
    return
  }

  if (!queuedParts.has(part)) {
    queuedParts.set(part, {
      message: message || null,
      pendingChars: 0
    })
  } else if (message) {
    queuedParts.get(part).message = message
  }

  scheduleFrame()
}

export function flushImmediately(part) {
  if (!part) return
  setDisplayText(part, part.text)
  queuedParts.delete(part)
  stopFrameIfIdle()
}
