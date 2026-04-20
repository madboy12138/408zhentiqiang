import { reactive } from 'vue'
import { useCurrentExamIdentity } from '../../../src/composables/useCurrentExamIdentity'

describe('useCurrentExamIdentity', () => {
  it.each([
    ['408', '408 计科'],
    ['396', '396 经综'],
    ['333', '333 教综'],
    ['199', '199 管综'],
    ['301', '301 数一'],
    ['302', '302 数二'],
    ['303', '303 数三']
  ])('resolves title and brand for exam %s', (examCode, expectedTitle) => {
    const route = reactive({
      query: {
        exam: examCode
      }
    })

    const { currentExamTitle, currentExamBrandTitle } = useCurrentExamIdentity(route)

    expect(currentExamTitle.value).toBe(expectedTitle)
    expect(currentExamBrandTitle.value).toBe(`${expectedTitle}真题墙`)
  })

  it('falls back to the default brand when the route has no valid examCode', () => {
    const route = reactive({
      query: {
        exam: 'unknown'
      }
    })

    const { currentExamTitle, currentExamBrandTitle } = useCurrentExamIdentity(route)

    expect(currentExamTitle.value).toBe('')
    expect(currentExamBrandTitle.value).toBe('zhentiqiang')

    route.query = {}
    expect(currentExamTitle.value).toBe('')
    expect(currentExamBrandTitle.value).toBe('zhentiqiang')
  })
})
