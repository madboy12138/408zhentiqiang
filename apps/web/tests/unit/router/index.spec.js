import { afterEach, beforeEach, describe, expect, it } from 'vitest'

describe('router 408 Agent cutover', () => {
  beforeEach(() => {
    window.history.replaceState({}, '', '/')
  })

  afterEach(async () => {
    const { router } = await import('../../../src/router/index.js')
    await router.push('/agent?exam=408')
  })

  it('redirects root to the 408 Agent workspace', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/agent')
    expect(router.currentRoute.value.name).toBe('agent')
    expect(router.currentRoute.value.query).toEqual({ exam: '408' })
  })

  it('defaults /agent to exam=408', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/agent/practice/reset-thread?exam=408')
    await router.push('/agent')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/agent')
    expect(router.currentRoute.value.name).toBe('agent')
    expect(router.currentRoute.value.query).toEqual({ exam: '408' })
  })

  it('keeps explicit Agent exam context', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/agent?exam=408')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/agent')
    expect(router.currentRoute.value.name).toBe('agent')
    expect(router.currentRoute.value.query).toEqual({ exam: '408' })
  })

  it('keeps Agent practice routes and injects 408 context', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/agent/practice/thread-1')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/agent/practice/thread-1')
    expect(router.currentRoute.value.name).toBe('agent-practice')
    expect(router.currentRoute.value.query).toEqual({ exam: '408' })
  })

  it('redirects removed inline routes back to Home', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/agent/inline/thread-1?exam=408')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/agent')
    expect(router.currentRoute.value.name).toBe('agent')
    expect(router.currentRoute.value.query).toEqual({ exam: '408' })
  })

  it('redirects legacy learning routes back to Agent', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/legacy-learning/result/12?year=2024')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/agent')
    expect(router.currentRoute.value.name).toBe('agent')
    expect(router.currentRoute.value.query).toEqual({ exam: '408' })
  })
})
