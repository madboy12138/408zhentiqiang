import { describe, expect, it } from 'vitest'
import {
  buildGroupedSelectedQuestions,
  buildSpecialPracticePointStats,
  buildSpecialPracticeTree
} from '../../../src/utils/specialPracticeTreeBuilder'
import { getSyllabusTreeBySubject } from '../../../src/data/questionBank/syllabus'

describe('specialPracticeTreeBuilder', () => {
  it('builds subject tree chapters and fallback buckets for unassigned questions', () => {
    const dsTree = getSyllabusTreeBySubject('数据结构')
    const firstPointId = dsTree.chapters[0].points[0].id

    const tree = buildSpecialPracticeTree({
      subjectConfig: [{ key: 'ds', name: '数据结构' }],
      currentSubject: 'ds',
      subjectQuestions: [
        { key: '2024-1', id: 1, year: 2024, type: 'choice', pointIds: [firstPointId] },
        { key: '2024-2', id: 2, year: 2024, type: 'subjective', pointIds: [] }
      ]
    })

    expect(tree.id).toBe('ds')
    expect(tree.chapters.some((chapter) => chapter.points.some((point) => point.pointId === firstPointId))).toBe(true)
    expect(tree.chapters.some((chapter) => chapter.id === 'ds-chapter-unassigned')).toBe(true)
  })

  it('groups selected questions by registry-defined practice group and computes point stats', () => {
    const grouped = buildGroupedSelectedQuestions([
      { id: 2, year: 2024, type: 'subjective' },
      { id: 1, year: 2024, type: 'choice' }
    ])

    expect(grouped.map((item) => item.key)).toEqual(['choice', 'subjective'])
    expect(grouped[0].rangeLabel).toBe('1')
    expect(grouped[1].rangeLabel).toBe('2')

    const tree = {
      chapters: [
        {
          points: [
            {
              id: 'POINT-1',
              questionIds: ['q-1', 'q-2']
            }
          ]
        }
      ]
    }

    const questionMap = new Map([
      ['q-1', { status: 'correct', isDone: true }],
      ['q-2', { status: 'wrong', isDone: true }]
    ])

    expect(buildSpecialPracticePointStats(tree, questionMap)).toEqual({
      'POINT-1': {
        total: 2,
        done: 2,
        progress: 100,
        accuracy: 60
      }
    })
  })
})
