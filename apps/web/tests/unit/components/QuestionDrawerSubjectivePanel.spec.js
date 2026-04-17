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

  it('renders the writing workspace without a separate requirement block', async () => {
    const { app, container } = await mountComponent({
      draftHint: '修改后可重新提交。',
      characterCount: 12,
      maxLength: 5000
    })

    expect(container.textContent).toContain('我的作答')
    expect(container.textContent).toContain('修改后可重新提交。')
    expect(container.textContent).toContain('12/5000')
    expect(container.textContent).not.toContain('作答要求')

    app.unmount()
  })

  it('renders latest submission summary without showing sub-question prompts', async () => {
    const { app, container } = await mountComponent({
      canResubmit: true,
      submitDisabled: false,
      hasLatestAnswer: true,
      latestAnswer: '这是最近一次提交。',
      submissionSummary: '最近提交于 04-17 10:00'
    })

    expect(container.textContent).toContain('最近一次提交')
    expect(container.textContent).toContain('这是最近一次提交。')
    expect(container.textContent).toContain('再次提交作答')
    expect(container.textContent).not.toContain('作答要求')

    app.unmount()
  })
})
