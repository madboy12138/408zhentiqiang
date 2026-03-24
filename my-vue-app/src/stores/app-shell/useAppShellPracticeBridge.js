import { usePracticeStore } from '../usePracticeStore'
import { getQuestionKey } from '../../utils/questionIdentity'

export function useAppShellPracticeBridge({ selectedYear, isLoggedIn } = {}) {
  const practiceStore = usePracticeStore()

  function fallbackYearFor(input) {
    // 某些题目上下文只给 questionUid 或局部对象，这里统一补足年份以生成稳定题目 key。
    if (input && typeof input === 'object' && Number(input?.year || 0) > 0) {
      return Number(input.year)
    }
    return Number(selectedYear?.value || 0) || null
  }

  function questionKey(input) {
    return getQuestionKey(input, fallbackYearFor(input))
  }

  async function syncQuestionStatusFromServer() {
    // 练习端按年份增量同步，避免每次切换工作区都回放整站作答状态。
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
    // 桥接层把视图上下文补齐后再转交 store，避免每个页面都手动拼 fallbackYear / 登录态。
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
