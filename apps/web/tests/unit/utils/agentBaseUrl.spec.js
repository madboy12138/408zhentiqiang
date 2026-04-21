import { describe, expect, it } from 'vitest'
import { createAgentBaseUrlResolver, resolveAgentBaseUrl } from '../../../src/utils/agentBaseUrl'

describe('agent base url resolution', () => {
  it('falls back to the local agent port when no env value is provided', () => {
    const resolve = createAgentBaseUrlResolver({
      env: {}
    })

    expect(resolve()).toBe('http://127.0.0.1:8100')
    expect(resolveAgentBaseUrl()).toBe('http://127.0.0.1:8100')
  })

  it('trims the configured agent base url', () => {
    const resolve = createAgentBaseUrlResolver({
      env: {
        VITE_AGENT_BASE_URL: 'http://127.0.0.1:8100/'
      }
    })

    expect(resolve()).toBe('http://127.0.0.1:8100')
  })
})
