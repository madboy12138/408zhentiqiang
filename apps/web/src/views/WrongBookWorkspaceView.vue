<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import WrongBookCollectionPanel from '../components/wrong-book/WrongBookCollectionPanel.vue'
import { useWrongBookPageData } from '../composables/pages/useWrongBookPageData'
import { getLearningSectionConfig } from '../constants/subjectConfig'
import { normalizeExamCode } from '../router/examRouteContext'
import { useCurrentExamWorkspaceVisual } from '../composables/useCurrentExamWorkspaceVisual'
import {
  buildWrongBookLocation,
  buildWrongBookReviewLocation,
  normalizeWrongBookSubject,
  WRONG_BOOK_ALL_SUBJECT
} from '../router/wrongBookRouteContext'

const route = useRoute()
const router = useRouter()
const { currentExamAccentStyle } = useCurrentExamWorkspaceVisual(route)
const selectedExamCode = computed(() => normalizeExamCode(route.query?.exam))
const sectionConfig = computed(() => getLearningSectionConfig(selectedExamCode.value))

const {
  wrongBookBridge,
  wrongCollectedQuestions
} = useWrongBookPageData(selectedExamCode)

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
    ...sectionConfig.value.map((subject) => ({
      key: subject.key,
      label: subject.name,
      count: Number(counts[subject.key] || 0)
    }))
  ]
})

const activeSubject = computed(() => normalizeWrongBookSubject(route.query.section, selectedExamCode.value))
const activeSubjectLabel = computed(() => {
  const matched = subjectTabs.value.find((tab) => tab.key === activeSubject.value)
  return matched?.label || '全部'
})
const filteredWrongQuestions = computed(() => {
  if (activeSubject.value === WRONG_BOOK_ALL_SUBJECT) return wrongCollectedQuestions.value
  return wrongCollectedQuestions.value.filter((question) => question.subject === activeSubject.value)
})

function handleSubjectChange(subjectKey) {
  router.replace(buildWrongBookLocation({ examCode: selectedExamCode.value, section: subjectKey }))
}

function handleStartReview(questionUid = '') {
  router.push(buildWrongBookReviewLocation({
    examCode: selectedExamCode.value,
    section: activeSubject.value,
    questionUid
  }))
}

async function handleRemoveQuestion(question) {
  await wrongBookBridge.toggleWrongByKey(question)
}
</script>

<template>
  <section class="wrong-book-workspace-view" :style="currentExamAccentStyle">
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
  </section>
</template>

<style scoped>
.wrong-book-workspace-view {
  width: min(1200px, 100%);
  margin: 0 auto;
  display: grid;
  gap: 24px;
  padding: 40px clamp(20px, 4vw, 40px) 40px;
  background: var(--learn-page-bg, #ffffff);
  background-image: 
    radial-gradient(circle at top right, rgba(96, 165, 250, 0.08), transparent 45%),
    radial-gradient(circle at bottom left, rgba(59, 130, 246, 0.05), transparent 40%);
  min-height: calc(100vh - 7.5rem);
  align-items: start;
}

@media (max-width: 920px) {
  .wrong-book-workspace-view {
    padding-top: 32px;
  }
}

@media (max-width: 720px) {
  .wrong-book-workspace-view {
    padding-inline: 16px;
  }
}
</style>
