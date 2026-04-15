<script setup>
defineProps({
  orderText: {
    type: String,
    default: ''
  },
  orderClass: {
    type: [String, Array, Object],
    default: ''
  },
  title: {
    type: String,
    default: ''
  },
  asideText: {
    type: String,
    default: ''
  },
  asideClass: {
    type: [String, Array, Object],
    default: ''
  },
  metaClass: {
    type: [String, Array, Object],
    default: ''
  },
  chips: {
    type: Array,
    default: () => []
  }
})
</script>

<template>
  <div class="review-workspace-header">
    <div class="review-workspace-header-main">
      <span v-if="orderText" class="review-workspace-order" :class="orderClass">{{ orderText }}</span>
      <h3>{{ title }}</h3>
      <div v-if="chips.length" class="review-workspace-meta" :class="metaClass">
        <span
          v-for="chip in chips"
          :key="chip.key || chip.text"
          class="review-workspace-chip"
          :class="[chip.tone || '', chip.className || '']"
        >
          {{ chip.text }}
        </span>
      </div>
    </div>

    <div v-if="$slots.aside || asideText" class="review-workspace-header-aside" :class="asideClass">
      <slot name="aside">{{ asideText }}</slot>
    </div>
  </div>
</template>

<style scoped>
.review-workspace-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
}

.review-workspace-header-main {
  display: grid;
  gap: 0.5rem;
  min-width: 0;
}

.review-workspace-order {
  display: inline-flex;
  justify-self: start;
  align-items: center;
  padding: 0.28rem 0.58rem;
  border-radius: 6px;
  border: 1px solid color-mix(in srgb, var(--card-accent, #3b82f6) 18%, #dbeafe 82%);
  background: color-mix(in srgb, var(--card-accent, #3b82f6) 8%, #ffffff 92%);
  color: var(--card-accent-strong, #1d4ed8);
  font-size: 0.76rem;
  font-weight: 700;
}

.review-workspace-header h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1rem;
  line-height: 1.4;
}

.review-workspace-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.review-workspace-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 6px;
  padding: 0.32rem 0.58rem;
  border: 1px solid color-mix(in srgb, var(--card-accent, #3b82f6) 14%, #dbeafe 86%);
  background: color-mix(in srgb, var(--card-accent, #3b82f6) 7%, #ffffff 93%);
  color: var(--card-accent-strong, #1d4ed8);
  font-size: 0.74rem;
  font-weight: 700;
}

.review-workspace-chip.outline {
  background: #ffffff;
  border-color: #dbe0e8;
  color: #475569;
}

.review-workspace-chip.answer {
  background: #fff7ed;
  border-color: #fed7aa;
  color: #b45309;
}

.review-workspace-chip.correct,
.review-workspace-chip.mastered,
.review-workspace-chip.status-mastered {
  background: #ecfdf5;
  border-color: #bbf7d0;
  color: #047857;
}

.review-workspace-chip.wrong,
.review-workspace-chip.subjective-failed {
  background: #fef2f2;
  border-color: #fecaca;
  color: #b91c1c;
}

.review-workspace-chip.unanswered {
  background: #f8fafc;
  border-color: #e2e8f0;
  color: #64748b;
}

.review-workspace-chip.subjective-partial {
  background: #fff7ed;
  border-color: #fed7aa;
  color: #b45309;
}

.review-workspace-chip.reviewed,
.review-workspace-chip.status-reviewed {
  background: color-mix(in srgb, var(--card-accent, #3b82f6) 8%, #ffffff 92%);
  border-color: color-mix(in srgb, var(--card-accent, #3b82f6) 18%, #dbeafe 82%);
  color: var(--card-accent-strong, #1d4ed8);
}

.review-workspace-chip.pending,
.review-workspace-chip.status-pending {
  background: #fff7ed;
  border-color: #fdba74;
  color: #c2410c;
}

.review-workspace-chip.warning {
  background: #f8fafc;
  border-color: #e2e8f0;
  color: #64748b;
}

.review-workspace-header-aside {
  color: #94a3b8;
  font-size: 0.78rem;
  font-weight: 600;
  white-space: nowrap;
}

@media (max-width: 720px) {
  .review-workspace-header {
    flex-direction: column;
    align-items: stretch;
  }

  .review-workspace-meta {
    gap: 0.4rem;
  }

  .review-workspace-chip {
    font-size: 0.72rem;
  }

  .review-workspace-header-aside {
    white-space: normal;
  }
}
</style>
