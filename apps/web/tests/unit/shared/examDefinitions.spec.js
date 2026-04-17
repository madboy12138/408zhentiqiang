import { describe, expect, it } from 'vitest'
import { listExamDefinitions } from '@408zhentiqiang/frontend-shared/exams'
import {
  getExamWorkspaceCard,
  listExamWorkspaceCards,
  listExamWorkspaceCategories
} from '@408zhentiqiang/frontend-shared/exams/workspace'

describe('exam definitions', () => {
  it('splits exam core and workspace card metadata', () => {
    const exams = listExamDefinitions()
    const workspaceCards = listExamWorkspaceCards()

    expect(exams.length).toBeGreaterThan(0)
    expect(exams.map((exam) => exam.code)).toEqual(
      expect.arrayContaining(['408', '396', '333', '199', '301', '302', '303'])
    )
    expect(workspaceCards.map((item) => item.examCode)).toEqual(
      expect.arrayContaining(['408', '396', '333', '199', '301', '302', '303'])
    )

    exams.forEach((exam) => {
      expect(exam.workspaceCard).toBeUndefined()
      const workspaceCard = getExamWorkspaceCard(exam.code)
      expect(workspaceCard).toMatchObject({
        title: expect.any(String),
        subtitle: expect.any(String),
        iconKey: expect.any(String),
        accentTone: expect.any(String),
        categoryKey: expect.any(String),
        categoryLabel: expect.any(String),
        searchAliases: expect.any(Array)
      })
      expect(workspaceCard.title.length).toBeGreaterThan(0)
      expect(workspaceCard.subtitle.length).toBeGreaterThan(0)
      expect(workspaceCard.iconKey.length).toBeGreaterThan(0)
      expect(workspaceCard.accentTone.length).toBeGreaterThan(0)
      expect(workspaceCard.categoryKey.length).toBeGreaterThan(0)
      expect(workspaceCard.categoryLabel.length).toBeGreaterThan(0)
      expect(workspaceCard.searchAliases.length).toBeGreaterThan(0)
    })
  })

  it('uses the canonical major/public navigation categories', () => {
    expect(listExamWorkspaceCategories()).toEqual([
      { key: 'major', label: '专业课', order: 0 },
      { key: 'public', label: '公共课', order: 1 }
    ])

    listExamWorkspaceCards().forEach((workspaceCard) => {
      expect(['major', 'public']).toContain(workspaceCard.categoryKey)
      expect(['专业课', '公共课']).toContain(workspaceCard.categoryLabel)
    })
  })

  it('defines the 333 section and question type contract', () => {
    const exam = listExamDefinitions().find((item) => item.code === '333')
    const workspaceCard = getExamWorkspaceCard('333')

    expect(exam).toMatchObject({
      name: '教育综合',
      standardDurationMinutes: 180,
      totalScore: 150
    })
    expect(workspaceCard).toMatchObject({
      title: '333 教综',
      subtitle: '教育综合',
      iconKey: 'book-sprout',
      accentTone: 'teal',
      categoryKey: 'major',
      categoryLabel: '专业课',
      searchAliases: expect.arrayContaining(['333', '教综'])
    })
    expect(exam.sections.map((section) => section.code)).toEqual([
      'principles',
      'cn_history',
      'foreign_history',
      'psychology'
    ])
    expect(exam.questionTypes).toEqual([
      expect.objectContaining({
        code: 'choice',
        allowedAnswerTypes: ['single_choice']
      }),
      expect.objectContaining({
        code: 'comprehensive',
        allowedAnswerTypes: ['structured_text']
      })
    ])
  })

  it('defines the 199 section and question type contract', () => {
    const exam = listExamDefinitions().find((item) => item.code === '199')
    const workspaceCard = getExamWorkspaceCard('199')

    expect(exam).toMatchObject({
      name: '管理类综合能力',
      standardDurationMinutes: 180,
      totalScore: 200
    })
    expect(workspaceCard).toMatchObject({
      title: '199 管综',
      subtitle: '管理类综合能力',
      iconKey: 'target-growth',
      accentTone: 'orange',
      categoryKey: 'major',
      categoryLabel: '专业课',
      searchAliases: expect.arrayContaining(['199', '管综'])
    })
    expect(exam.sections.map((section) => section.code)).toEqual(['math', 'logic', 'writing'])
    expect(exam.questionTypes).toEqual([
      {
        code: 'choice',
        label: '选择题',
        allowedAnswerTypes: ['single_choice'],
        allowedSections: ['math', 'logic']
      },
      {
        code: 'blank',
        label: '填空题',
        allowedAnswerTypes: ['formula_text'],
        allowedSections: ['math']
      },
      {
        code: 'essay',
        label: '写作题',
        allowedAnswerTypes: ['structured_text'],
        allowedSections: ['writing']
      }
    ])
  })

  it('defines the 301 public exam contract', () => {
    const exam = listExamDefinitions().find((item) => item.code === '301')
    const workspaceCard = getExamWorkspaceCard('301')

    expect(exam).toMatchObject({
      name: '数学一',
      standardDurationMinutes: 180,
      totalScore: 150
    })
    expect(workspaceCard).toMatchObject({
      title: '301 数一',
      subtitle: '数学一',
      iconKey: 'finance-graph',
      accentTone: 'blue',
      categoryKey: 'public',
      categoryLabel: '公共课',
      searchAliases: expect.arrayContaining(['301', '数一'])
    })
    expect(exam.sections.map((section) => section.code)).toEqual([
      'advanced_math',
      'linear_algebra',
      'probability'
    ])
    expect(exam.questionTypes).toEqual([
      {
        code: 'choice',
        label: '选择题',
        allowedAnswerTypes: ['single_choice'],
        allowedSections: ['advanced_math', 'linear_algebra', 'probability']
      },
      {
        code: 'comprehensive',
        label: '解答题',
        allowedAnswerTypes: ['structured_text'],
        allowedSections: ['advanced_math', 'linear_algebra', 'probability']
      },
      {
        code: 'blank',
        label: '填空题',
        allowedAnswerTypes: ['formula_text'],
        allowedSections: ['advanced_math', 'linear_algebra', 'probability']
      }
    ])
  })
})
