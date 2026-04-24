import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

import SelfAssessmentCard from '../../../../src/components/agent/cards/SelfAssessmentCard.vue'

function mountComponent(props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(SelfAssessmentCard, props)
  const vm = app.mount(host)
  return {
    app,
    host,
    vm,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

describe('SelfAssessmentCard', () => {
  afterEach(() => {
    document.body.innerHTML = ''
    vi.useRealTimers()
  })

  it('renders completed state as read-only', () => {
    const wrapper = mountComponent({
      card: {
        card_id: 'card-1',
        state: 'completed',
        payload: {
          submitted_at: '2026-04-22T00:00:00+00:00',
          entries: {
            DS: { level: 'basic', notes: '链表不熟' },
            CO: { level: 'intermediate', notes: null },
            OS: { level: 'basic', notes: null },
            CN: { level: 'advanced', notes: null }
          }
        },
        actions: []
      }
    })

    expect(wrapper.host.textContent).toContain('✓ 已保存')
    expect(wrapper.host.querySelector('button')).toBeNull()
    expect([...wrapper.host.querySelectorAll('input, textarea')].every((el) => el.disabled)).toBe(true)
    wrapper.unmount()
  })

  it('submits four section entries in active state', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountComponent({
      card: {
        card_id: 'card-1',
        state: 'active',
        payload: { subjects: ['DS', 'CO', 'OS', 'CN'], entries: {} },
        actions: [{ action_id: 'submit', label: '提交自评' }]
      },
      submitAction
    })

    for (const section of ['DS', 'CO', 'OS', 'CN']) {
      const input = wrapper.host.querySelector(`input[name="level-card-1-${section}"][value="basic"]`)
      input.checked = true
      input.dispatchEvent(new Event('change', { bubbles: true }))
    }
    const notes = wrapper.host.querySelector('textarea')
    notes.value = '链表不熟'
    notes.dispatchEvent(new Event('input', { bubbles: true }))
    await nextTick()

    const button = wrapper.host.querySelector('button')
    expect(button.disabled).toBe(false)
    button.click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'card-1',
      actionId: 'submit',
      payload: {
        entries: {
          DS: { level: 'basic', notes: '链表不熟' },
          CO: { level: 'basic', notes: '' },
          OS: { level: 'basic', notes: '' },
          CN: { level: 'basic', notes: '' }
        }
      }
    })
    wrapper.unmount()
  })

  it('shows Agent inferred chip and removes UI-only flags from submit payload', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountComponent({
      card: {
        card_id: 'card-2',
        state: 'active',
        payload: {
          subjects: ['DS', 'CO', 'OS', 'CN'],
          entries: {
            DS: { level: 'basic', notes: '链表不熟', inferred: true },
            CO: { level: 'basic', notes: '', source: 'agent' },
            OS: { level: 'basic', notes: '' },
            CN: { level: 'basic', notes: '' }
          }
        },
        actions: [{ action_id: 'submit', label: '提交自评' }]
      },
      submitAction
    })

    expect(wrapper.host.querySelectorAll('.sync-chip')).toHaveLength(2)

    const dsAdvanced = wrapper.host.querySelector('input[name="level-card-2-DS"][value="advanced"]')
    dsAdvanced.checked = true
    dsAdvanced.dispatchEvent(new Event('change', { bubbles: true }))
    await nextTick()
    expect(wrapper.host.querySelectorAll('.sync-chip')).toHaveLength(1)

    const button = wrapper.host.querySelector('button.primary-btn')
    button.click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'card-2',
      actionId: 'submit',
      payload: {
        entries: {
          DS: { level: 'advanced', notes: '链表不熟' },
          CO: { level: 'basic', notes: '' },
          OS: { level: 'basic', notes: '' },
          CN: { level: 'basic', notes: '' }
        }
      }
    })
    expect(JSON.stringify(submitAction.mock.calls[0][0].payload)).not.toContain('inferred')
    wrapper.unmount()
  })
})
