/**
 * useBoardActions
 * 题板交互动作编排（选题、作答、提交、解析、错题操作）。
 */
export function useBoardActions({
  selectedTag,
  selectedQuestionUid,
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
  setSubjectiveDraftFor,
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

  function resolveTagByQuestion(question) {
    return questionStatus[questionKey(question)] || '未做'
  }

  function selectQuestionById(question) {
    setQuestionMode('review')
    selectQuestion(question, resolveTagByQuestion)
  }

  function navigateQuestionById(question) {
    selectQuestionFromAny(question, (nextQuestion) => {
      selectQuestion(nextQuestion, resolveTagByQuestion)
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
    if (!selectedQuestionUid.value || !selectedQuestion.value) return
    setTagFor(selectedQuestion.value, tag, markWrongCollectionByKey)
  }

  function toggleWrongCollection(question) {
    if (!ensureLoggedIn()) return
    return toggleWrongByKey(question)
  }

  function toggleWrongCollectionByYear(question) {
    if (!ensureLoggedIn()) return
    return toggleWrongByKey(question)
  }

  function onSelectOption(optionKey) {
    if (!selectedQuestion.value || selectedQuestion.value.type !== 'choice') return
    if (!ensureLoggedIn()) return
    setChoiceFor(selectedQuestion.value, optionKey)
  }

  function updateSubjectiveDraft(draftText) {
    if (!selectedQuestion.value || selectedQuestion.value.type !== 'subjective') return
    if (!ensureLoggedIn()) return
    setSubjectiveDraftFor(selectedQuestion.value, draftText)
  }

  function submitAnswer(payload = {}) {
    if (!ensureLoggedIn()) return
    const submitted = submitForQuestion(selectedQuestion.value, markWrongCollectionByKey, payload)
    if (!submitted || !selectedQuestion.value) return
    selectedTag.value = questionStatus[questionKey(selectedQuestion.value)] || selectedTag.value
  }

  function toggleAnalysis() {
    if (!selectedQuestion.value) return
    toggleAnalysisFor(selectedQuestion.value)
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
    updateSubjectiveDraft,
    submitAnswer,
    toggleAnalysis
  }
}
