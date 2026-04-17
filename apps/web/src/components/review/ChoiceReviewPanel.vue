<script setup>
defineProps({
  item: {
    type: Object,
    required: true
  },
  compact: {
    type: Boolean,
    default: false
  },
  renderMarkdown: {
    type: Function,
    required: true
  },
  optionState: {
    type: Function,
    required: true
  },
  optionStateIcon: {
    type: Function,
    required: true
  }
})
</script>

<template>
  <article v-if="item.options.length" class="review-block options-block">
    <h4>选项</h4>
    <div class="review-option-list" :class="{ compact }">
      <div
        v-for="option in item.options"
        :key="option.key"
        class="review-option"
        :class="`option-${optionState(option.key)}`"
      >
        <div class="review-option-main">
          <span class="option-key">{{ option.key }}</span>
          <div class="markdown-content option-copy" v-html="renderMarkdown(option.text)"></div>
        </div>
        <span
          v-if="optionStateIcon(option.key)"
          class="option-state-icon"
          :class="`state-${optionState(option.key)}`"
          aria-hidden="true"
        >
          {{ optionStateIcon(option.key) }}
        </span>
      </div>
    </div>
  </article>
</template>

<style scoped>
.review-block {
  border: 1px solid var(--learn-line-soft);
  border-radius: var(--learn-radius-lg);
  background:
    radial-gradient(circle at top right, color-mix(in srgb, var(--card-accent, var(--learn-primary)) 8%, transparent 92%), transparent 38%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(248, 250, 252, 0.9) 100%);
  padding: 1rem 1.08rem;
  height: auto;
  min-height: 0;
  isolation: isolate;
  position: relative;
  z-index: 0;
  box-shadow: var(--learn-panel-shadow-soft);
  backdrop-filter: blur(18px);
  flex: 0 0 auto;
}

.review-block h4 {
  position: relative;
  margin: 0 0 0.82rem;
  padding-left: 0.9rem;
  color: var(--learn-text-strong);
  font-size: 0.96rem;
}

.review-block h4::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0.12rem;
  width: 4px;
  height: calc(100% - 0.24rem);
  border-radius: 999px;
  background: linear-gradient(180deg, var(--card-accent, var(--learn-primary)) 0%, var(--card-accent-strong, var(--learn-primary-strong)) 100%);
  box-shadow: 0 6px 16px color-mix(in srgb, var(--card-accent, var(--learn-primary)) 24%, transparent 76%);
}

.options-block {
  padding: 0.95rem 1rem;
  overflow: visible;
}

.review-option-list {
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}

.review-option-list.compact {
  flex-direction: row;
  flex-wrap: wrap;
}

.review-option-list.compact .review-option {
  flex: 1 1 calc(50% - 0.42rem);
  width: calc(50% - 0.42rem);
}

.review-option {
  border: 1px solid var(--learn-line-soft);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.82);
  padding: 0.82rem 0.95rem;
  display: flex;
  align-items: flex-start;
  gap: 0.72rem;
  transition: border-color 0.18s ease, background-color 0.18s ease, box-shadow 0.18s ease;
  box-shadow: var(--learn-panel-shadow-xs);
}

.review-option-main {
  min-width: 0;
  flex: 1 1 auto;
  display: flex;
  gap: 0.75rem;
  align-items: flex-start;
}

.review-option.option-default:hover {
  border-color: color-mix(in srgb, var(--card-accent, var(--learn-primary)) 24%, rgba(255, 255, 255, 0.82) 76%);
  background:
    radial-gradient(circle at top right, color-mix(in srgb, var(--card-accent, var(--learn-primary)) 12%, transparent 88%), transparent 46%),
    rgba(255, 255, 255, 0.92);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.76),
    0 12px 24px color-mix(in srgb, var(--card-accent, var(--learn-primary)) 10%, rgba(15, 23, 42, 0.04));
}

.review-option.option-correct {
  border-color: color-mix(in srgb, var(--status-correct-text, #16a34a) 24%, rgba(255, 255, 255, 0.8) 76%);
  background:
    radial-gradient(circle at top right, rgba(134, 239, 172, 0.24), transparent 48%),
    linear-gradient(180deg, var(--status-correct-bg, #f0fdf4) 0%, rgba(255, 255, 255, 0.94) 100%);
}

.review-option.option-wrong {
  border-color: color-mix(in srgb, var(--status-wrong-text, #dc2626) 24%, rgba(255, 255, 255, 0.8) 76%);
  background:
    radial-gradient(circle at top right, rgba(252, 165, 165, 0.24), transparent 48%),
    linear-gradient(180deg, var(--status-wrong-bg, #fef2f2) 0%, rgba(255, 255, 255, 0.94) 100%);
}

.option-state-icon {
  margin-left: auto;
  font-size: 1rem;
  font-weight: 900;
  line-height: 1;
  flex: 0 0 auto;
  align-self: center;
}

.option-state-icon.state-correct {
  color: var(--status-correct-text, #16a34a);
}

.option-state-icon.state-wrong {
  color: var(--status-wrong-text, #dc2626);
}

.option-key {
  flex: 0 0 auto;
  width: 1.68rem;
  height: 1.68rem;
  border-radius: 999px;
  background: linear-gradient(180deg, rgba(241, 245, 249, 0.96) 0%, rgba(255, 255, 255, 0.98) 100%);
  color: var(--learn-text-body);
  display: inline-grid;
  place-items: center;
  font-weight: 800;
  font-size: 0.78rem;
  line-height: 1;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.78);
}

.review-option.option-correct .option-key {
  background: linear-gradient(180deg, rgba(220, 252, 231, 0.98) 0%, rgba(240, 253, 244, 0.96) 100%);
  color: var(--status-correct-text, #15803d);
}

.review-option.option-wrong .option-key {
  background: linear-gradient(180deg, rgba(254, 226, 226, 0.98) 0%, rgba(254, 242, 242, 0.96) 100%);
  color: var(--status-wrong-text, #b91c1c);
}

.option-copy {
  min-width: 0;
  flex: 1 1 0;
  word-break: break-word;
}

.markdown-content :deep(p) {
  margin: 0;
  color: var(--learn-text-body);
  font-size: 0.9rem;
  line-height: 1.58;
}

.markdown-content :deep(p + p) {
  margin-top: 0.16rem;
}

@media (max-width: 1100px) {
  .review-option-list.compact {
    flex-direction: column;
  }
  .review-option-list.compact .review-option {
    flex: 1 1 auto;
    width: 100%;
  }
}
</style>
