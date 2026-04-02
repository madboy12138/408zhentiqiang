/**
 * useBoardActions
 * 题板交互动作编排（选题、作答、提交、解析、错题操作）。
 */
import { questionUsesOptionSelection, questionUsesTextSubmission } from '../question-types/registry'

export function useBoardActions({
  selectedTag,
  selectedQuestionUid,
  selectedQuestion,
  questionModeRef,
  drawerSourceWorkspaceRef,
  isLoggedInRef,
  onRequireLogin,
  questionStatus,
  questionKey,
  selectQuestion,
  selectQuestionFromAny,
  selectWrongQuestion,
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
    return questionStatus[questionKey(question)] || 'unanswered'
  }

  function selectQuestionById(question, options = {}) {
    const { sourceWorkspace = 'practice', mode = 'review', syncSelectedYear = false } = options
    setQuestionMode(mode)
    selectQuestion(question, resolveTagByQuestion, {
      sourceWorkspace,
      syncSelectedYear
    })
  }

  function navigateQuestionById(question, options = {}) {
    if (!question || typeof question !== 'object') return

    const sourceWorkspace = options.sourceWorkspace || question.sourceWorkspace || drawerSourceWorkspaceRef?.value || 'practice'
    const mode = options.mode || question.mode || questionModeRef.value || 'review'
    const syncSelectedYear = options.syncSelectedYear ?? sourceWorkspace === 'practice'

    setQuestionMode(mode)
    selectQuestionFromAny(
      question,
      (nextQuestion, nextOptions = {}) => {
        selectQuestion(nextQuestion, resolveTagByQuestion, {
          sourceWorkspace: nextOptions.sourceWorkspace || sourceWorkspace
        })
      },
      {
        sourceWorkspace,
        syncSelectedYear
      }
    )
  }

  function selectQuestionFromPayload(payload) {
    if (typeof payload === 'number') {
      selectQuestionById(payload)
      return
    }
    const sourceWorkspace = payload?.sourceWorkspace === 'wrongBook' ? 'wrongBook' : 'practice'
    const mode = payload?.mode === 'practice' ? 'practice' : 'review'
    navigateQuestionById(payload, {
      sourceWorkspace,
      mode,
      syncSelectedYear: sourceWorkspace === 'practice'
    })
  }

  function selectWrongQuestionItem(question) {
    selectWrongQuestion(question, navigateQuestionById, {
      sourceWorkspace: 'wrongBook',
      mode: 'practice',
      syncSelectedYear: false
    })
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
    if (!selectedQuestion.value || !questionUsesOptionSelection(selectedQuestion.value.type)) return
    if (!ensureLoggedIn()) return
    setChoiceFor(selectedQuestion.value, optionKey)
  }

  function updateSubjectiveDraft(draftText) {
    if (!selectedQuestion.value || !questionUsesTextSubmission(selectedQuestion.value.type)) return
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
    toggleWrongCollection,
    toggleWrongCollectionByYear,
    onSelectOption,
    updateSubjectiveDraft,
    submitAnswer,
    toggleAnalysis
  }
}
