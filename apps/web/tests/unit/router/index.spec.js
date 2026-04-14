import { afterEach, beforeEach, describe, expect, it } from 'vitest'

describe('router welcome routing', () => {
  beforeEach(() => {
    window.history.replaceState({}, '', '/')
  })

  afterEach(async () => {
    const { router } = await import('../../../src/router/index.js')
    await router.push('/')
  })

  it('keeps the root path on the welcome page', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/')
    expect(router.currentRoute.value.name).toBe('welcome')
  })

  it('redirects guarded routes without exam to /exam-select and preserves redirect', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/practice')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/exam-select')
    expect(router.currentRoute.value.query).toEqual({
      redirect: '/mock-exam'
    })
  })
})
