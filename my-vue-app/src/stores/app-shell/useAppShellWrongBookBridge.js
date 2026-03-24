import { useWrongBookStore } from '../useWrongBookStore'

export function useAppShellWrongBookBridge({ isLoggedIn } = {}) {
  const wrongBookStore = useWrongBookStore()

  function markWrongCollectionByKey(input) {
    const meta = wrongBookStore.getMeta(input)
    return wrongBookStore.add(input, {
      count: Math.max(Number(meta?.count || 0) + 1, 1)
    })
  }

  function toggleWrongByKey(input) {
    return wrongBookStore.toggle(input)
  }

  async function syncWrongCollectionFromServer(options = {}) {
    try {
      await wrongBookStore.sync(options)
    } catch {
      // Preserve existing UX: drawer and workspace keep their latest snapshot on sync failure.
    }
  }

  function resetWrongCollection() {
    wrongBookStore.reset()
  }

  function handleWrongBookUpdated() {
    if (!isLoggedIn?.value) return
    syncWrongCollectionFromServer({ preserveOnError: true })
  }

  return {
    wrongCollection: wrongBookStore.itemsByKey,
    markWrongCollectionByKey,
    toggleWrongByKey,
    formatCollectionTime: wrongBookStore.formatCollectionTime,
    syncWrongCollectionFromServer,
    resetWrongCollection,
    handleWrongBookUpdated
  }
}
