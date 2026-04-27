import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

const routerPush = vi.hoisted(() => vi.fn())

vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: routerPush
  })
}))

import CardPart from '../../../../../src/components/agent/parts/CardPart.vue'

const wrappers = []

function mountCardPart(props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(CardPart, props)
  app.mount(host)
  const wrapper = {
    app,
    host,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
  wrappers.push(wrapper)
  return wrapper
}

function openSummary(wrapper) {
  wrapper.host.querySelector('.card-summary-tile').click()
  return nextTick()
}

async function flushUi() {
  await nextTick()
  await Promise.resolve()
  await nextTick()
}

function surface() {
  return document.body.querySelector('.card-open-surface')
}

function overlay() {
  return document.body.querySelector('.card-open-overlay')
}

function makePlanCard() {
  return {
    card_id: 'plan-card',
    card_type: 'plan_card',
    card_version: '1',
    state: 'active',
    payload: {
      scope: 'goal',
      rationale: '按错题和基础薄弱项安排。',
      tasks: [
        {
          id: 'task-1',
          date: '2026-04-24',
          section: 'DS',
          task_type: 'practice',
          title: '顺序表练习',
          estimated_minutes: 25
        }
      ]
    }
  }
}

function makeWrongBookCard() {
  return {
    card_id: 'wrong-book-card',
    card_type: 'wrong_book_card',
    card_version: '1',
    state: 'active',
    payload: {
      due_today_count: 3,
      total_open_count: 12,
      recent_added_count: 2
    }
  }
}

function makePlanAdjustmentCard() {
  return {
    card_id: 'plan-adjustment-card',
    card_type: 'plan_adjustment_card',
    card_version: '1',
    state: 'active',
    payload: {
      pending_count: 1,
      candidates: [
        {
          candidate_id: 'candidate-1',
          kind: 'review_task',
          source: 'plan_policy_low_practice_score',
          title: '复习：线性表练习',
          target_date: '2026-04-28',
          question_uids: ['q-1'],
          point_ids: ['408-DS-P1'],
          next_suggestion: '建议复盘本次错题。'
        }
      ],
      updated_at: '2026-04-27T10:00:00+08:00'
    },
    actions: [
      { action_id: 'adopt_plan_candidate', label: '加入计划', handler: 'server' },
      { action_id: 'dismiss_plan_candidate', label: '忽略', handler: 'server' }
    ]
  }
}

function makeQuestionCard() {
  return {
    card_id: 'question-card',
    card_type: 'question_card',
    card_version: '1',
    state: 'active',
    payload: {
      context: 'practice',
      sequence_number: 1,
      total_questions: 4,
      question_uid: 'q-1',
      section: 'DS',
      title: '单链表',
      stem: '以下哪项是单链表的特点？',
      options: [
        { key: 'A', text: '只能顺序访问' },
        { key: 'B', text: '随机访问更快' }
      ],
      answer: 'A'
    }
  }
}

function makeSubmittedQuestionCard() {
  return {
    ...makeQuestionCard(),
    state: 'submitted',
    payload: {
      ...makeQuestionCard().payload,
      selected: 'A',
      correct: true,
      correct_answer: 'A',
      analysis: '单链表只能顺序访问。'
    }
  }
}

function makeDiagnosticCard() {
  return {
    card_id: 'diagnostic-card',
    card_type: 'diagnostic_test',
    card_version: '1',
    state: 'active',
    payload: {
      diagnostic_test_id: 'diagnostic-id',
      questions: Array.from({ length: 8 }, (_, index) => ({
        sequence_number: index + 1,
        question_uid: `dq-${index + 1}`,
        section: ['DS', 'CO', 'OS', 'CN'][index % 4],
        title: `诊断题 ${index + 1}`,
        stem: `诊断题干 ${index + 1}`,
        options: [
          { key: 'A', text: '选项 A' },
          { key: 'B', text: '选项 B' }
        ]
      }))
    }
  }
}

describe('CardPart open surface', () => {
  afterEach(() => {
    vi.useRealTimers()
    while (wrappers.length > 0) {
      wrappers.pop().unmount()
    }
    document.body.innerHTML = ''
    document.body.style.overflow = ''
    routerPush.mockReset()
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 1024 })
    window.dispatchEvent(new Event('resize'))
  })

  it('opens plan cards in a canvas surface', async () => {
    const wrapper = mountCardPart({ part: makePlanCard() })

    await openSummary(wrapper)

    expect(surface()).not.toBeNull()
    expect(surface().dataset.mode).toBe('canvas')
    expect(document.body.textContent).toContain('学习计划')
    expect(document.body.style.overflow).toBe('hidden')
    expect(document.body.querySelector('.canvas-chat')).not.toBeNull()
  })

  it('opens wrong book cards in canvas and keeps start review action', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountCardPart({
      part: makeWrongBookCard(),
      submitAction
    })

    await openSummary(wrapper)
    expect(surface().dataset.mode).toBe('canvas')

    document.body.querySelector('.wrong-book-card .primary-btn').click()
    await flushUi()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'wrong-book-card',
      actionId: 'start_review',
      payload: {}
    })
  })

  it('opens plan adjustment cards in canvas and keeps candidate actions', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountCardPart({
      part: makePlanAdjustmentCard(),
      submitAction
    })

    await openSummary(wrapper)
    expect(surface().dataset.mode).toBe('canvas')

    document.body.querySelector('.plan-adjustment-card .primary-btn').click()
    await flushUi()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'plan-adjustment-card',
      actionId: 'adopt_plan_candidate',
      payload: {
        candidate_id: 'candidate-1'
      }
    })
  })

  it('opens diagnostic test cards in immersive mode', async () => {
    const wrapper = mountCardPart({ part: makeDiagnosticCard() })

    await openSummary(wrapper)

    expect(surface()).not.toBeNull()
    expect(surface().dataset.mode).toBe('immersive')
    expect(document.body.textContent).toContain('8 题基础诊断')
  })

  it('opens active question cards in immersive mode and keeps answer submission', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountCardPart({
      part: makeQuestionCard(),
      submitAction
    })

    await openSummary(wrapper)
    expect(surface().dataset.mode).toBe('immersive')

    const input = document.body.querySelector('.practice-question-card input[value="A"]')
    input.checked = true
    input.dispatchEvent(new Event('change', { bubbles: true }))
    await nextTick()
    document.body.querySelector('.practice-question-card .primary-btn').click()
    await flushUi()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'question-card',
      actionId: 'submit',
      payload: {
        selected: 'A',
        time_spent_ms: expect.any(Number)
      }
    })
  })

  it('opens submitted question cards in modal mode', async () => {
    const wrapper = mountCardPart({ part: makeSubmittedQuestionCard() })

    await openSummary(wrapper)

    expect(surface()).not.toBeNull()
    expect(surface().dataset.mode).toBe('modal')
    expect(document.body.textContent).toContain('查看解析')
  })

  it('downgrades canvas to modal on narrow screens while keeping immersive mode', async () => {
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 640 })
    window.dispatchEvent(new Event('resize'))

    const planWrapper = mountCardPart({ part: makePlanCard() })
    await openSummary(planWrapper)
    expect(surface().dataset.mode).toBe('modal')
    planWrapper.unmount()
    wrappers.pop()

    const questionWrapper = mountCardPart({ part: makeQuestionCard() })
    await openSummary(questionWrapper)
    expect(surface().dataset.mode).toBe('immersive')
  })

  it('switches canvas to modal and back to discussion mode', async () => {
    const wrapper = mountCardPart({ part: makePlanCard() })

    await openSummary(wrapper)
    expect(surface().dataset.mode).toBe('canvas')
    document.body.querySelector('button[aria-label="切换为浮层"]').click()
    await nextTick()
    expect(surface().dataset.mode).toBe('modal')

    document.body.querySelector('button[aria-label="切回讨论"]').click()
    await nextTick()
    expect(surface().dataset.mode).toBe('canvas')
  })

  it('closes from button, backdrop, and Escape', async () => {
    const wrapper = mountCardPart({ part: makeSubmittedQuestionCard() })

    await openSummary(wrapper)
    document.body.querySelector('button[aria-label="关闭卡片"]').click()
    await nextTick()
    expect(overlay()).toBeNull()
    expect(document.body.style.overflow).toBe('')

    await openSummary(wrapper)
    overlay().click()
    await nextTick()
    expect(overlay()).toBeNull()

    await openSummary(wrapper)
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await nextTick()
    expect(overlay()).toBeNull()
  })

  it('cancels delayed canvas first message when the user sends a message first', async () => {
    vi.useFakeTimers()
    const wrapper = mountCardPart({ part: makePlanCard() })

    await openSummary(wrapper)
    const input = document.body.querySelector('.canvas-composer textarea')
    input.value = '我想先改一下计划'
    input.dispatchEvent(new Event('input', { bubbles: true }))
    await nextTick()
    document.body.querySelector('.canvas-send').click()
    await nextTick()

    vi.advanceTimersByTime(2600)
    await nextTick()

    expect(document.body.textContent).toContain('我想先改一下计划')
    expect(document.body.textContent).not.toContain('我先等你看完')
  })

  it('shows delayed canvas first message when the user does not interrupt it', async () => {
    vi.useFakeTimers()
    const wrapper = mountCardPart({ part: makePlanCard() })

    await openSummary(wrapper)
    expect(document.body.textContent).not.toContain('我先等你看完')

    vi.advanceTimersByTime(2500)
    await nextTick()

    expect(document.body.textContent).toContain('我先等你看完')
  })

  it('emits workspace open without creating an overlay in workspace mode', async () => {
    const openWorkspaceCard = vi.fn()
    const wrapper = mountCardPart({
      part: makePlanCard(),
      workspaceExpandable: true,
      onOpenWorkspaceCard: openWorkspaceCard
    })

    await openSummary(wrapper)

    expect(openWorkspaceCard).toHaveBeenCalledWith(makePlanCard())
    expect(overlay()).toBeNull()
    expect(document.body.style.overflow).toBe('')
  })
})
