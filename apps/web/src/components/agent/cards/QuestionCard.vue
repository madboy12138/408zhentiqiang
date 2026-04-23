<script setup>
import { computed } from 'vue'
import PracticeQuestionCard from './PracticeQuestionCard.vue'
import ReviewQuestionCard from './ReviewQuestionCard.vue'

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

const context = computed(() => String(props.card?.payload?.context || 'practice'))
const rendered = computed(() => (context.value === 'review' ? ReviewQuestionCard : PracticeQuestionCard))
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
