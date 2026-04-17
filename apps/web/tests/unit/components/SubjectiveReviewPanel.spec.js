import { afterEach, describe, expect, it } from 'vitest'
import { createApp, nextTick } from 'vue'
import SubjectiveReviewPanel from '../../../src/components/review/SubjectiveReviewPanel.vue'

async function mountComponent(props = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)

  const app = createApp(SubjectiveReviewPanel, {
    sections: [],
    stemText: '',
    subQuestions: [],
    renderMarkdown: (value) => String(value || ''),
    ...props
  })
  app.mount(container)
  await nextTick()

  return { app, container }
}

describe('SubjectiveReviewPanel', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders sub-question instructions when the stem only contains material', async () => {
    const { app, container } = await mountComponent({
      stemText: '自 2007 年以来，青年学者廉思组织的课题组对蚁族进行了持续跟踪调查。',
      subQuestions: [{ id: 1, stem: '根据下述材料，写一篇不少于 700 字的论说文，题目自拟。' }]
    })

    expect(container.textContent).toContain('作答要求')
    expect(container.textContent).toContain('根据下述材料，写一篇不少于 700 字的论说文，题目自拟。')

    app.unmount()
  })

  it('hides duplicated instructions when the stem already contains the same requirement', async () => {
    const instruction = '论说文：根据下述材料，写一篇不少于 700 字的论说文，题目自拟。'
    const { app, container } = await mountComponent({
      stemText: `${instruction}\n这里是材料。`,
      subQuestions: [{ id: 1, stem: instruction }]
    })

    expect(container.textContent).not.toContain('作答要求')

    app.unmount()
  })
})
