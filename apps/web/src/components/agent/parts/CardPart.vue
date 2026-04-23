<script setup>
import { computed, ref, watch } from 'vue'
import { resolveCardRenderer } from '../cards/registry'
import CardSkeleton from '../cards/_shared/CardSkeleton.vue'
import CardOpenSurface from '../cards/_shared/CardOpenSurface.vue'
import CardSummaryTile from '../cards/_shared/CardSummaryTile.vue'
import { getCardSummary } from '../cards/_shared/cardSummary'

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

const QUESTION_CARD_TYPES = new Set(['question_card', 'practice_question', 'review_question'])

const renderer = computed(() => resolveCardRenderer(props.part))
const summary = computed(() => getCardSummary(props.part))
const surfaceOpen = ref(false)
const surfaceMode = ref('drawer')

const defaultSurfaceMode = computed(() => {
  const cardType = String(props.part?.card_type || '').trim()
  if (QUESTION_CARD_TYPES.has(cardType)) return 'modal'
  return 'drawer'
})

watch(
  () => props.part?.card_id,
  () => {
    surfaceOpen.value = false
    surfaceMode.value = defaultSurfaceMode.value
  }
)

watch(
  defaultSurfaceMode,
  (mode) => {
    if (!surfaceOpen.value) {
      surfaceMode.value = mode
    }
  },
  { immediate: true }
)

function openSurface() {
  surfaceMode.value = defaultSurfaceMode.value
  surfaceOpen.value = true
}

function closeSurface() {
  surfaceOpen.value = false
  surfaceMode.value = defaultSurfaceMode.value
}
</script>

<template>
  <div class="card-part-shell" :data-open="surfaceOpen">
    <CardSkeleton v-if="part.state === 'pending'" />
    <div v-else-if="!renderer" class="unsupported-card">
      <p>暂不支持的卡片：{{ part.card_type || 'unknown' }}</p>
    </div>
    <template v-else>
      <CardSummaryTile
        :card="part"
        :expanded="surfaceOpen"
        @toggle="openSurface"
      />
      <CardOpenSurface
        v-model:mode="surfaceMode"
        :open="surfaceOpen"
        :default-mode="defaultSurfaceMode"
        :card="part"
        :renderer="renderer"
        :summary="summary"
        :submit-action="submitAction"
        :start-practice-task="startPracticeTask"
        :start-review-task="startReviewTask"
        @close="closeSurface"
      />
    </template>
  </div>
</template>

<style scoped>
.card-part-shell {
  display: grid;
  gap: 0.55rem;
  min-width: 0;
}

.unsupported-card {
  padding: 0.75rem 0.8rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-paper);
  color: var(--agent-ink-3);
  font-size: 0.88rem;
}

.unsupported-card p {
  margin: 0;
}
</style>
