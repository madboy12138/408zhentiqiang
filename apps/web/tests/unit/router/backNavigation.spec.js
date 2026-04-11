import { afterEach, describe, expect, it, vi } from 'vitest'
import { navigateBackOrReplace } from '../../../src/router/backNavigation.js'

describe('backNavigation', () => {
  afterEach(() => {
    window.history.replaceState(null, '', '/')
  })

  it('uses router.back when vue-router history state has a back entry', () => {
    const router = {
      back: vi.fn(),
      replace: vi.fn()
    }

    window.history.replaceState({ back: '/mock-exam' }, '', '/mock-exam/result/12')

    navigateBackOrReplace(router, '/mock-exam')

    expect(router.back).toHaveBeenCalledTimes(1)
    expect(router.replace).not.toHaveBeenCalled()
  })

  it('falls back to router.replace when there is no back entry', () => {
    const router = {
      back: vi.fn(),
      replace: vi.fn()
    }

    navigateBackOrReplace(router, '/mock-exam')

    expect(router.back).not.toHaveBeenCalled()
    expect(router.replace).toHaveBeenCalledWith('/mock-exam')
  })
})
