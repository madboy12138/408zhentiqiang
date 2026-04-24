import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('../../../../src/components/agent/parts/MarkdownPart.vue', () => ({
  default: {
    name: 'MarkdownPart',
    props: {
      text: {
        type: String,
        default: ''
      }
    },
    template: '<div class="markdown-part">{{ text }}</div>'
  }
}))

import ConceptExplanationCard from '../../../../src/components/agent/cards/ConceptExplanationCard.vue'

function mountComponent(props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(ConceptExplanationCard, props)
  app.mount(host)
  return {
    host,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

function conceptCard(overrides = {}) {
  return {
    card_id: 'concept-card-1',
    card_type: 'concept_explanation_card',
    card_version: '1.0',
    state: 'active',
    payload: {
      concept_explanation_id: '11111111-1111-4111-8111-111111111111',
      point_id: 'ds.tree.bptree',
      point_name: 'B+ 树',
      subject: 'DS',
      chapter: '查找',
      in_today_plan: true,
      alignment: 'aligned',
      explanation_md: 'B+ 树把所有关键字放在叶子结点，内部结点只做索引。',
      generated_at: '2026-04-22T10:00:00.000Z',
      is_shared: true,
      related_questions: []
    },
    actions: [
      { action_id: 'mark_helpful', label: '有帮助', kind: 'secondary', handler: 'client' },
      {
        action_id: 'practice_with_concept',
        label: '刷 3 题巩固',
        kind: 'primary',
        handler: 'server',
        disabled: true,
        disabled_reason: 'Slice 10 上线后启用'
      }
    ],
    ...overrides
  }
}

describe('ConceptExplanationCard', () => {
  afterEach(() => {
    document.body.innerHTML = ''
    localStorage.clear()
  })

  it('renders concept metadata and passes explanation_md to MarkdownPart text', () => {
    const wrapper = mountComponent({
      card: conceptCard()
    })

    expect(wrapper.host.textContent).toContain('B+ 树')
    expect(wrapper.host.textContent).toContain('DS')
    expect(wrapper.host.textContent).toContain('查找')
    expect(wrapper.host.textContent).toContain('计划内')
    expect(wrapper.host.textContent).toContain('今日计划')
    expect(wrapper.host.textContent).toContain('通用版')
    expect(wrapper.host.querySelector('.markdown-part').textContent).toContain('内部结点只做索引')
    wrapper.unmount()
  })

  it('renders pending evidence state before learning activity is written', () => {
    const wrapper = mountComponent({
      card: conceptCard({
        payload: {
          ...conceptCard().payload,
          alignment: 'pending',
          in_today_plan: false
        }
      })
    })

    expect(wrapper.host.textContent).toContain('待记录')
    wrapper.unmount()
  })

  it('toggles mark_helpful locally and keeps practice_with_concept disabled', async () => {
    const submitAction = vi.fn()
    const wrapper = mountComponent({
      card: conceptCard(),
      submitAction
    })
    const buttons = Array.from(wrapper.host.querySelectorAll('button'))
    const helpfulButton = buttons.find((button) => button.textContent.includes('有帮助'))
    const practiceButton = buttons.find((button) => button.textContent.includes('刷 3 题巩固'))

    expect(practiceButton.disabled).toBe(true)
    expect(practiceButton.title).toBe('Slice 10 上线后启用')

    helpfulButton.click()
    await nextTick()
    expect(helpfulButton.getAttribute('aria-pressed')).toBe('true')
    expect(helpfulButton.textContent).toContain('已标记有帮助')
    expect(submitAction).not.toHaveBeenCalled()

    helpfulButton.click()
    await nextTick()
    expect(helpfulButton.getAttribute('aria-pressed')).toBe('false')
    wrapper.unmount()
  })

  it('saves text annotations and highlights matched quotes locally', async () => {
    const wrapper = mountComponent({ card: conceptCard() })
    const markdown = wrapper.host.querySelector('.markdown-part')
    const textNode = markdown.firstChild
    const start = textNode.nodeValue.indexOf('叶子结点')
    const range = document.createRange()
    range.setStart(textNode, start)
    range.setEnd(textNode, start + '叶子结点'.length)
    const selection = window.getSelection()
    selection.removeAllRanges()
    selection.addRange(range)
    markdown.dispatchEvent(new MouseEvent('mouseup', { bubbles: true }))
    await nextTick()

    const textarea = wrapper.host.querySelector('textarea[aria-label="批注内容"]')
    expect(textarea).not.toBeNull()
    textarea.value = '叶子结点保存完整数据'
    textarea.dispatchEvent(new Event('input', { bubbles: true }))
    await nextTick()
    wrapper.host.querySelector('.annotation-editor .primary-btn').click()
    await nextTick()
    await new Promise((resolve) => setTimeout(resolve, 0))

    expect(wrapper.host.querySelector('mark.user-annotation-highlight')?.textContent).toBe('叶子结点')
    expect(wrapper.host.textContent).toContain('叶子结点保存完整数据')
    const saved = JSON.parse(localStorage.getItem('agent:card-annotations:concept_explanation_card:concept-card-1'))
    expect(saved.user_annotations[0]).toMatchObject({
      quote: '叶子结点',
      comment: '叶子结点保存完整数据'
    })
    wrapper.unmount()
  })

  it('saves append notes and recovers damaged localStorage as empty', async () => {
    const key = 'agent:card-annotations:concept_explanation_card:concept-card-1'
    localStorage.setItem(key, '{bad-json')
    const wrapper = mountComponent({ card: conceptCard() })

    expect(wrapper.host.textContent).toContain('暂无批注')
    expect(localStorage.getItem(key)).toBeNull()

    const append = wrapper.host.querySelector('.append-editor textarea')
    append.value = 'B+ 树范围查询时沿叶子链表走。'
    append.dispatchEvent(new Event('input', { bubbles: true }))
    await nextTick()

    const saved = JSON.parse(localStorage.getItem(key))
    expect(saved.user_append).toBe('B+ 树范围查询时沿叶子链表走。')
    expect(saved.user_annotations).toEqual([])
    wrapper.unmount()
  })
})
