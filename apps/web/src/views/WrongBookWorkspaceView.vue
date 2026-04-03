<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import WrongBookCollectionPanel from '../components/wrong-book/WrongBookCollectionPanel.vue'
import { useWrongBookPageData } from '../composables/pages/useWrongBookPageData'
import { learningSubjectConfig } from '../constants/subjectConfig'
import {
  buildWrongBookLocation,
  buildWrongBookReviewLocation,
  normalizeWrongBookSubject,
  WRONG_BOOK_ALL_SUBJECT
} from '../router/wrongBookRouteContext'

const route = useRoute()
const router = useRouter()

const {
  wrongBookBridge,
  wrongCollectedQuestions
} = useWrongBookPageData()

const subjectTabs = computed(() => {
  const counts = wrongCollectedQuestions.value.reduce((map, question) => {
    const subjectKey = String(question.subject || '').trim()
    map[subjectKey] = (map[subjectKey] || 0) + 1
    return map
  }, {})

  return [
    {
      key: WRONG_BOOK_ALL_SUBJECT,
      label: '全部',
      count: wrongCollectedQuestions.value.length
    },
    ...learningSubjectConfig.map((subject) => ({
      key: subject.key,
      label: subject.name,
      count: Number(counts[subject.key] || 0)
    }))
  ]
})

const activeSubject = computed(() => normalizeWrongBookSubject(route.query.subject))
const activeSubjectLabel = computed(() => {
  const matched = subjectTabs.value.find((tab) => tab.key === activeSubject.value)
  return matched?.label || '全部'
})
const filteredWrongQuestions = computed(() => {
  if (activeSubject.value === WRONG_BOOK_ALL_SUBJECT) return wrongCollectedQuestions.value
  return wrongCollectedQuestions.value.filter((question) => question.subject === activeSubject.value)
})

function handleSubjectChange(subjectKey) {
  router.replace(buildWrongBookLocation(subjectKey))
}

function handleStartReview(questionUid = '') {
  router.push(buildWrongBookReviewLocation({
    subject: activeSubject.value,
    questionUid
  }))
}

async function handleRemoveQuestion(question) {
  await wrongBookBridge.toggleWrongByKey(question)
}
</script>

<template>
  <WrongBookCollectionPanel
    :tabs="subjectTabs"
    :active-subject="activeSubject"
    :active-subject-label="activeSubjectLabel"
    :questions="filteredWrongQuestions"
    :total-wrong-count="wrongCollectedQuestions.length"
    @change-subject="handleSubjectChange"
    @start-review="handleStartReview"
    @open-question="handleStartReview($event.questionUid)"
    @remove-question="handleRemoveQuestion"
  />
</template>
