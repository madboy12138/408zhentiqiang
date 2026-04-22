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
})
