import { emitQuestionBankUpdate, subscribeQuestionBankUpdates } from '../../../src/utils/questionBankSync'

describe('questionBankSync', () => {
  it('normalizes affected years and notifies local subscribers', () => {
    const handler = vi.fn()
    const unsubscribe = subscribeQuestionBankUpdates(handler)

    const detail = emitQuestionBankUpdate({
      affectedYears: ['2025', 2025, 0, 'bad', 2026],
      questionUid: 'q_sync_1',
      reason: 'unit-test'
    })

    expect(detail.affectedYears).toEqual([2025, 2026])
    expect(handler).toHaveBeenCalledWith(
      expect.objectContaining({
        affectedYears: [2025, 2026],
        questionUid: 'q_sync_1',
        reason: 'unit-test'
      })
    )

    unsubscribe()
  })
})
