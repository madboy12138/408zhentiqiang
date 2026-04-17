import { describe, expect, it } from 'vitest'
import { listExamDefinitions } from '@408zhentiqiang/frontend-shared/exams'

function listCodes(items) {
  return items.map((item) => item.code)
}

describe('shared exam definition integrity', () => {
  it('keeps section and question type codes unique and non-empty for every exam', () => {
    listExamDefinitions().forEach((exam) => {
      const sectionCodes = listCodes(Array.isArray(exam.sections) ? exam.sections : [])
      const questionTypeCodes = listCodes(Array.isArray(exam.questionTypes) ? exam.questionTypes : [])

      expect(sectionCodes.length).toBeGreaterThan(0)
      expect(questionTypeCodes.length).toBeGreaterThan(0)
      expect(sectionCodes.every((code) => typeof code === 'string' && code.trim().length > 0)).toBe(true)
      expect(questionTypeCodes.every((code) => typeof code === 'string' && code.trim().length > 0)).toBe(true)
      expect(new Set(sectionCodes).size).toBe(sectionCodes.length)
      expect(new Set(questionTypeCodes).size).toBe(questionTypeCodes.length)
    })
  })

  it('requires allowedAnswerTypes and allowedSections to stay within declared sections', () => {
    listExamDefinitions().forEach((exam) => {
      const sectionCodes = new Set(listCodes(exam.sections))

      exam.questionTypes.forEach((questionType) => {
        expect(Array.isArray(questionType.allowedAnswerTypes)).toBe(true)
        expect(questionType.allowedAnswerTypes.length).toBeGreaterThan(0)
        expect(Array.isArray(questionType.allowedSections)).toBe(true)
        expect(questionType.allowedSections.length).toBeGreaterThan(0)
        questionType.allowedSections.forEach((sectionCode) => {
          expect(sectionCodes.has(sectionCode)).toBe(true)
        })
      })
    })
  })

  it('preserves the current blank and essay structure for 199 and 396', () => {
    const byCode = new Map(listExamDefinitions().map((exam) => [exam.code, exam]))

    expect(byCode.get('199')?.questionTypes).toEqual([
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

    expect(byCode.get('396')?.questionTypes).toEqual([
      {
        code: 'choice',
        label: '选择题',
        allowedAnswerTypes: ['single_choice', 'multiple_choice'],
        allowedSections: ['math', 'logic']
      },
      {
        code: 'comprehensive',
        label: '综合题',
        allowedAnswerTypes: ['structured_text'],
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

  it('preserves the math question type structure for 301, 302, and 303', () => {
    ;['301', '302', '303'].forEach((examCode) => {
      const exam = listExamDefinitions().find((item) => item.code === examCode)
      const sectionCodes = exam.sections.map((section) => section.code)
      const questionTypeCodes = exam.questionTypes.map((questionType) => questionType.code)

      expect(questionTypeCodes).toEqual(expect.arrayContaining(['choice', 'comprehensive', 'blank']))
      expect(questionTypeCodes.length).toBe(3)

      const blankQuestionType = exam.questionTypes.find((questionType) => questionType.code === 'blank')
      expect(blankQuestionType).toMatchObject({
        allowedAnswerTypes: ['formula_text'],
        allowedSections: sectionCodes
      })

      expect(new Set(sectionCodes).size).toBe(sectionCodes.length)
      expect(sectionCodes.every((code) => typeof code === 'string' && code.trim().length > 0)).toBe(true)
    })
  })
})
