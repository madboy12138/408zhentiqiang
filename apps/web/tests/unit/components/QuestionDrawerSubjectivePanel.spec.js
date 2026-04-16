import { afterEach, describe, expect, it } from 'vitest'
import { createApp, nextTick } from 'vue'
import QuestionDrawerSubjectivePanel from '../../../src/components/question-drawer/QuestionDrawerSubjectivePanel.vue'

async function mountComponent(props = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)

  const app = createApp(QuestionDrawerSubjectivePanel, {
    isLoggedIn: true,
    renderMarkdown: (value) => String(value || ''),
    ...props
  })
  app.mount(container)
  await nextTick()

  return { app, container }
}

describe('QuestionDrawerSubjectivePanel', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders sub-question instructions when the stem only contains material', async () => {
    const { app, container } = await mountComponent({
      stemText: '我懂得了，勇气不是没有恐惧，而是战胜恐惧。',
      subQuestions: [{ id: 1, stem: '根据下述材料，写一篇600字左右的论说文，题目自拟。' }]
    })

    expect(container.textContent).toContain('作答要求')
    expect(container.textContent).toContain('根据下述材料，写一篇600字左右的论说文，题目自拟。')

    app.unmount()
  })

  it('hides duplicated instructions when the stem already contains the same requirement', async () => {
    const instruction = '论证有效性分析：分析下述论证中存在的缺陷和漏洞，选择若干要点，写一篇600字左右的文章，对该论证的有效性进行分析和评论。'
    const { app, container } = await mountComponent({
      stemText: `${instruction}\n这里是论证材料。`,
      subQuestions: [{ id: 1, stem: instruction }]
    })

    expect(container.textContent).not.toContain('作答要求')
    expect(container.textContent?.match(/论证有效性分析/g)?.length || 0).toBe(0)

    app.unmount()
  })
})
