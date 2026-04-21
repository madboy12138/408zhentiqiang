import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const agentClientState = vi.hoisted(() => ({
  postCardAction: vi.fn()
}))

vi.mock('../../../src/services/agentClient', () => ({
  postCardAction: agentClientState.postCardAction
}))

describe('cardActionClient', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    agentClientState.postCardAction.mockReset()
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('uses crypto.randomUUID as the idempotency key', async () => {
    const randomUUID = vi.fn(() => 'uuid-1')
    vi.stubGlobal('crypto', { randomUUID })
    agentClientState.postCardAction.mockResolvedValue({ status: 'ok' })

    const { submitCardActionRequest } = await import('../../../src/services/cardActionClient.js')
    const result = await submitCardActionRequest({
      cardId: 'card-1',
      actionId: 'submit',
      payload: { entries: {} }
    })

    expect(result).toEqual({ status: 'ok' })
    expect(randomUUID).toHaveBeenCalled()
    expect(agentClientState.postCardAction).toHaveBeenCalledWith({
      cardId: 'card-1',
      actionId: 'submit',
      payload: { entries: {} },
      idempotencyKey: 'uuid-1'
    })
  })
})
