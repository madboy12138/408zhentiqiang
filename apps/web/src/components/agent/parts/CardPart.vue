<script setup>
import { computed } from 'vue'
import { resolveCardRenderer } from '../cards/registry'
import CardSkeleton from '../cards/_shared/CardSkeleton.vue'

const props = defineProps({
  part: {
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

const renderer = computed(() => resolveCardRenderer(props.part))
</script>

<template>
  <component
    :is="renderer"
    v-if="renderer"
    :card="part"
    :submit-action="submitAction"
    :start-practice-task="startPracticeTask"
    :start-review-task="startReviewTask"
  />
  <CardSkeleton v-else-if="part.state === 'pending'" />
  <div v-else class="unsupported-card">
    <p>暂不支持的卡片：{{ part.card_type || 'unknown' }}</p>
  </div>
</template>

<style scoped>
.unsupported-card {
  padding: 0.75rem 0.8rem;
  border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 8px;
  background: #f8fafc;
  color: #475569;
  font-size: 0.88rem;
}

.unsupported-card p {
  margin: 0;
}
</style>
