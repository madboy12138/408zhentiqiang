/**
 * useBoardActions
 * 题板交互动作编排（选题、作答、提交、解析、错题操作）。
 */
export function useBoardActions({
  selectedTag,
  selectedQuestionId,
  selectedQuestion,
  questionModeRef,
  isLoggedInRef,
  onRequireLogin,
  questionStatus,
  questionKey,
  selectQuestion,
  selectQuestionFromAny,
  selectWrongQuestion,
  setTagFor,
  markWrongCollectionByKey,
  toggleWrongByKey,
  setChoiceFor,
  submitForQuestion,
  toggleAnalysisFor
}) {
  function setQuestionMode(mode) {
    questionModeRef.value = mode === 'practice' ? 'practice' : 'review'
  }

  function ensureLoggedIn() {
    if (!isLoggedInRef) return true
    if (isLoggedInRef.value) return true
    onRequireLogin?.()
    return false
  }

  function resolveTagById(questionId) {
    return questionStatus[questionKey(questionId)] || '未做'
  }

  function selectQuestionById(id) {
    setQuestionMode('review')
    selectQuestion(id, resolveTagById)
  }

  function navigateQuestionById(id) {
    if (typeof id === 'number') {
      selectQuestion(id, resolveTagById)
      return
    }
    selectQuestionFromAny(id, (nextId) => {
      selectQuestion(nextId, resolveTagById)
    })
  }

  function selectQuestionFromPayload(payload) {
    if (typeof payload === 'number') {
      selectQuestionById(payload)
      return
    }
    setQuestionMode(payload?.mode === 'practice' ? 'practice' : 'review')
    selectQuestionFromAny(payload, navigateQuestionById)
  }

  function selectWrongQuestionItem(question) {
    setQuestionMode('practice')
    selectWrongQuestion(question, navigateQuestionById)
  }

  function applyTag(tag) {
    if (!ensureLoggedIn()) return
    selectedTag.value = tag
    if (!selectedQuestionId.value) return
    setTagFor(selectedQuestionId.value, tag, markWrongCollectionByKey)
  }

  function toggleWrongCollection(questionId) {
    if (!ensureLoggedIn()) return
    toggleWrongByKey(questionKey(questionId))
  }

  function toggleWrongCollectionByYear(year, questionId) {
    if (!ensureLoggedIn()) return
    toggleWrongByKey(`${year}-${questionId}`)
  }

  function onSelectOption(optionKey) {
    if (!selectedQuestion.value || selectedQuestion.value.type !== 'choice') return
    if (!ensureLoggedIn()) return
    setChoiceFor(selectedQuestion.value.id, optionKey)
  }

  function submitAnswer() {
    if (!ensureLoggedIn()) return
    const submitted = submitForQuestion(selectedQuestion.value, markWrongCollectionByKey)
    if (!submitted || !selectedQuestion.value) return
    selectedTag.value = questionStatus[questionKey(selectedQuestion.value.id)] || selectedTag.value
  }

  function toggleAnalysis() {
    if (!selectedQuestion.value) return
    toggleAnalysisFor(selectedQuestion.value.id)
  }

  return {
    selectQuestionById,
    navigateQuestionById,
    selectQuestionFromPayload,
    selectWrongQuestionItem,
    applyTag,
    toggleWrongCollection,
    toggleWrongCollectionByYear,
    onSelectOption,
    submitAnswer,
    toggleAnalysis
  }
}
