import { choiceQuestionType } from './choice'
import { blankQuestionType } from './blank'
import { subjectiveQuestionType } from './subjective'
import { resolveQuestionUiType } from '@408zhentiqiang/frontend-shared/domain/question-taxonomy'

// 题型注册表是练习、模考、复盘等场景共享的单一入口，新增题型时优先扩这里。
const registry = {
  choice: choiceQuestionType,
  blank: blankQuestionType,
  subjective: subjectiveQuestionType
}

const unsupportedQuestionType = {
  type: 'unsupported',
  label: '未支持题型',
  guideStatIcon: 'note',
  specialPracticeGroup: 'unsupported',
  answerCardSection: 'subjective',
  answerInputMode: 'unsupported',
  practiceComponent: 'QuestionDrawerSubjectivePanel',
  examComponent: 'ExamSubjectivePanel',
  reviewComponent: 'SubjectiveReviewPanel',
  isAnswered() {
    return false
  },
  serializeSubmission() {
    return {
      selectedOption: '',
      subjectiveAnswer: '',
      isCorrect: null
    }
  },
  validateSubmission() {
    return false
  },
  resolveStatus() {
    return 'unanswered'
  },
  shouldAutoCollectWrong() {
    return false
  },
  buildResultCell(item = {}) {
    return {
      tone: 'subjective-failed',
      label: '未支持题型',
      description: `题型 ${String(item?.questionTypeCode || item?.questionType || item?.type || 'unknown').trim()} 暂未接入`,
      section: 'subjective'
    }
  },
  buildReviewModel() {
    return {
      answerSummaryLabel: '当前状态',
      answerSummaryValue: '未支持题型',
      correctAnswer: '',
      headerChips: [],
      contentSections: [
        {
          key: 'unsupported-question-type',
          title: '说明',
          kind: 'text',
          value: '当前题型 contract 未接入学习端渲染。'
        }
      ]
    }
  }
}

const answerCardSectionOrder = ['objective', 'subjective']
const answerCardSectionLabelMap = {
  objective: '即时判分题',
  subjective: '主观题'
}

function normalizeQuestionType(type) {
  const normalized = String(type || '').trim().toLowerCase()
  return registry[normalized] ? normalized : 'unsupported'
}

export function inferQuestionType(input = {}) {
  const explicitType = normalizeQuestionType(input?.type)
  if (explicitType !== 'unsupported') {
    return explicitType
  }
  return resolveQuestionUiType(input)
}

export function getQuestionTypeDefinition(type) {
  return registry[normalizeQuestionType(type)] || unsupportedQuestionType
}

export function listQuestionTypeDefinitions() {
  return Object.values(registry)
}

export function getQuestionTypeLabel(type) {
  return getQuestionTypeDefinition(type).label
}

export function getQuestionInputMode(type) {
  return getQuestionTypeDefinition(type).answerInputMode || 'unsupported'
}

export function getSpecialPracticeGroup(type) {
  return getQuestionTypeDefinition(type).specialPracticeGroup
}

export function getAnswerCardSection(type) {
  return getQuestionTypeDefinition(type).answerCardSection
}

export function getQuestionPracticeComponent(type) {
  return getQuestionTypeDefinition(type).practiceComponent
}

export function getQuestionExamComponent(type) {
  return getQuestionTypeDefinition(type).examComponent
}

export function getQuestionReviewComponent(type) {
  return getQuestionTypeDefinition(type).reviewComponent
}

export function questionUsesOptionSelection(type) {
  return getQuestionInputMode(type) === 'selection'
}

export function questionUsesTextSubmission(type) {
  return ['text', 'formula'].includes(getQuestionInputMode(type))
}

export function questionUsesFormulaSubmission(type) {
  return getQuestionInputMode(type) === 'formula'
}

export function isChoiceQuestionType(type) {
  return getSpecialPracticeGroup(type) === 'choice'
}

export function isSubjectiveQuestionType(type) {
  return getSpecialPracticeGroup(type) === 'subjective'
}

export function isQuestionAnswered(question, answer = {}) {
  return getQuestionTypeDefinition(question?.type).isAnswered(answer)
}

export function buildPracticeSubmission(question, state = {}) {
  return getQuestionTypeDefinition(question?.type).serializeSubmission(question, state)
}

export function validatePracticeSubmission(question, submission = {}) {
  return Boolean(getQuestionTypeDefinition(question?.type).validateSubmission(submission, question))
}

export function resolveQuestionAnswerStatus(question, answer = {}) {
  return getQuestionTypeDefinition(question?.type).resolveStatus(question, answer)
}

export function shouldAutoCollectWrong(question, submission = {}) {
  return Boolean(getQuestionTypeDefinition(question?.type).shouldAutoCollectWrong(submission, question))
}

export function buildResultCell(item = {}) {
  return getQuestionTypeDefinition(item?.type).buildResultCell(item)
}

export function buildReviewViewModel(item = {}) {
  return getQuestionTypeDefinition(item?.type).buildReviewModel(item)
}

export function buildAnswerCardSections(questions = []) {
  const sectionMap = new Map()

  ;(Array.isArray(questions) ? questions : []).forEach((question) => {
    const definition = getQuestionTypeDefinition(question?.type)
    const sectionKey = definition.answerCardSection
    if (!sectionMap.has(sectionKey)) {
      sectionMap.set(sectionKey, {
        key: sectionKey,
        labels: new Set(),
        questions: []
      })
    }

    const section = sectionMap.get(sectionKey)
    section.labels.add(definition.label)
    section.questions.push(question)
  })

  return answerCardSectionOrder
    .map((sectionKey) => sectionMap.get(sectionKey))
    .filter(Boolean)
    .map((section) => {
      // 同一区块若混入多个子标签，则退回通用标题，避免答题卡文案过碎。
      const labels = Array.from(section.labels)
      return {
        key: section.key,
        title: labels.length === 1 ? labels[0] : answerCardSectionLabelMap[section.key] || labels.join(' / '),
        questions: section.questions
      }
    })
}
