import { afterEach, describe, expect, it } from 'vitest'
import { createApp, nextTick } from 'vue'
import SubjectiveReviewPanel from '../../../src/components/review/SubjectiveReviewPanel.vue'

async function mountComponent(props = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)

  const app = createApp(SubjectiveReviewPanel, {
    sections: [],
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

  it('renders only review sections without a separate requirement block', async () => {
    const { app, container } = await mountComponent({
      sections: [
        {
          key: 'subjective-answer',
          title: '我的作答',
          kind: 'markdown',
          value: '这里是作答内容。'
        }
      ]
    })

    expect(container.textContent).toContain('我的作答')
    expect(container.textContent).toContain('这里是作答内容。')
    expect(container.textContent).not.toContain('作答要求')

    app.unmount()
  })

  it('still supports image review content without rendering sub-questions', async () => {
    const { app, container } = await mountComponent({
      sections: [
        {
          key: 'reference-answer',
          title: '参考答案图片',
          kind: 'image',
          value: 'https://example.com/answer.png',
          filename: 'answer.png'
        }
      ]
    })

    expect(container.textContent).toContain('参考答案图片')
    expect(container.textContent).toContain('answer.png')
    expect(container.textContent).not.toContain('作答要求')

    app.unmount()
  })
})
