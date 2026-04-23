<script setup>
import { computed } from 'vue'
import PracticeSummaryCard from './PracticeSummaryCard.vue'
import ReviewSummaryCard from './ReviewSummaryCard.vue'

const props = defineProps({
  card: {
    type: Object,
    required: true
  },
  submitAction: {
    type: Function,
    default: null
  },
  startPracticeTask: {
    type: Function,
    default: null
  },
  startReviewTask: {
    type: Function,
    default: null
  }
})

const mode = computed(() => String(props.card?.payload?.mode || 'practice_summary'))
const rendered = computed(() =>
  mode.value === 'review_summary' ? ReviewSummaryCard : PracticeSummaryCard
)
</script>

<template>
  <component
    :is="rendered"
    :card="card"
    :submit-action="submitAction"
    :start-practice-task="startPracticeTask"
    :start-review-task="startReviewTask"
  />
</template>
