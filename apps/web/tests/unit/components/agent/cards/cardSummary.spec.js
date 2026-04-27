import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest'

import { getCardSummary } from '../../../../../src/components/agent/cards/_shared/cardSummary.js'

describe('cardSummary.getCardSummary', () => {
  describe('plan_card', () => {
    beforeEach(() => {
      vi.useFakeTimers()
      vi.setSystemTime(new Date('2026-04-23T09:00:00'))
    })

    afterEach(() => {
      vi.useRealTimers()
    })

    it('uses kicker 计划 + tone plan + CTA 查看详情', () => {
      const summary = getCardSummary({
        card_type: 'plan_card',
        payload: { scope: 'goal', tasks: [] }
      })
      expect(summary.kicker).toBe('计划')
      expect(summary.tone).toBe('plan')
      expect(summary.ctaLabel).toBe('查看详情')
      expect(summary.ctaTone).toBe('primary')
      expect(summary.deprecated).toBe(false)
    })

    it('derives Day N · {section} subtitle from tasks', () => {
      const summary = getCardSummary({
        card_type: 'plan_card',
        payload: {
          scope: 'goal',
          tasks: [
            { date: '2026-04-21', section: '极限', completed: true },
            { date: '2026-04-22', section: '导数', completed: true },
            { date: '2026-04-23', section: '极限与导数综合', completed: false },
            { date: '2026-04-24', section: '中值定理' }
          ]
        }
      })
      expect(summary.subtitle).toBe('Day 3 · 极限与导数综合')
      expect(summary.durationLabel).toBe('4 天')
    })

    it('falls back to day count when date data missing', () => {
      const summary = getCardSummary({
        card_type: 'plan_card',
        payload: { scope: 'subject', total_days: 7 }
      })
      expect(summary.subtitle).toBe('本学科')
      expect(summary.durationLabel).toBe('7 天')
    })

    it('prefers the first incomplete task section of the current day', () => {
      const summary = getCardSummary({
        card_type: 'plan_card',
        payload: {
          tasks: [
            { date: '2026-04-23', section: '极限', completed: true },
            { date: '2026-04-23', section: '导数', completed: false }
          ]
        }
      })
      expect(summary.subtitle).toBe('Day 1 · 导数')
    })
  })

  describe('diagnostic_test', () => {
    it('shows question count duration + subject mix subtitle when active', () => {
      const summary = getCardSummary({
        card_type: 'diagnostic_test',
        state: 'active',
        payload: {
          questions: [
            { question_uid: '1', section: 'DS' },
            { question_uid: '2', section: 'DS' },
            { question_uid: '3', section: 'CO' },
            { question_uid: '4', section: 'OS' },
            { question_uid: '5', section: 'CN' }
          ]
        }
      })
      expect(summary.kicker).toBe('测试')
      expect(summary.durationLabel).toBe('5 题')
      expect(summary.subtitle).toBe('5 题 · 数据结构·计组·操统·计网')
      expect(summary.ctaLabel).toBe('开始测试')
      expect(summary.ctaTone).toBe('warning')
    })

    it('switches to result subtitle + 查看结果 CTA when completed', () => {
      const summary = getCardSummary({
        card_type: 'diagnostic_test',
        state: 'completed',
        payload: {
          questions: [{ section: 'DS' }, { section: 'CO' }, { section: 'OS' }],
          stats: { correct_count: 2, question_count: 3 }
        }
      })
      expect(summary.subtitle).toBe('正确 2/3')
      expect(summary.ctaLabel).toBe('查看结果')
      expect(summary.ctaTone).toBe('primary')
    })
  })

  describe('self_assessment', () => {
    it('uses kicker 自评 + duration 4 科 + section mix subtitle when active', () => {
      const summary = getCardSummary({
        card_type: 'self_assessment',
        state: 'active',
        payload: { entries: {} }
      })
      expect(summary.kicker).toBe('自评')
      expect(summary.tone).toBe('test')
      expect(summary.durationLabel).toBe('4 科')
      expect(summary.subtitle).toBe('数据结构·计组·操统·计网')
      expect(summary.ctaLabel).toBe('开始自评')
      expect(summary.ctaTone).toBe('warning')
    })

    it('shows partial progress in duration when some sections filled', () => {
      const summary = getCardSummary({
        card_type: 'self_assessment',
        state: 'active',
        payload: {
          entries: {
            DS: { level: 'basic' },
            CO: { level: 'intermediate' }
          }
        }
      })
      expect(summary.durationLabel).toBe('2/4 科')
    })

    it('switches CTA to 查看自评 when completed', () => {
      const summary = getCardSummary({
        card_type: 'self_assessment',
        state: 'completed',
        payload: {
          entries: {
            DS: { level: 'basic' },
            CO: { level: 'intermediate' },
            OS: { level: 'advanced' },
            CN: { level: 'none' }
          }
        }
      })
      expect(summary.subtitle).toBe('✓ 已保存')
      expect(summary.durationLabel).toBe('4 科')
      expect(summary.ctaLabel).toBe('查看自评')
      expect(summary.ctaTone).toBe('primary')
    })
  })

  describe('concept_explanation_card', () => {
    it('uses kicker 讲解 + subject·chapter subtitle', () => {
      const summary = getCardSummary({
        card_type: 'concept_explanation_card',
        payload: {
          point_name: '极限的精确定义',
          subject: '高等数学',
          chapter: '极限与连续',
          knowledge_points: ['limit_def', 'limit_property']
        }
      })
      expect(summary.kicker).toBe('讲解')
      expect(summary.tone).toBe('reading')
      expect(summary.title).toBe('极限的精确定义')
      expect(summary.subtitle).toBe('高等数学 · 极限与连续')
      expect(summary.durationLabel).toBe('2 知识点')
      expect(summary.ctaLabel).toBe('查看讲解')
    })

    it('prefixes 今日计划 when in_today_plan is true', () => {
      const summary = getCardSummary({
        card_type: 'concept_explanation_card',
        payload: { in_today_plan: true, subject: '数学', chapter: '极限' }
      })
      expect(summary.subtitle).toBe('今日计划 · 数学 · 极限')
    })
  })

  describe('daily_retrospective', () => {
    it('uses 今日复盘 fallback title when no payload.title', () => {
      const summary = getCardSummary({
        card_type: 'daily_retrospective',
        payload: { local_date: '2026-04-22', segments: { header: { total_minutes: 95 } } }
      })
      expect(summary.title).toBe('今日复盘')
      expect(summary.subtitle).toBe('2026-04-22 · 95 min')
      expect(summary.durationLabel).toBe('95 min')
      expect(summary.ctaLabel).toBe('查看复盘')
    })

    it('switches CTA to 重试生成 when summary_error exists', () => {
      const summary = getCardSummary({
        card_type: 'daily_retrospective',
        state: 'error',
        payload: { local_date: '2026-04-22', summary_error: 'LLM timeout' }
      })
      expect(summary.subtitle).toBe('2026-04-22')
      expect(summary.ctaLabel).toBe('重试生成')
      expect(summary.ctaTone).toBe('warning')
    })
  })

  describe('wrong_book_card', () => {
    it('shows 今日到期/总量 subtitle and 开始复习 CTA when due > 0', () => {
      const summary = getCardSummary({
        card_type: 'wrong_book_card',
        state: 'active',
        payload: { due_today_count: 6, total_open_count: 24 }
      })
      expect(summary.subtitle).toBe('今日到期 6 / 总量 24')
      expect(summary.durationLabel).toBe('今日 6')
      expect(summary.ctaLabel).toBe('开始复习')
      expect(summary.ctaTone).toBe('warning')
    })

    it('falls back to 查看错题 when nothing due today', () => {
      const summary = getCardSummary({
        card_type: 'wrong_book_card',
        state: 'active',
        payload: { due_today_count: 0, total_open_count: 12 }
      })
      expect(summary.ctaLabel).toBe('查看错题')
      expect(summary.ctaTone).toBe('primary')
      expect(summary.durationLabel).toBe('12 题')
    })
  })

  describe('plan_adjustment_card', () => {
    it('shows pending count and first candidate in summary metadata', () => {
      const summary = getCardSummary({
        card_type: 'plan_adjustment_card',
        state: 'active',
        payload: {
          pending_count: 2,
          candidates: [
            {
              title: '复习：线性表练习',
              target_date: '2026-04-28'
            }
          ]
        }
      })
      expect(summary.kicker).toBe('建议')
      expect(summary.tone).toBe('plan')
      expect(summary.title).toBe('待确认计划建议')
      expect(summary.subtitle).toBe('2 项待确认 · 复习：线性表练习 · 2026-04-28')
      expect(summary.durationLabel).toBe('2 项')
      expect(summary.ctaLabel).toBe('查看建议')
    })

    it('uses neutral CTA for completed empty center', () => {
      const summary = getCardSummary({
        card_type: 'plan_adjustment_card',
        state: 'completed',
        payload: {
          pending_count: 0,
          candidates: []
        }
      })
      expect(summary.subtitle).toBe('暂无待确认建议')
      expect(summary.ctaTone).toBe('neutral')
    })

    it('summarizes load reduction candidates with minutes delta', () => {
      const summary = getCardSummary({
        card_type: 'plan_adjustment_card',
        state: 'active',
        payload: {
          pending_count: 1,
          candidates: [
            {
              kind: 'load_reduction',
              title: '为补做任务减负',
              estimated_minutes_delta: 45
            }
          ]
        }
      })
      expect(summary.subtitle).toBe('1 项待确认 · 为补做任务减负 · 减少 45 分钟')
      expect(summary.durationLabel).toBe('1 项')
    })

    it('summarizes grouped review candidates with point and question count', () => {
      const summary = getCardSummary({
        card_type: 'plan_adjustment_card',
        state: 'active',
        payload: {
          pending_count: 1,
          candidates: [
            {
              kind: 'review_group',
              is_group: true,
              title: '复习：数组与顺序表',
              point_name: '数组与顺序表',
              question_uids: ['q-1', 'q-2', 'q-3'],
              metrics: { question_count: 3 }
            }
          ]
        }
      })
      expect(summary.subtitle).toBe('1 项待确认 · 数组与顺序表 · 3 道错题')
      expect(summary.durationLabel).toBe('1 项')
    })
  })

  describe('practice_question / review_question (transitional)', () => {
    it('shows N/M progress + section subtitle', () => {
      const summary = getCardSummary({
        card_type: 'practice_question',
        state: 'active',
        payload: { sequence_number: 3, total_questions: 10, section: '数据结构' }
      })
      expect(summary.kicker).toBe('题目')
      expect(summary.subtitle).toBe('3/10 · 数据结构')
      expect(summary.durationLabel).toBe('3/10 题')
      expect(summary.ctaLabel).toBe('开始练习')
    })

    it('switches to 查看解析 + 已答对 hint after submission', () => {
      const summary = getCardSummary({
        card_type: 'review_question',
        state: 'submitted',
        payload: { sequence_number: 4, total_questions: 6, section: '操统', correct: true }
      })
      expect(summary.tone).toBe('wrong')
      expect(summary.subtitle).toBe('4/6 · 操统 · 已答对')
      expect(summary.ctaLabel).toBe('查看解析')
      expect(summary.ctaTone).toBe('primary')
    })
  })

  describe('practice_summary / review_summary (transitional)', () => {
    it('renders 正确 N/M · 用时 T subtitle from time_spent_ms', () => {
      const summary = getCardSummary({
        card_type: 'practice_summary',
        payload: { correct: 7, total: 10, time_spent_ms: 8 * 60 * 1000 + 12 * 1000 }
      })
      expect(summary.kicker).toBe('总结')
      expect(summary.subtitle).toBe('正确 7/10 · 用时 8 分 12 秒')
      expect(summary.durationLabel).toBe('8 分 12 秒')
    })

    it('falls back to accuracy when total/time missing', () => {
      const summary = getCardSummary({
        card_type: 'review_summary',
        payload: { accuracy: 0.83 }
      })
      expect(summary.subtitle).toBe('正确率 83%')
      expect(summary.tone).toBe('wrong')
    })
  })

  describe('versionBadge', () => {
    it('emits 已更新 when payload.version > 1', () => {
      const summary = getCardSummary({
        card_type: 'plan_card',
        payload: { version: 2, scope: 'goal', tasks: [] }
      })
      expect(summary.versionBadge).toBe('已更新')
    })

    it('emits 已更新 when previous_version_id is present', () => {
      const summary = getCardSummary({
        card_type: 'plan_card',
        payload: { previous_version_id: 'plan-old', tasks: [] }
      })
      expect(summary.versionBadge).toBe('已更新')
    })

    it('emits empty string for unversioned cards', () => {
      const summary = getCardSummary({ card_type: 'plan_card', payload: { tasks: [] } })
      expect(summary.versionBadge).toBe('')
    })
  })

  describe('origin breadcrumb', () => {
    it('returns an empty origin trail when origin is missing', () => {
      const summary = getCardSummary({ card_type: 'plan_card', payload: { tasks: [] } })
      expect(summary.originTrail).toEqual({
        hasOrigin: false,
        type: null,
        label: '',
        refs: [],
        text: ''
      })
    })

    it('formats single origin refs for breadcrumbs', () => {
      const summary = getCardSummary({
        card_type: 'concept_explanation_card',
        payload: { point_name: '链式存储' },
        origin: {
          type: 'single',
          label: '来自错题',
          refs: [{ ref_type: 'question', ref_id: 'q-1', id: 'card-q-1', label: '单链表错题', navigable: true }]
        }
      })
      expect(summary.originTrail.text).toBe('来自错题 · 单链表错题')
      expect(summary.originTrail.refs[0]).toMatchObject({
        ref_type: 'question',
        ref_id: 'q-1',
        id: 'card-q-1',
        navigable: true
      })
    })

    it('omits abstract fallback label when refs carry concrete context', () => {
      // Regression for R3 smoke rerun bug #4: plan_card origin with a single
      // "诊断结果" ref used to render as "来自一处上下文 / 诊断结果". The
      // fallback label is redundant when refs already convey the source.
      const summary = getCardSummary({
        card_type: 'plan_card',
        payload: { tasks: [] },
        origin: {
          type: 'single',
          refs: [
            { ref_type: 'diagnostic_test', ref_id: 'dt-1', label: '诊断结果', navigable: true }
          ]
        }
      })
      expect(summary.originTrail.label).toBe('')
      expect(summary.originTrail.text).toBe('诊断结果')
    })

    it('formats multi origin refs in their original order without abstract prefix', () => {
      const summary = getCardSummary({
        card_type: 'daily_retrospective',
        payload: {},
        origin: {
          type: 'multi',
          refs: [
            { ref_type: 'session', ref_id: 's-1', label: '上午练习' },
            { ref_type: 'wrong_book', ref_id: 'w-1', label: '晚间错题' }
          ]
        }
      })
      expect(summary.originTrail.label).toBe('')
      expect(summary.originTrail.text).toBe('上午练习 / 晚间错题')
    })

    it('keeps explicit origin.label even when refs are present', () => {
      const summary = getCardSummary({
        card_type: 'concept_explanation_card',
        payload: { point_name: '链式存储' },
        origin: {
          type: 'single',
          label: '用户直接请求',
          refs: [{ ref_type: 'concept_point', ref_id: 'p-1', label: '链式存储', navigable: false }]
        }
      })
      expect(summary.originTrail.label).toBe('用户直接请求')
      expect(summary.originTrail.text).toBe('用户直接请求 · 链式存储')
    })

    it('falls back to abstract label only when refs are empty', () => {
      const summary = getCardSummary({
        card_type: 'plan_card',
        payload: { tasks: [] },
        origin: { type: 'analytical' }
      })
      expect(summary.originTrail.label).toBe('Agent 推荐')
    })

    it('uses analytical label as recommendation reason', () => {
      const summary = getCardSummary({
        card_type: 'wrong_book_card',
        payload: {},
        origin: {
          type: 'analytical',
          label: '最近 3 天未复习 + OS 章节权重高'
        }
      })
      expect(summary.originTrail.type).toBe('analytical')
      expect(summary.originTrail.text).toBe('最近 3 天未复习 + OS 章节权重高')
    })
  })

  describe('merged types (forward-compat)', () => {
    it('question_card context=review uses wrong tone', () => {
      const summary = getCardSummary({
        card_type: 'question_card',
        payload: { context: 'review' }
      })
      expect(summary.tone).toBe('wrong')
      expect(summary.ctaLabel).toBe('开始复习')
    })

    it('session_summary mode=review_summary uses wrong tone', () => {
      const summary = getCardSummary({
        card_type: 'session_summary',
        payload: { mode: 'review_summary' }
      })
      expect(summary.tone).toBe('wrong')
      expect(summary.kicker).toBe('总结')
    })
  })
})
