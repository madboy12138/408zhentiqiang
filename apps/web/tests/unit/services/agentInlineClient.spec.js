import { describe, expect, it, vi } from 'vitest'

import { createInlineIdempotencyKey } from '../../../src/services/agentInlineClient.js'

describe('agentInlineClient', () => {
  it('uses crypto.randomUUID when available', () => {
    vi.stubGlobal('crypto', {
      randomUUID: () => '11111111-2222-4333-8444-555555555555'
    })

    expect(createInlineIdempotencyKey()).toBe('11111111-2222-4333-8444-555555555555')
  })

  it('falls back to a UUID-shaped idempotency key without crypto.randomUUID', () => {
    vi.stubGlobal('crypto', undefined)
    vi.spyOn(Math, 'random').mockReturnValue(0)

    expect(createInlineIdempotencyKey()).toBe('00000000-0000-4000-8000-000000000000')
  })
})
