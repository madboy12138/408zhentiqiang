import { usePracticeStore } from '../usePracticeStore'
import { getQuestionKey } from '../../utils/questionIdentity'

export function useAppShellPracticeBridge({ selectedYear, examCode, isLoggedIn } = {}) {
  const practiceStore = usePracticeStore()

  function questionKey(input) {
    return getQuestionKey(input)
  }

  async function syncQuestionStatusFromServer(options = {}) {
    const syncAllYears = Boolean(options?.allYears)
    // 练习端按年份增量同步，避免每次切换工作区都回放整站作答状态。
    await practiceStore.syncFromServer({
      examCode: String(examCode?.value || ''),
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
    return practiceStore.subjectiveDraftFor(input, String(examCode?.value || ''))
  }

  function subjectiveAnswerFor(input) {
    return practiceStore.subjectiveAnswerFor(input)
  }

  function submissionMetaFor(input) {
    return practiceStore.submissionMetaFor(input)
  }

  function submissionSyncStateFor(input) {
    return practiceStore.submissionSyncStateFor(input)
  }

  function submissionSyncErrorFor(input) {
    return practiceStore.submissionSyncErrorFor(input)
  }

  function setChoiceFor(input, optionKey) {
    practiceStore.setChoiceFor(input, optionKey)
  }

  function setSubjectiveDraftFor(input, draftText) {
    practiceStore.setSubjectiveDraftFor(input, draftText, String(examCode?.value || ''))
  }

  function submitForQuestion(question, onMarkWrong, options = {}) {
    return practiceStore.submitForQuestion(question, onMarkWrong, {
      ...options,
      examCode: String(examCode?.value || ''),
      isLoggedIn: Boolean(isLoggedIn?.value)
    })
  }

  function retrySubmissionForQuestion(question) {
    return practiceStore.retrySubmissionForQuestion(question)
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
    submissionSyncStateByKey: practiceStore.submissionSyncStateByKey,
    submissionSyncErrorByKey: practiceStore.submissionSyncErrorByKey,
    questionKey,
    selectedOptionFor,
    submittedFor,
    analysisVisibleFor,
    subjectiveDraftFor,
    subjectiveAnswerFor,
    submissionMetaFor,
    submissionSyncStateFor,
    submissionSyncErrorFor,
    setChoiceFor,
    setSubjectiveDraftFor,
    submitForQuestion,
    retrySubmissionForQuestion,
    toggleAnalysisFor,
    syncQuestionStatusFromServer,
    resetQuestionStatus
  }
}
