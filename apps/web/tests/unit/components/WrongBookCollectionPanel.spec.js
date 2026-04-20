import { afterEach, describe, expect, it } from 'vitest'
import { createApp, nextTick } from 'vue'
import WrongBookCollectionPanel from '../../../src/components/wrong-book/WrongBookCollectionPanel.vue'

async function mountComponent(props = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)

  const app = createApp(WrongBookCollectionPanel, props)
  app.mount(container)
  await nextTick()

  return {
    app,
    container
  }
}

const tabs = [
  { key: 'all', label: '全部', count: 1 },
  { key: 'os', label: '操作系统', count: 1 }
]

const question = {
  questionUid: 'wrong-1',
  year: 2025,
  id: 1,
  title: '单题错题',
  subject: 'os',
  subjectLabel: '操作系统',
  wrongCount: 1,
  status: 'pending',
  wrongLastTriggeredText: '04/16 09:32'
}

describe('WrongBookCollectionPanel', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('hides the collection action when only one question remains', async () => {
    const { app, container } = await mountComponent({
      tabs,
      activeSubject: 'all',
      activeSubjectLabel: '全部',
      questions: [question],
      totalWrongCount: 1
    })

    expect(container.textContent).not.toContain('开始复盘全部错题')
    expect(container.textContent).toContain('错题中心')
    expect(container.textContent).toContain('移出错题中心')
    expect(container.querySelector('.wrong-book-item-title')?.tagName).toBe('STRONG')
    expect(container.querySelectorAll('button').length).toBeGreaterThan(0)
    expect(Array.from(container.querySelectorAll('button')).some((button) => button.textContent?.includes('复盘本题'))).toBe(true)

    app.unmount()
  })

  it('shows the collection action when multiple questions remain', async () => {
    const { app, container } = await mountComponent({
      tabs: [{ key: 'all', label: '全部', count: 2 }],
      activeSubject: 'all',
      activeSubjectLabel: '全部',
      questions: [question, { ...question, questionUid: 'wrong-2', id: 2, title: '第二题' }],
      totalWrongCount: 2
    })

    expect(container.textContent).toContain('开始复盘全部错题')

    app.unmount()
  })
})
