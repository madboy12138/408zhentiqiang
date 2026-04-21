import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, reactive } from 'vue'
import { getSyllabusTreeBySubject } from '../../../../src/data/questionBank/syllabus'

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

const dsTree = getSyllabusTreeBySubject('数据结构')
const cnTree = getSyllabusTreeBySubject('计算机网络')
const dsChapter = dsTree.chapters[0]
const cnChapter = cnTree.chapters[0]
const dsPoint = dsChapter.points[0]
const cnPoint = cnChapter.points[0]

const questions = [
  {
    key: '2024-1',
    questionUid: '2024-1',
    id: 1,
    year: 2024,
    subject: 'cn',
    pointIds: [cnPoint.id],
    type: 'choice'
  },
  {
    key: '2024-2',
    questionUid: '2024-2',
    id: 2,
    year: 2024,
    subject: 'ds',
    pointIds: [dsPoint.id],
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
      chapter: cnChapter.id,
      point: cnPoint.id,
      mode: 'practice'
    })

    expect(mounted.exposed.currentSubject.value).toBe('cn')
    expect(mounted.exposed.selectedChapterId.value).toBe(cnChapter.id)
    expect(mounted.exposed.selectedPointId.value).toBe(cnPoint.id)
    expect(mounted.exposed.contentMode.value).toBe('practice')
    expect(mounted.exposed.expandedChapterMap.value[cnChapter.id]).toBe(true)
    expect(routerReplaceMock).not.toHaveBeenCalled()

    routeState.current.query = {
      exam: '408',
      section: 'ds',
      chapter: dsChapter.id,
      point: dsPoint.id,
      mode: 'guide'
    }
    await flushRouteSync()

    expect(mounted.exposed.currentSubject.value).toBe('ds')
    expect(mounted.exposed.selectedChapterId.value).toBe(dsChapter.id)
    expect(mounted.exposed.selectedPointId.value).toBe(dsPoint.id)
    expect(mounted.exposed.contentMode.value).toBe('guide')
    expect(mounted.exposed.expandedChapterMap.value[dsChapter.id]).toBe(true)

    mounted.unmount()
  })

  it('canonicalizes invalid chapter and clears the point query', async () => {
    const mounted = await mountSpecialPracticePage({
      exam: '408',
      section: 'cn',
      chapter: 'missing',
      point: cnPoint.id,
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
    mounted.exposed.choosePoint(cnChapter.id, cnPoint.id)
    await flushRouteSync()
    mounted.exposed.showPractice()
    await flushRouteSync()

    expect(routerReplaceMock).toHaveBeenLastCalledWith({
      path: '/practice',
      query: {
        exam: '408',
        section: 'cn',
        chapter: cnChapter.id,
        point: cnPoint.id,
        mode: 'practice'
      }
    })

    mounted.unmount()
  })

  it('resolves a note hit pointId across subjects and updates the route selection', async () => {
    const mounted = await mountSpecialPracticePage({
      exam: '408',
      section: 'cn',
      chapter: cnChapter.id,
      point: cnPoint.id,
      mode: 'practice'
    })
    routerReplaceMock.mockClear()

    const matched = mounted.exposed.choosePointByPointId(dsPoint.id)
    await flushRouteSync()

    expect(matched).toBe(true)
    expect(mounted.exposed.currentSubject.value).toBe('ds')
    expect(mounted.exposed.selectedChapterId.value).toBe(dsChapter.id)
    expect(mounted.exposed.selectedPointId.value).toBe(dsPoint.id)
    expect(mounted.exposed.contentMode.value).toBe('practice')
    expect(routerReplaceMock).toHaveBeenLastCalledWith({
      path: '/practice',
      query: {
        exam: '408',
        chapter: dsChapter.id,
        point: dsPoint.id,
        mode: 'practice'
      }
    })

    mounted.unmount()
  })

  it('does not reopen a manually collapsed selected chapter during delayed route sync', async () => {
    const mounted = await mountSpecialPracticePage({ exam: '408' })

    mounted.exposed.handleChapterClick(dsChapter.id)
    expect(mounted.exposed.expandedChapterMap.value[dsChapter.id]).toBe(true)

    mounted.exposed.handleChapterClick(dsChapter.id)
    expect(mounted.exposed.expandedChapterMap.value[dsChapter.id]).toBe(false)

    routeState.current.query = {
      exam: '408',
      section: 'ds',
      chapter: dsChapter.id,
      mode: 'guide'
    }
    await flushRouteSync()

    expect(mounted.exposed.expandedChapterMap.value[dsChapter.id]).toBe(false)

    mounted.unmount()
  })
})
