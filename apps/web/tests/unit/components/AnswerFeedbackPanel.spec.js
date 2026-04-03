import { createApp, nextTick } from 'vue'
import { describe, expect, it } from 'vitest'
import AnswerFeedbackPanel from '../../../src/components/question-drawer/AnswerFeedbackPanel.vue'

async function mountComponent(props = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)

  const app = createApp(AnswerFeedbackPanel, props)
  app.mount(container)
  await nextTick()

  return { app, container }
}

describe('AnswerFeedbackPanel', () => {
  it('renders the stable correct feedback state without transient toast content', async () => {
    const { app, container } = await mountComponent({
      isSubmitted: true,
      isCorrect: true,
      selectedOption: 'D',
      correctAnswer: 'D'
    })

    expect(container.querySelector('.feedback-title')?.textContent).toContain('回答正确')
    expect(container.textContent).toContain('你的答案：')
    expect(container.textContent).toContain('参考答案：')
    expect(container.querySelector('.correct-toast')).toBeNull()

    app.unmount()
  })
})
