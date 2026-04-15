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
  gap: 0.9rem;
}

.review-workspace-header-main {
  display: grid;
  gap: 0.48rem;
  min-width: 0;
}

.review-workspace-order {
  display: inline-flex;
  justify-self: start;
  align-items: center;
  padding: 0.28rem 0.58rem;
  border-radius: 999px;
  border: 1px solid color-mix(in srgb, var(--card-accent) 14%, rgba(255, 255, 255, 0.86) 86%);
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--card-accent) 12%, #ffffff 88%) 0%,
    color-mix(in srgb, var(--card-illustration-alt) 12%, #ffffff 88%) 100%
  );
  color: var(--card-accent-strong);
  font-size: 0.76rem;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.76);
}

.review-workspace-header h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1.06rem;
  line-height: 1.45;
}

.review-workspace-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.review-workspace-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.34rem 0.62rem;
  border: 1px solid color-mix(in srgb, var(--card-accent) 12%, rgba(255, 255, 255, 0.86) 88%);
  background: linear-gradient(
    180deg,
    color-mix(in srgb, var(--card-accent) 9%, #ffffff 91%) 0%,
    color-mix(in srgb, var(--card-illustration-alt) 10%, #ffffff 90%) 100%
  );
  color: var(--card-accent-strong);
  font-size: 0.74rem;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.74);
}

.review-workspace-chip.outline {
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.9) 100%);
  border: 1px solid rgba(226, 232, 240, 0.88);
  color: #475569;
}

.review-workspace-chip.answer {
  background: linear-gradient(180deg, #fff7ed 0%, #ffedd5 100%);
  color: #b45309;
}

.review-workspace-chip.correct,
.review-workspace-chip.mastered,
.review-workspace-chip.status-mastered {
  background: linear-gradient(180deg, #ecfdf5 0%, #dcfce7 100%);
  color: #047857;
}

.review-workspace-chip.wrong,
.review-workspace-chip.subjective-failed {
  background: linear-gradient(180deg, #fef2f2 0%, #fee2e2 100%);
  color: #b91c1c;
}

.review-workspace-chip.unanswered {
  background: linear-gradient(180deg, rgba(241, 245, 249, 0.96) 0%, rgba(226, 232, 240, 0.94) 100%);
  color: #64748b;
}

.review-workspace-chip.subjective-partial {
  background: linear-gradient(180deg, #fff7ed 0%, #ffedd5 100%);
  color: #b45309;
}

.review-workspace-chip.reviewed,
.review-workspace-chip.status-reviewed {
  background: linear-gradient(
    180deg,
    color-mix(in srgb, var(--card-accent) 12%, #ffffff 88%) 0%,
    color-mix(in srgb, var(--card-accent) 18%, #ffffff 82%) 100%
  );
  color: var(--card-accent-strong);
}

.review-workspace-chip.pending,
.review-workspace-chip.status-pending {
  background: linear-gradient(180deg, #fff7ed 0%, #ffedd5 100%);
  color: #c2410c;
}

.review-workspace-chip.warning {
  background: linear-gradient(180deg, rgba(241, 245, 249, 0.96) 0%, rgba(226, 232, 240, 0.94) 100%);
  color: #64748b;
}

.review-workspace-header-aside {
  color: #94a3b8;
  font-size: 0.78rem;
  font-weight: 700;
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
