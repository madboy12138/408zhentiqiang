export function navigateBackOrReplace(router, fallbackTarget) {
  if (typeof window !== 'undefined' && window.history.state?.back) {
    router.back()
    return
  }

  return router.replace(fallbackTarget)
}
