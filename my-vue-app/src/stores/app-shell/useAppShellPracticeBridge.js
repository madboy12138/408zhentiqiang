import { usePracticeStore } from '../usePracticeStore'
import { getQuestionKey } from '../../utils/questionIdentity'

export function useAppShellPracticeBridge({ selectedYear, isLoggedIn } = {}) {
  const practiceStore = usePracticeStore()

  function fallbackYearFor(input) {
    if (input && typeof input === 'object' && Number(input?.year || 0) > 0) {
      return Number(input.year)
    }
    return Number(selectedYear?.value || 0) || null
  }

  function questionKey(input) {
    return getQuestionKey(input, fallbackYearFor(input))
  }

  async function syncQuestionStatusFromServer() {
    await practiceStore.syncFromServer({
      year: Number(selectedYear?.value || 0) || undefined
    })
  }

  function resetQuestionStatus(options = {}) {
    practiceStore.reset(options)
  }

  function selectedOptionFor(input) {
    return practiceStore.selectedOptionFor(input, fallbackYearFor(input))
  }

  function submittedFor(input) {
    return practiceStore.submittedFor(input, fallbackYearFor(input))
  }

  function analysisVisibleFor(input) {
    return practiceStore.analysisVisibleFor(input, fallbackYearFor(input))
  }

  function subjectiveDraftFor(input) {
    return practiceStore.subjectiveDraftFor(input, fallbackYearFor(input))
  }

  function subjectiveAnswerFor(input) {
    return practiceStore.subjectiveAnswerFor(input, fallbackYearFor(input))
  }

  function submissionMetaFor(input) {
    return practiceStore.submissionMetaFor(input, fallbackYearFor(input))
  }

  function setChoiceFor(input, optionKey) {
    practiceStore.setChoiceFor(input, optionKey, fallbackYearFor(input))
  }

  function setSubjectiveDraftFor(input, draftText) {
    practiceStore.setSubjectiveDraftFor(input, draftText, fallbackYearFor(input))
  }

  function submitForQuestion(question, onMarkWrong, options = {}) {
    return practiceStore.submitForQuestion(question, onMarkWrong, {
      ...options,
      fallbackYear: fallbackYearFor(question),
      isLoggedIn: Boolean(isLoggedIn?.value)
    })
  }

  function toggleAnalysisFor(input) {
    practiceStore.toggleAnalysisFor(input, fallbackYearFor(input))
  }

  return {
    questionStatus: practiceStore.questionStatus,
    choiceAnswers: practiceStore.choiceAnswers,
    submittedMap: practiceStore.submittedMap,
    analysisVisibleMap: practiceStore.analysisVisibleMap,
    subjectiveDraftMap: practiceStore.subjectiveDraftMap,
    subjectiveAnswerMap: practiceStore.subjectiveAnswerMap,
    submissionMetaMap: practiceStore.submissionMetaMap,
    questionKey,
    selectedOptionFor,
    submittedFor,
    analysisVisibleFor,
    subjectiveDraftFor,
    subjectiveAnswerFor,
    submissionMetaFor,
    setChoiceFor,
    setSubjectiveDraftFor,
    submitForQuestion,
    toggleAnalysisFor,
    syncQuestionStatusFromServer,
    resetQuestionStatus
  }
}
