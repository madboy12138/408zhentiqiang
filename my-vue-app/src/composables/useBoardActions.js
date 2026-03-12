/**
 * useBoardActions
 * 题板交互动作编排（选题、作答、提交、解析、错题操作）。
 */
export function useBoardActions({
  selectedTag,
  selectedQuestionId,
  selectedQuestion,
  questionModeRef,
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

  function resolveTagById(questionId) {
    return questionStatus[questionKey(questionId)] || '未做'
  }

  function selectQuestionById(id) {
    setQuestionMode('review')
    selectQuestion(id, resolveTagById)
  }

  function navigateQuestionById(id) {
    selectQuestion(id, resolveTagById)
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
    selectedTag.value = tag
    if (!selectedQuestionId.value) return
    setTagFor(selectedQuestionId.value, tag, markWrongCollectionByKey)
  }

  function toggleWrongCollection(questionId) {
    toggleWrongByKey(questionKey(questionId))
  }

  function toggleWrongCollectionByYear(year, questionId) {
    toggleWrongByKey(`${year}-${questionId}`)
  }

  function onSelectOption(optionKey) {
    if (!selectedQuestion.value || selectedQuestion.value.type !== 'choice') return
    setChoiceFor(selectedQuestion.value.id, optionKey)
  }

  function submitAnswer() {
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
