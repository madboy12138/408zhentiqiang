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

  it('does not render a requirement block for subjective sub-questions', async () => {
    const { app, container } = await mountComponent({
      question: {
        questionUid: 'question-1',
        stem: '如何看待高考英语改革',
        subQuestions: [{ id: 1, stem: '分析下述论证中存在的缺陷和漏洞，选择若干要点，写一篇600字左右的文章。' }]
      }
    })

    expect(container.textContent).not.toContain('作答要求')
    expect(container.textContent).not.toContain('分析下述论证中存在的缺陷和漏洞')
    expect(container.textContent).toContain('文本作答')
    expect(container.textContent).toContain('图片作答')

    app.unmount()
  })

  it('keeps upload flow available in image mode without rendering a requirement block', async () => {
    const { app, container } = await mountComponent({
      answer: {
        subjectiveAnswerMode: 'image',
        subjectiveAnswer: '',
        subjectiveAnswerAttachment: null
      },
      question: {
        questionUid: 'question-2',
        stem: '这里是材料正文。',
        subQuestions: [{ id: 1, stem: '根据下述材料，写一篇600字左右的论说文，题目自拟。' }]
      }
    })

    expect(container.textContent).not.toContain('作答要求')
    expect(container.textContent).not.toContain('根据下述材料，写一篇600字左右的论说文，题目自拟。')
    expect(container.textContent).toContain('上传图片')

    app.unmount()
  })
})
