import { describe, expect, it } from 'vitest'
import { listExamDefinitions } from '@408zhentiqiang/frontend-shared/exams'

describe('exam definitions', () => {
  it('exposes workspaceCard metadata for every exam', () => {
    const exams = listExamDefinitions()

    expect(exams.length).toBeGreaterThan(0)
    expect(exams.map((exam) => exam.code)).toEqual(expect.arrayContaining(['408', '396', '333', '199']))

    exams.forEach((exam) => {
      expect(exam.workspaceCard).toMatchObject({
        title: expect.any(String),
        subtitle: expect.any(String),
        iconKey: expect.any(String),
        accentTone: expect.any(String)
      })
      expect(exam.workspaceCard.title.length).toBeGreaterThan(0)
      expect(exam.workspaceCard.subtitle.length).toBeGreaterThan(0)
      expect(exam.workspaceCard.iconKey.length).toBeGreaterThan(0)
      expect(exam.workspaceCard.accentTone.length).toBeGreaterThan(0)
    })
  })

  it('defines the 333 section and question type contract', () => {
    const exam = listExamDefinitions().find((item) => item.code === '333')

    expect(exam).toMatchObject({
      name: '教育综合',
      standardDurationMinutes: 180,
      totalScore: 150,
      workspaceCard: {
        title: '333 教综',
        subtitle: '教育综合',
        iconKey: 'logic-cube',
        accentTone: 'blue'
      }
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

    expect(exam).toMatchObject({
      name: '管理类综合能力',
      standardDurationMinutes: 180,
      totalScore: 200,
      workspaceCard: {
        title: '199 管综',
        subtitle: '管理类综合能力',
        iconKey: 'logic-cube',
        accentTone: 'plum'
      }
    })
    expect(exam.sections.map((section) => section.code)).toEqual(['math', 'logic', 'writing'])
    expect(exam.questionTypes).toEqual([
      expect.objectContaining({
        code: 'choice',
        allowedAnswerTypes: ['single_choice'],
        allowedSections: ['math', 'logic']
      }),
      expect.objectContaining({
        code: 'essay',
        allowedAnswerTypes: ['structured_text'],
        allowedSections: ['writing']
      })
    ])
  })
})
