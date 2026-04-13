import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, reactive } from 'vue'

const routeState = vi.hoisted(() => ({
  current: null
}))
const routerReplaceMock = vi.hoisted(() => vi.fn())
const knowledgeGuideStoreMock = vi.hoisted(() => ({
  ensureGuide: vi.fn().mockResolvedValue(null),
  getGuideState: vi.fn(() => ({
    guide: null,
    resolvedKind: 'empty',
    hasExactMatch: false,
    requestState: 'idle',
    errorText: ''
  }))
}))

vi.mock('vue-router', () => ({
  useRoute: () => routeState.current,
  useRouter: () => ({
    replace: routerReplaceMock
  })
}))

vi.mock('../../../../src/stores/useKnowledgeGuideStore.js', () => ({
  useKnowledgeGuideStore: () => knowledgeGuideStoreMock
}))

const subjectConfig = [
  { key: 'ds', name: '数据结构', icon: 'D', tone: 'ds' },
  { key: 'cn', name: '计算机网络', icon: 'N', tone: 'cn' }
]

const questions = [
  {
    key: '2024-1',
    questionUid: '2024-1',
    id: 1,
    year: 2024,
    subject: 'cn',
    pointIds: ['CN-3-2'],
    type: 'choice'
  },
  {
    key: '2024-2',
    questionUid: '2024-2',
    id: 2,
    year: 2024,
    subject: 'ds',
    pointIds: ['DS-4-2'],
    type: 'choice'
  }
]

async function flushRouteSync() {
  await Promise.resolve()
  await nextTick()
  await Promise.resolve()
  await nextTick()
}

async function mountSpecialPracticePage(query = {}) {
  routeState.current = reactive({
    name: 'practice',
    path: '/practice',
    query
  })

  const { useSpecialPracticePage } = await import('../../../../src/composables/pages/useSpecialPracticePage.js')
  const el = document.createElement('div')
  document.body.appendChild(el)

  let exposed
  const app = createApp({
    setup() {
      exposed = useSpecialPracticePage(
        {
          subjectConfig,
          questions
        },
        vi.fn()
      )
      return () => null
    }
  })

  app.mount(el)
  await flushRouteSync()

  return {
    exposed,
    unmount() {
      app.unmount()
      el.remove()
    }
  }
}

describe('useSpecialPracticePage route sync', () => {
  beforeEach(() => {
    routerReplaceMock.mockReset()
    knowledgeGuideStoreMock.ensureGuide.mockClear()
    knowledgeGuideStoreMock.getGuideState.mockClear()
  })

  afterEach(() => {
    document.body.innerHTML = ''
    vi.resetModules()
  })

  it('hydrates full practice selection from the route and follows external route changes', async () => {
    const mounted = await mountSpecialPracticePage({
      exam: '408',
      section: 'cn',
      chapter: 'cn-chapter-3',
      point: 'CN-3-2',
      mode: 'practice'
    })

    expect(mounted.exposed.currentSubject.value).toBe('cn')
    expect(mounted.exposed.selectedChapterId.value).toBe('cn-chapter-3')
    expect(mounted.exposed.selectedPointId.value).toBe('CN-3-2')
    expect(mounted.exposed.contentMode.value).toBe('practice')
    expect(mounted.exposed.expandedChapterMap.value['cn-chapter-3']).toBe(true)
    expect(routerReplaceMock).not.toHaveBeenCalled()

    routeState.current.query = {
      exam: '408',
      section: 'ds',
      chapter: 'ds-chapter-4',
      point: 'DS-4-2',
      mode: 'guide'
    }
    await flushRouteSync()

    expect(mounted.exposed.currentSubject.value).toBe('ds')
    expect(mounted.exposed.selectedChapterId.value).toBe('ds-chapter-4')
    expect(mounted.exposed.selectedPointId.value).toBe('DS-4-2')
    expect(mounted.exposed.contentMode.value).toBe('guide')
    expect(mounted.exposed.expandedChapterMap.value['ds-chapter-4']).toBe(true)

    mounted.unmount()
  })

  it('canonicalizes invalid chapter and clears the point query', async () => {
    const mounted = await mountSpecialPracticePage({
      exam: '408',
      section: 'cn',
      chapter: 'missing',
      point: 'CN-3-2',
      mode: 'practice'
    })

    expect(mounted.exposed.currentSubject.value).toBe('cn')
    expect(mounted.exposed.selectedChapterId.value).toBe('all')
    expect(mounted.exposed.selectedPointId.value).toBe('all')
    expect(mounted.exposed.contentMode.value).toBe('practice')
    expect(mounted.exposed.expandedChapterMap.value.missing).toBeUndefined()
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/practice',
      query: {
        exam: '408',
        section: 'cn',
        mode: 'practice'
      }
    })

    mounted.unmount()
  })

  it('writes UI selection changes back through router.replace', async () => {
    const mounted = await mountSpecialPracticePage({ exam: '408' })
    routerReplaceMock.mockClear()

    mounted.exposed.pickSubject('cn')
    await flushRouteSync()
    mounted.exposed.choosePoint('cn-chapter-3', 'CN-3-2')
    await flushRouteSync()
    mounted.exposed.showPractice()
    await flushRouteSync()

    expect(routerReplaceMock).toHaveBeenLastCalledWith({
      path: '/practice',
      query: {
        exam: '408',
        section: 'cn',
        chapter: 'cn-chapter-3',
        point: 'CN-3-2',
        mode: 'practice'
      }
    })

    mounted.unmount()
  })

  it('does not reopen a manually collapsed selected chapter during delayed route sync', async () => {
    const mounted = await mountSpecialPracticePage({ exam: '408' })

    mounted.exposed.handleChapterClick('ds-chapter-4')
    expect(mounted.exposed.expandedChapterMap.value['ds-chapter-4']).toBe(true)

    mounted.exposed.handleChapterClick('ds-chapter-4')
    expect(mounted.exposed.expandedChapterMap.value['ds-chapter-4']).toBe(false)

    routeState.current.query = {
      exam: '408',
      section: 'ds',
      chapter: 'ds-chapter-4',
      mode: 'guide'
    }
    await flushRouteSync()

    expect(mounted.exposed.expandedChapterMap.value['ds-chapter-4']).toBe(false)

    mounted.unmount()
  })
})
