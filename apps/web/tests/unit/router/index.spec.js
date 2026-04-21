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

  it('redirects guarded mock-exam route without exam to /exam-select and preserves redirect', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/mock-exam')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/exam-select')
    expect(router.currentRoute.value.query).toEqual({
      redirect: '/mock-exam'
    })
  })

  it('redirects guarded practice route without exam to /exam-select and preserves redirect', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/practice')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/exam-select')
    expect(router.currentRoute.value.query).toEqual({
      redirect: '/practice'
    })
  })

  it('redirects unsupported practice exams back to mock-exam landing', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/practice?exam=396')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/mock-exam')
    expect(router.currentRoute.value.query).toEqual({
      exam: '396'
    })
  })

  it('keeps the agent route outside the exam guard', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/agent')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/agent')
    expect(router.currentRoute.value.name).toBe('agent')
  })

  it('keeps the agent practice route outside the exam guard', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/agent/practice/thread-1')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/agent/practice/thread-1')
    expect(router.currentRoute.value.name).toBe('agent-practice')
  })

  it('sanitizes strong-context routes to landing before entering exam-select', async () => {
    const { router } = await import('../../../src/router/index.js')

    await router.push('/mock-exam/result/12?year=2024')
    await router.isReady()

    expect(router.currentRoute.value.path).toBe('/exam-select')
    expect(router.currentRoute.value.query).toEqual({
      redirect: '/mock-exam?year=2024'
    })
  })
})
