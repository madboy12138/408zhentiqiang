import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

import DiagnosticTestCard from '../../../../src/components/agent/cards/DiagnosticTestCard.vue'

function mountComponent(props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(DiagnosticTestCard, props)
  app.mount(host)
  return {
    host,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

function diagnosticCard(overrides = {}) {
  const { payload: payloadOverrides = {}, ...cardOverrides } = overrides
  return {
    card_id: 'diagnostic-card',
    card_type: 'diagnostic_test',
    state: 'active',
    payload: {
      diagnostic_test_id: 'test-id',
      questions: Array.from({ length: 8 }, (_, index) => ({
        sequence_number: index + 1,
        question_uid: `q-${index + 1}`,
        section: ['DS', 'CO', 'OS', 'CN'][index % 4],
        title: `题目 ${index + 1}`,
        stem: `题干 ${index + 1}`,
        options: [
          { key: 'A', text: '选项 A' },
          { key: 'B', text: '选项 B' }
        ]
      })),
      ...payloadOverrides
    },
    ...cardOverrides
  }
}

function draftKey(card = diagnosticCard()) {
  return `agent:card-draft:${card.card_type}:${card.card_id}`
}

function legacyDraftKey(card = diagnosticCard()) {
  return `agent:diagnostic:draft:${card.card_id}:${card.payload.diagnostic_test_id}`
}

async function choose(host, questionUid, selected = 'A') {
  const input = host.querySelector(`input[name="diagnostic-diagnostic-card-${questionUid}"][value="${selected}"]`)
  expect(input).not.toBeNull()
  input.checked = true
  input.dispatchEvent(new Event('change', { bubbles: true }))
  await nextTick()
}

async function clickPrimary(host) {
  const button = host.querySelector('button.primary-btn')
  expect(button).not.toBeNull()
  button.click()
  await nextTick()
  await Promise.resolve()
  await nextTick()
}

describe('DiagnosticTestCard stepped mode', () => {
  afterEach(() => {
    document.body.innerHTML = ''
    localStorage.clear()
  })

  it('shows only the first question initially', () => {
    const wrapper = mountComponent({ card: diagnosticCard() })

    expect(wrapper.host.textContent).toContain('第 1 / 8 题')
    expect(wrapper.host.textContent).toContain('题干 1')
    expect(wrapper.host.textContent).not.toContain('题干 2')
    expect(wrapper.host.querySelector('button.primary-btn').disabled).toBe(true)

    wrapper.unmount()
  })

  it('moves forward after choosing and restores the answer when going back', async () => {
    const wrapper = mountComponent({ card: diagnosticCard() })

    await choose(wrapper.host, 'q-1', 'A')
    await clickPrimary(wrapper.host)
    expect(wrapper.host.textContent).toContain('第 2 / 8 题')
    expect(wrapper.host.textContent).toContain('题干 2')

    wrapper.host.querySelector('button.secondary-btn').click()
    await nextTick()
    expect(wrapper.host.textContent).toContain('第 1 / 8 题')
    expect(wrapper.host.querySelector('input[value="A"]').checked).toBe(true)

    wrapper.unmount()
  })

  it('submits all answers on the last question and clears the local draft', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const card = diagnosticCard()
    const wrapper = mountComponent({ card, submitAction })

    for (const [index, question] of card.payload.questions.entries()) {
      await choose(wrapper.host, question.question_uid, 'A')
      await clickPrimary(wrapper.host)
      if (index < card.payload.questions.length - 1) {
        expect(wrapper.host.textContent).toContain(`第 ${index + 2} / 8 题`)
      }
    }

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'diagnostic-card',
      actionId: 'submit',
      payload: {
        diagnostic_test_id: 'test-id',
        answers: expect.arrayContaining([
          expect.objectContaining({ question_uid: 'q-1', selected: 'A', time_spent_ms: expect.any(Number) }),
          expect.objectContaining({ question_uid: 'q-8', selected: 'A', time_spent_ms: expect.any(Number) })
        ])
      }
    })
    expect(localStorage.getItem(draftKey(card))).toBeNull()

    wrapper.unmount()
  })

  it('stores a local draft and emits request-close when saving', async () => {
    const onRequestClose = vi.fn()
    const card = diagnosticCard()
    const wrapper = mountComponent({ card, onRequestClose })

    await choose(wrapper.host, 'q-1', 'B')
    wrapper.host.querySelector('button.ghost-btn').click()
    await nextTick()

    const draft = JSON.parse(localStorage.getItem(draftKey(card)))
    expect(draft.answers['q-1']).toBe('B')
    expect(draft.currentIndex).toBe(0)
    expect(draft.questionUids).toEqual(card.payload.questions.map((question) => question.question_uid))
    expect(onRequestClose).toHaveBeenCalledTimes(1)

    wrapper.unmount()
  })

  it('restores question position and answers from local draft', () => {
    const card = diagnosticCard()
    localStorage.setItem(
      draftKey(card),
      JSON.stringify({
        answers: { 'q-1': 'A', 'q-2': 'B', 'q-3': 'A' },
        currentIndex: 2,
        questionUids: card.payload.questions.map((question) => question.question_uid),
        updatedAt: '2026-04-24T00:00:00.000Z'
      })
    )
    const wrapper = mountComponent({ card })

    expect(wrapper.host.textContent).toContain('第 3 / 8 题')
    expect(wrapper.host.textContent).toContain('题干 3')
    expect(wrapper.host.querySelector('input[value="A"]').checked).toBe(true)

    wrapper.unmount()
  })

  it('uses stepped review for completed cards', async () => {
    const card = diagnosticCard({
      state: 'completed',
      payload: {
        answers: {
          'q-1': {
            selected: 'B',
            correct_answer: 'A',
            correct: false
          },
          'q-2': {
            selected: 'A',
            correct_answer: 'A',
            correct: true
          }
        },
        stats: {
          correct_count: 6,
          question_count: 8
        }
      }
    })
    localStorage.setItem(draftKey(card), JSON.stringify({ questionUids: [], answers: {}, currentIndex: 1 }))

    const wrapper = mountComponent({ card })

    expect(wrapper.host.textContent).toContain('答对 6/8')
    expect(wrapper.host.textContent).toContain('6/8')
    expect(wrapper.host.textContent).toContain('回答错误')
    expect(wrapper.host.textContent).toContain('你的答案：B')
    expect(wrapper.host.querySelector('.option-item[data-tone="correct"]')).not.toBeNull()
    expect(wrapper.host.querySelector('.option-item[data-tone="wrong"]')).not.toBeNull()
    expect(wrapper.host.querySelector('button.primary-btn').textContent).toContain('下一题')
    wrapper.host.querySelector('button.primary-btn').click()
    await nextTick()
    expect(wrapper.host.textContent).toContain('第 2 / 8 题')
    expect(wrapper.host.textContent).toContain('回答正确')
    expect(localStorage.getItem(draftKey(card))).toBeNull()

    wrapper.unmount()
  })

  it('migrates the old diagnostic draft key to the standard card draft key', () => {
    const card = diagnosticCard()
    localStorage.setItem(
      legacyDraftKey(card),
      JSON.stringify({
        answers: { 'q-1': 'B', 'q-2': 'A' },
        currentIndex: 1,
        questionUids: card.payload.questions.map((question) => question.question_uid),
        updatedAt: '2026-04-24T00:00:00.000Z'
      })
    )

    const wrapper = mountComponent({ card })

    expect(localStorage.getItem(legacyDraftKey(card))).toBeNull()
    expect(localStorage.getItem(draftKey(card))).not.toBeNull()
    expect(wrapper.host.textContent).toContain('第 2 / 8 题')
    expect(wrapper.host.querySelector('input[value="A"]').checked).toBe(true)

    wrapper.unmount()
  })
})
