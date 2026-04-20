import { describe, expect, it, vi } from 'vitest'
import { createApp, nextTick } from 'vue'

vi.mock('../../../../src/composables/useMarkdownRuntime', () => ({
  useMarkdownRuntime: () => ({
    renderMarkdown(markdown = '') {
      return `<div class="mock-markdown">${markdown}</div>`
    },
    ensureMarkdownRuntime: vi.fn()
  })
}))

async function mountComponent(Component, props = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)
  const app = createApp(Component, props)
  app.mount(container)
  await nextTick()
  return { app, container }
}

describe('KnowledgeGuidePanel', () => {
  it('只读渲染讲解正文，不再暴露编辑与批注入口', async () => {
    const { default: KnowledgeGuidePanel } = await import('../../../../src/components/special-practice/KnowledgeGuidePanel.vue')
    const mounted = await mountComponent(KnowledgeGuidePanel, {
      subjectName: '408',
      guide: {
        title: '进程调度',
        summary: '先理解调度目标',
        contentMarkdown: '## 调度目标\n\n正文内容'
      },
      relatedQuestions: []
    })

    expect(mounted.container.querySelector('.guide-body .mock-markdown')?.textContent).toContain('调度目标')
    expect(mounted.container.querySelector('.guide-note-status')).toBeNull()
    expect(mounted.container.textContent).not.toContain('回收站')
    expect(mounted.container.textContent).not.toContain('高亮')

    mounted.app.unmount()
  })
})
