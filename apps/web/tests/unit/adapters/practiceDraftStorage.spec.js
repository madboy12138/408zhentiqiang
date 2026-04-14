import {
  readPracticeDraftBuckets,
  readPracticeDrafts,
  writePracticeDrafts
} from '../../../src/adapters/practiceDraftStorage'

describe('practiceDraftStorage', () => {
  it('keeps draft buckets isolated by examCode', () => {
    writePracticeDrafts('408', {
      '408:q-1': '408 draft'
    })
    writePracticeDrafts('396', {
      '396:q-1': '396 draft'
    })

    expect(readPracticeDrafts('408')).toEqual({
      '408:q-1': '408 draft'
    })
    expect(readPracticeDrafts('396')).toEqual({
      '396:q-1': '396 draft'
    })
    expect(readPracticeDraftBuckets()).toEqual({
      '396': {
        '396:q-1': '396 draft'
      },
      '408': {
        '408:q-1': '408 draft'
      }
    })
  })

  it('stores empty examCode drafts in the default bucket', () => {
    writePracticeDrafts('', {
      'q-1': 'anonymous draft'
    })

    expect(readPracticeDrafts()).toEqual({
      'q-1': 'anonymous draft'
    })
    expect(readPracticeDraftBuckets()).toEqual({
      __default__: {
        'q-1': 'anonymous draft'
      }
    })
  })

  it('removes empty buckets and clears the storage key when the last bucket is emptied', () => {
    writePracticeDrafts('408', {
      '408:q-1': 'draft'
    })
    writePracticeDrafts('396', {
      '396:q-1': 'other draft'
    })

    writePracticeDrafts('408', {})
    expect(readPracticeDraftBuckets()).toEqual({
      '396': {
        '396:q-1': 'other draft'
      }
    })
    expect(localStorage.getItem('question.subjective-drafts.v2')).not.toBeNull()

    writePracticeDrafts('396', {})
    expect(readPracticeDraftBuckets()).toEqual({})
    expect(localStorage.getItem('question.subjective-drafts.v2')).toBeNull()
  })

  it('returns empty snapshots when storage data is malformed', () => {
    localStorage.setItem('question.subjective-drafts.v2', '{bad-json')

    expect(readPracticeDraftBuckets()).toEqual({})
    expect(readPracticeDrafts('408')).toEqual({})
  })
})
