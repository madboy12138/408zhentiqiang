import { choiceQuestionType } from './choice'
import { subjectiveQuestionType } from './subjective'

// 题型注册表是练习、模考、复盘等场景共享的单一入口，新增题型时优先扩这里。
const registry = {
  choice: choiceQuestionType,
  subjective: subjectiveQuestionType
}

const answerCardSectionOrder = ['objective', 'subjective']
const answerCardSectionLabelMap = {
  objective: '客观题',
  subjective: '主观题'
}

function normalizeQuestionType(type) {
  const normalized = String(type || '').trim().toLowerCase()
  return registry[normalized] ? normalized : 'choice'
}

export function inferQuestionType(input = {}) {
  const answerType = String(input?.answerType || '').trim().toLowerCase()
  if (answerType === 'structured_text') {
    return 'subjective'
  }
  if (answerType === 'single_choice' || answerType === 'multiple_choice') {
    return 'choice'
  }

  const explicitType = String(input?.type || '').trim().toLowerCase()
  if (registry[explicitType]) {
    return explicitType
  }
  return String(input?.subjectiveAnswer || '').trim() ? 'subjective' : 'choice'
}

export function getQuestionTypeDefinition(type) {
  return registry[normalizeQuestionType(type)]
}

export function listQuestionTypeDefinitions() {
  return Object.values(registry)
}

export function getQuestionTypeLabel(type) {
  return getQuestionTypeDefinition(type).label
}

export function getQuestionInputMode(type) {
  return getQuestionTypeDefinition(type).answerInputMode || 'selection'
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
  return getQuestionInputMode(type) === 'text'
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
