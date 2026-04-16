function normalizeComparableText(value) {
  return String(value || '').replace(/\s+/g, '').trim()
}

export function getVisibleSubQuestions(subQuestions = [], stemText = '') {
  const normalizedStem = normalizeComparableText(stemText)

  return subQuestions
    .map((item, index) => ({
      id: item?.id ?? index + 1,
      stem: String(item?.stem || '').trim()
    }))
    .filter((item) => {
      if (!item.stem) {
        return false
      }

      const normalizedSubQuestionStem = normalizeComparableText(item.stem)
      if (!normalizedSubQuestionStem) {
        return false
      }

      return !normalizedStem || !normalizedStem.includes(normalizedSubQuestionStem)
    })
}
