import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, defineComponent, nextTick, ref } from 'vue'

vi.mock('../../../../src/components/special-practice/VditorNoteEditor.vue', () => ({
  __esModule: true,
  default: defineComponent({
    name: 'VditorNoteEditorStub',
    props: {
      content: { type: String, default: '' },
      placeholder: { type: String, default: '' }
    },
    template: `
      <div class="vditor">
        <div class="vditor-toolbar">
          <div class="vditor-toolbar__item">
            <button type="button" class="vditor-tooltipped vditor-tooltipped__n">工具</button>
          </div>
        </div>
        <div class="vditor-content">{{ content }}</div>
        <div class="vditor-panel vditor-panel--arrow">浮层</div>
      </div>
    `
  })
}))

vi.mock('../../../../src/composables/notes/useUserNote.js', () => ({
  useUserNote() {
    return {
      content: ref('已有笔记'),
      lastSavedAt: ref(Date.now()),
      loadState: ref('ready'),
      loadError: ref(''),
      saveState: ref('saved'),
      saveError: ref(''),
      hasPointContext: ref(true),
      setContent() {},
      flush: vi.fn().mockResolvedValue(undefined),
      retry: vi.fn().mockResolvedValue(undefined)
    }
  }
}))

async function flushAsyncComponent() {
  await Promise.resolve()
  await nextTick()
  await Promise.resolve()
  await nextTick()
}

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
  await flushAsyncComponent()
  return { app, container, errorHandler }
}

describe('MyNotesPanel editor shell', () => {
  afterEach(() => {
    document.body.innerHTML = ''
    vi.resetModules()
  })

  it('keeps the editor shell visible for Vditor floating panels', async () => {
    const { app, container, errorHandler } = await mountPanel()

    expect(errorHandler).not.toHaveBeenCalled()

    const shell = container.querySelector('.notes-editor')
    expect(shell).not.toBeNull()
    expect(container.textContent).not.toContain('加载中')

    const source = (await import('../../../../src/components/special-practice/MyNotesPanel.vue?raw')).default
    expect(source).toMatch(/\.notes-editor\s*\{[\s\S]*position:\s*relative;/)
    expect(source).toMatch(/\.notes-editor\s*\{[\s\S]*overflow:\s*visible;/)

    app.unmount()
  })
})
