import { afterEach, describe, expect, it } from 'vitest'
import { createApp, nextTick } from 'vue'
import ExamSubjectivePanel from '../../../src/components/exam/ExamSubjectivePanel.vue'

async function mountComponent(props = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)

  const app = createApp(ExamSubjectivePanel, {
    question: {
      questionUid: 'question-1',
      stem: '',
      subQuestions: []
    },
    answer: {
      subjectiveAnswerMode: 'text',
      subjectiveAnswer: '',
      subjectiveAnswerAttachment: null
    },
    imageState: {},
    renderMarkdown: (value) => String(value || ''),
    ...props
  })
  app.mount(container)
  await nextTick()

  return { app, container }
}

describe('ExamSubjectivePanel', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders sub-question instructions when the stem only contains material', async () => {
    const { app, container } = await mountComponent({
      question: {
        questionUid: 'question-1',
        stem: '如何看待高考英语改革',
        subQuestions: [{ id: 1, stem: '分析下述论证中存在的缺陷和漏洞，选择若干要点，写一篇600字左右的文章。' }]
      }
    })

    expect(container.textContent).toContain('作答要求')
    expect(container.textContent).toContain('分析下述论证中存在的缺陷和漏洞')

    app.unmount()
  })

  it('hides duplicated instructions when the stem already includes the same requirement', async () => {
    const instruction = '根据下述材料，写一篇600字左右的论说文，题目自拟。'
    const { app, container } = await mountComponent({
      question: {
        questionUid: 'question-2',
        stem: `${instruction}\n这里是材料正文。`,
        subQuestions: [{ id: 1, stem: instruction }]
      }
    })

    expect(container.textContent).not.toContain('作答要求')
    expect(container.textContent?.match(/根据下述材料/g)?.length || 0).toBe(0)

    app.unmount()
  })
})
