function fallbackRandomHex(bytes) {
  let output = ''
  for (let i = 0; i < bytes; i += 1) {
    output += Math.floor(Math.random() * 256)
      .toString(16)
      .padStart(2, '0')
  }
  return output
}

export function createNoteUid() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  const timeStamp = Date.now().toString(16).padStart(12, '0')
  return `${timeStamp}-${fallbackRandomHex(8)}`
}

export function buildScopeKey({ userId = '', examCode = '', pointId = '' } = {}) {
  return `${String(userId || '').trim()}::${String(examCode || '').trim()}::${String(pointId || '').trim()}`
}
