import { describe, expect, it, vi } from 'vitest'
import { reactive } from 'vue'
import { useExamReviewWrongBook } from '../../../src/composables/useExamReviewWrongBook'

function createWrongBookStore(options = {}) {
  const { collected = [], addImpl } = options
  const itemsByKey = reactive({})
  const savingByKey = reactive({})

  collected.forEach((questionUid) => {
    itemsByKey[questionUid] = {
      collected: true,
      count: 1,
      lastTriggeredAt: Date.now()
    }
  })

  const add = vi.fn(async (item) => {
    if (typeof addImpl === 'function') {
      return await addImpl(item, itemsByKey)
    }

    itemsByKey[item.questionUid] = {
      collected: true,
      count: 1,
      lastTriggeredAt: Date.now()
    }
    return { ok: true, action: 'added' }
  })

  return {
    itemsByKey,
    savingByKey,
    sync: vi.fn(),
    add,
    remove: vi.fn()
  }
}

const reviewItems = [
  {
    questionUid: 'wrong-choice-1',
    type: 'choice',
    selectedOption: 'A',
    correctAnswer: 'B',
    year: 2025,
    questionId: 1
  },
  {
    questionUid: 'correct-choice',
    type: 'choice',
    selectedOption: 'C',
    correctAnswer: 'C',
    year: 2025,
    questionId: 2
  },
  {
    questionUid: 'unanswered-choice',
    type: 'choice',
    selectedOption: '',
    correctAnswer: 'D',
    year: 2025,
    questionId: 3
  },
  {
    questionUid: 'subjective-answer',
    type: 'subjective',
    subjectiveAnswer: '作答内容',
    year: 2025,
    questionId: 4
  },
  {
    questionUid: 'already-collected',
    type: 'choice',
    selectedOption: 'D',
    correctAnswer: 'A',
    year: 2025,
    questionId: 5
  },
  {
    questionUid: 'wrong-choice-1',
    type: 'choice',
    selectedOption: 'A',
    correctAnswer: 'B',
    year: 2025,
    questionId: 1
  }
]

describe('useExamReviewWrongBook', () => {
  it('batch adds only uncollected objective wrong review items', async () => {
    const store = createWrongBookStore({ collected: ['already-collected'] })
    const onUpdated = vi.fn()
    const wrongBook = useExamReviewWrongBook({ wrongBookStore: store, onUpdated })

    expect(wrongBook.wrongBookButtonLabel({ questionUid: 'wrong-choice-1' })).toBe('加入错题中心')
    expect(wrongBook.wrongBookBatchButtonLabel(reviewItems)).toBe('一键加入 1 道客观错题')
    expect(wrongBook.canBatchAddToWrongBook(reviewItems)).toBe(true)

    await wrongBook.addObjectiveWrongItemsToWrongBook(reviewItems)

    expect(store.add).toHaveBeenCalledTimes(1)
    expect(store.add).toHaveBeenCalledWith(
      expect.objectContaining({
        questionUid: 'wrong-choice-1',
        selectedOption: 'A',
        correctAnswer: 'B'
      }),
      { count: 1 }
    )
    expect(onUpdated).toHaveBeenCalledWith({
      action: 'added',
      questionUid: 'wrong-choice-1',
      year: 2025,
      questionId: 1
    })
    expect(wrongBook.wrongBookButtonLabel({ questionUid: 'wrong-choice-1' })).toBe('已加入错题中心')
    expect(wrongBook.wrongBookBatchButtonLabel(reviewItems)).toBe('客观错题已全部加入')
  })

  it('reports partial batch add failures', async () => {
    const store = createWrongBookStore({
      addImpl(item, itemsByKey) {
        if (item.questionUid === 'failed-choice') {
          return { ok: false, action: 'added', error: new Error('network down') }
        }

        itemsByKey[item.questionUid] = {
          collected: true,
          count: 1,
          lastTriggeredAt: Date.now()
        }
        return { ok: true, action: 'added' }
      }
    })
    const onUpdated = vi.fn()
    const wrongBook = useExamReviewWrongBook({ wrongBookStore: store, onUpdated })

    await wrongBook.addObjectiveWrongItemsToWrongBook([
      {
        questionUid: 'ok-choice',
        type: 'choice',
        selectedOption: 'A',
        correctAnswer: 'B',
        year: 2025,
        questionId: 6
      },
      {
        questionUid: 'failed-choice',
        type: 'choice',
        selectedOption: 'C',
        correctAnswer: 'D',
        year: 2025,
        questionId: 7
      }
    ])

    expect(store.add).toHaveBeenCalledTimes(2)
    expect(onUpdated).toHaveBeenCalledTimes(1)
    expect(onUpdated).toHaveBeenCalledWith({
      action: 'added',
      questionUid: 'ok-choice',
      year: 2025,
      questionId: 6
    })
    expect(wrongBook.actionErrorText.value).toBe('已加入 1 道，1 道失败，请稍后重试')
  })
})
