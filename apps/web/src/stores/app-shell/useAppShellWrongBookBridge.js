import { useWrongBookStore } from '../useWrongBookStore'

export function useAppShellWrongBookBridge({ examCode, isLoggedIn } = {}) {
  const wrongBookStore = useWrongBookStore()

  function markWrongCollectionByKey(input) {
    // 自动收录错题时沿用已有次数累加，保证练习端与错题本列表里的统计口径一致。
    const meta = wrongBookStore.getMeta(input)
    return wrongBookStore.add(input, {
      examCode: String(examCode?.value || ''),
      count: Math.max(Number(meta?.count || 0) + 1, 1)
    })
  }

  function toggleWrongByKey(input) {
    return wrongBookStore.toggle(input, {
      examCode: String(examCode?.value || '')
    })
  }

  async function syncWrongCollectionFromServer(options = {}) {
    try {
      await wrongBookStore.sync({
        ...options,
        examCode: String(examCode?.value || '')
      })
    } catch {
      // Preserve existing UX: drawer and workspace keep their latest snapshot on sync failure.
    }
  }

  function resetWrongCollection() {
    wrongBookStore.reset()
  }

  function handleWrongBookUpdated() {
    // 只有登录态才尝试回放服务端快照，游客模式下维持本地空集即可。
    if (!isLoggedIn?.value) return
    syncWrongCollectionFromServer({ preserveOnError: true })
  }

  return {
    wrongCollection: wrongBookStore.itemsByKey,
    wrongCollectionSavingByKey: wrongBookStore.savingByKey,
    wrongCollectionErrorText: wrongBookStore.errorText,
    markWrongCollectionByKey,
    toggleWrongByKey,
    formatCollectionTime: wrongBookStore.formatCollectionTime,
    syncWrongCollectionFromServer,
    resetWrongCollection,
    handleWrongBookUpdated
  }
}
