import { usePracticeStore } from '../usePracticeStore'
import { getQuestionKey } from '../../utils/questionIdentity'

export function useAppShellPracticeBridge({ selectedYear, isLoggedIn } = {}) {
  const practiceStore = usePracticeStore()

  function questionKey(input) {
    return getQuestionKey(input)
  }

  async function syncQuestionStatusFromServer(options = {}) {
    const syncAllYears = Boolean(options?.allYears)
    // 练习端按年份增量同步，避免每次切换工作区都回放整站作答状态。
    await practiceStore.syncFromServer({
      year: syncAllYears ? undefined : (Number(selectedYear?.value || 0) || undefined)
    })
  }

  function resetQuestionStatus(options = {}) {
    practiceStore.reset(options)
  }

  function selectedOptionFor(input) {
    return practiceStore.selectedOptionFor(input)
  }

  function submittedFor(input) {
    return practiceStore.submittedFor(input)
  }

  function analysisVisibleFor(input) {
    return practiceStore.analysisVisibleFor(input)
  }

  function subjectiveDraftFor(input) {
    return practiceStore.subjectiveDraftFor(input)
  }

  function subjectiveAnswerFor(input) {
    return practiceStore.subjectiveAnswerFor(input)
  }

  function submissionMetaFor(input) {
    return practiceStore.submissionMetaFor(input)
  }

  function setChoiceFor(input, optionKey) {
    practiceStore.setChoiceFor(input, optionKey)
  }

  function setSubjectiveDraftFor(input, draftText) {
    practiceStore.setSubjectiveDraftFor(input, draftText)
  }

  function submitForQuestion(question, onMarkWrong, options = {}) {
    return practiceStore.submitForQuestion(question, onMarkWrong, {
      ...options,
      isLoggedIn: Boolean(isLoggedIn?.value)
    })
  }

  function toggleAnalysisFor(input) {
    practiceStore.toggleAnalysisFor(input)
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
