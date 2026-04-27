<script setup>
import { computed, ref, watch } from 'vue'
import { resolveCardRenderer } from '../cards/registry'
import CardSkeleton from '../cards/_shared/CardSkeleton.vue'
import CardOpenSurface from '../cards/_shared/CardOpenSurface.vue'
import CardSummaryTile from '../cards/_shared/CardSummaryTile.vue'
import { getCardSummary } from '../cards/_shared/cardSummary'
import { useSurfaceMode } from '../../../composables/agent/useSurfaceMode'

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
  },
  workspaceExpandable: {
    type: Boolean,
    default: false
  },
  workspaceActiveCardId: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['open-workspace-card'])

const renderer = computed(() => resolveCardRenderer(props.part))
const summary = computed(() => getCardSummary(props.part))
const focusHint = computed(() => {
  return String(props.part?.card_type || '') === 'plan_adjustment_card' && props.part?.focus_hint === true
})
const isWorkspaceActive = computed(() => {
  return props.workspaceExpandable && String(props.workspaceActiveCardId || '') === String(props.part?.card_id || '')
})
const surfaceOpen = ref(false)
const {
  defaultMode: defaultSurfaceMode,
  effectiveMode: surfaceMode,
  resetMode: resetSurfaceMode,
  setMode: setSurfaceMode
} = useSurfaceMode(computed(() => props.part))

watch(
  () => [props.part?.card_id, focusHint.value],
  () => {
    surfaceOpen.value = focusHint.value
    resetSurfaceMode()
  },
  { immediate: true }
)

function openSurface() {
  if (props.workspaceExpandable) {
    emit('open-workspace-card', props.part)
    return
  }
  resetSurfaceMode()
  surfaceOpen.value = true
}

function closeSurface() {
  surfaceOpen.value = false
  resetSurfaceMode()
}
</script>

<template>
  <div
    class="card-part-shell"
    :data-open="surfaceOpen || isWorkspaceActive"
    :data-focus-hint="focusHint"
  >
    <CardSkeleton v-if="part.state === 'pending'" />
    <div v-else-if="!renderer" class="unsupported-card">
      <p>暂不支持的卡片：{{ part.card_type || 'unknown' }}</p>
    </div>
    <template v-else>
      <CardSummaryTile
        :card="part"
        :expanded="surfaceOpen || isWorkspaceActive"
        :focus-hint="focusHint"
        @toggle="openSurface"
      />
      <CardOpenSurface
        :mode="surfaceMode"
        :open="surfaceOpen"
        :default-mode="defaultSurfaceMode"
        :card="part"
        :renderer="renderer"
        :summary="summary"
        :submit-action="submitAction"
        :start-practice-task="startPracticeTask"
        :start-review-task="startReviewTask"
        @update:mode="setSurfaceMode"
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

.card-part-shell[data-focus-hint='true'] {
  border-radius: var(--agent-radius-md);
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
