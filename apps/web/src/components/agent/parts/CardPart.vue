<script setup>
import { computed, ref } from 'vue'
import { resolveCardRenderer } from '../cards/registry'
import CardSkeleton from '../cards/_shared/CardSkeleton.vue'
import CardSummaryTile from '../cards/_shared/CardSummaryTile.vue'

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
const expanded = ref(false)

function toggleExpanded() {
  expanded.value = !expanded.value
}
</script>

<template>
  <div class="card-part-shell" :data-expanded="expanded">
    <CardSkeleton v-if="part.state === 'pending'" />
    <div v-else-if="!renderer" class="unsupported-card">
      <p>暂不支持的卡片：{{ part.card_type || 'unknown' }}</p>
    </div>
    <template v-else>
      <CardSummaryTile
        :card="part"
        :expanded="expanded"
        @toggle="toggleExpanded"
      />
      <div v-show="expanded" class="card-expand-frame">
        <header class="card-expand-bar">
          <button type="button" class="card-expand-close" @click="toggleExpanded">
            ✕ 收起
          </button>
        </header>
        <component
          :is="renderer"
          :card="part"
          :submit-action="submitAction"
          :start-practice-task="startPracticeTask"
          :start-review-task="startReviewTask"
        />
      </div>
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

.card-expand-frame {
  display: grid;
  gap: 0.55rem;
  padding: 0.6rem 0.7rem 0.75rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-lg);
  background: #fffdf8;
  box-shadow: var(--agent-shadow-card);
}

.card-expand-bar {
  display: flex;
  justify-content: flex-end;
}

.card-expand-close {
  min-height: 1.9rem;
  padding: 0 0.65rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-white);
  color: var(--agent-ink);
  font-size: 0.78rem;
  font-weight: 800;
  cursor: pointer;
}

.card-expand-close:hover {
  border-color: var(--agent-ink);
}
</style>
