import { areRouteTargetsEqual } from './routeTarget'

function hasMatchingHistoryBack(target) {
  if (typeof window === 'undefined') return false
  return areRouteTargetsEqual(window.history.state?.back, target)
}

export function navigateBackOrReplace(router, fallbackTarget) {
  if (hasMatchingHistoryBack(fallbackTarget)) {
    router.back()
    return
  }

  return router.replace(fallbackTarget)
}
