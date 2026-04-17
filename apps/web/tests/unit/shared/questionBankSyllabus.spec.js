import { describe, expect, it } from 'vitest'
import {
  getOrderedPointEntriesBySubject,
  getSyllabusPointMeta,
  getSyllabusPointName,
  getSyllabusSubjectNameByKey,
  getSyllabusTreeBySubject,
  resolveSyllabusPointId
} from '../../../src/data/questionBank/syllabus'

describe('questionBank/syllabus', () => {
  it('returns subject names for exam-scoped taxonomy keys', () => {
    expect(getSyllabusSubjectNameByKey('396_math')).toBe('数学基础')
    expect(getSyllabusSubjectNameByKey('199_math')).toBe('数学基础')
    expect(getSyllabusSubjectNameByKey('301_advanced_math')).toBe('高等数学')
  })

  it('resolves legacy point ids to canonical point ids with taxonomy scoping', () => {
    expect(resolveSyllabusPointId('MATH-1-1')).toBe('')
    expect(resolveSyllabusPointId('MATH-1-1', { taxonomyKey: '396_math' })).toBe('396-MATH-1-1')
    expect(resolveSyllabusPointId('MATH-1-1', { taxonomyKey: '199_math' })).toBe('199-MATH-1-1')
    expect(resolveSyllabusPointId('AM-1-1', { taxonomyKey: '301_advanced_math' })).toBe('301-AM-1-1')
    expect(resolveSyllabusPointId('AM-1-1', { taxonomyKey: '302_advanced_math' })).toBe('302-AM-1-1')
    expect(resolveSyllabusPointId('AM-1-1', { taxonomyKey: '303_advanced_math' })).toBe('303-AM-1-1')
  })

  it('keeps 396/199 and 301/302/303 taxonomies isolated', () => {
    const math396 = getOrderedPointEntriesBySubject('数学基础', { taxonomyKey: '396_math' })
    const math199 = getOrderedPointEntriesBySubject('数学基础', { taxonomyKey: '199_math' })
    const advanced301 = getOrderedPointEntriesBySubject('高等数学', { taxonomyKey: '301_advanced_math' })
    const advanced302 = getOrderedPointEntriesBySubject('高等数学', { taxonomyKey: '302_advanced_math' })
    const advanced303 = getOrderedPointEntriesBySubject('高等数学', { taxonomyKey: '303_advanced_math' })

    expect(math396[0]?.id).toBe('396-MATH-1-1')
    expect(math199[0]?.id).toBe('199-MATH-1-1')
    expect(advanced301[0]?.id).toBe('301-AM-1-1')
    expect(advanced302[0]?.id).toBe('302-AM-1-1')
    expect(advanced303[0]?.id).toBe('303-AM-1-1')
    expect(new Set([math396[0]?.id, math199[0]?.id, advanced301[0]?.id, advanced302[0]?.id, advanced303[0]?.id]).size).toBe(5)
  })

  it('exposes canonical point names while preserving legacy point lookups', () => {
    expect(getSyllabusPointName('303-AM-2-1')).toBe('一元函数微分学')
    expect(getSyllabusPointName('AM-2-1', { taxonomyKey: '303_advanced_math' })).toBe('一元函数微分学')
    expect(getSyllabusPointName('AM-2-1')).toBe('AM-2-1')

    expect(getSyllabusPointMeta('AM-2-1', { taxonomyKey: '303_advanced_math' })).toMatchObject({
      id: '303-AM-2-1',
      name: '一元函数微分学'
    })

    expect(getSyllabusTreeBySubject('高等数学', { taxonomyKey: '303_advanced_math' })).toMatchObject({
      subject: '高等数学',
      taxonomyKey: '303_advanced_math',
      chapters: expect.arrayContaining([
        expect.objectContaining({
          chapterNumber: '2',
          points: expect.arrayContaining([expect.objectContaining({ id: '303-AM-2-1' })])
        })
      ])
    })
  })
})
