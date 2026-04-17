import { serializeRouteTarget } from './examRouteContext'

function normalizeQueryEntries(searchParams) {
  return [...searchParams.entries()].sort(([leftKey, leftValue], [rightKey, rightValue]) => {
    if (leftKey === rightKey) {
      return leftValue.localeCompare(rightValue)
    }
    return leftKey.localeCompare(rightKey)
  })
}

export function normalizeRouteTarget(target) {
  const serializedTarget = serializeRouteTarget(target)
  if (!serializedTarget) return null

  const url = new URL(serializedTarget, 'http://codex.local')
  return {
    path: url.pathname,
    queryEntries: normalizeQueryEntries(url.searchParams)
  }
}

export function areRouteTargetsEqual(left, right) {
  const normalizedLeft = normalizeRouteTarget(left)
  const normalizedRight = normalizeRouteTarget(right)
  if (!normalizedLeft || !normalizedRight) return false
  if (normalizedLeft.path !== normalizedRight.path) return false
  if (normalizedLeft.queryEntries.length !== normalizedRight.queryEntries.length) return false

  return normalizedLeft.queryEntries.every(([leftKey, leftValue], index) => {
    const [rightKey, rightValue] = normalizedRight.queryEntries[index] || []
    return leftKey === rightKey && leftValue === rightValue
  })
}
