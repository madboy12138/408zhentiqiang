import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, ref } from 'vue'

vi.mock('../../../../src/components/special-practice/VditorNoteEditor.vue', () => {
  throw new Error('VditorNoteEditor should not be eagerly imported while the note is still loading')
})

vi.mock('../../../../src/composables/notes/useUserNote.js', () => ({
  useUserNote() {
    return {
      content: ref(''),
      lastSavedAt: ref(null),
      loadState: ref('loading'),
      loadError: ref(''),
      saveState: ref('idle'),
      saveError: ref(''),
      hasPointContext: ref(true),
      setContent() {},
      flush: vi.fn().mockResolvedValue(undefined),
      retry: vi.fn().mockResolvedValue(undefined)
    }
  }
}))

async function mountPanel() {
  const { default: MyNotesPanel } = await import('../../../../src/components/special-practice/MyNotesPanel.vue')
  const container = document.createElement('div')
  document.body.appendChild(container)
  const app = createApp(MyNotesPanel, {
    examCode: '408',
    pointId: '408-DS-1-1',
    pointTitle: '算法复杂度分析'
  })
  const errorHandler = vi.fn((error) => {
    throw error
  })
  app.config.errorHandler = errorHandler
  app.mount(container)
  await nextTick()
  return { app, container, errorHandler }
}

describe('MyNotesPanel loading state', () => {
  afterEach(() => {
    document.body.innerHTML = ''
    vi.resetModules()
  })

  it('renders loading UI without importing the editor', async () => {
    const { app, container, errorHandler } = await mountPanel()

    expect(errorHandler).not.toHaveBeenCalled()
    expect(container.textContent).toContain('加载中')
    expect(container.textContent).toContain('正在拉取你在该知识点的笔记')

    app.unmount()
  })
})
