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
  border: 1px solid #dbe3ee;
  border-radius: 18px;
  background: #ffffff;
  padding: 0.84rem 0.92rem;
  height: auto;
  min-height: 0;
}

.review-block h4 {
  margin: 0 0 0.58rem;
  color: #0f172a;
  font-size: 0.96rem;
}

.options-block {
  padding: 0.74rem 0.82rem;
  overflow: visible;
}

.review-option-list {
  display: grid;
  gap: 0.48rem;
}

.review-option-list.compact {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.42rem;
}

.review-option {
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #ffffff;
  padding: 0.68rem 0.9rem;
  display: flex;
  align-items: flex-start;
  gap: 0.72rem;
  transition: border-color 0.18s ease, background-color 0.18s ease, box-shadow 0.18s ease;
}

.review-option-main {
  min-width: 0;
  flex: 1 1 auto;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 0.62rem;
  align-items: flex-start;
}

.review-option.option-default:hover {
  border-color: #93c5fd;
  box-shadow: 0 8px 18px rgba(37, 99, 235, 0.08);
}

.review-option.option-correct {
  border-color: #86efac;
  background: #f0fdf4;
}

.review-option.option-wrong {
  border-color: #fca5a5;
  background: #fef2f2;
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
  color: #16a34a;
}

.option-state-icon.state-wrong {
  color: #dc2626;
}

.option-key {
  width: 1.68rem;
  height: 1.68rem;
  border-radius: 999px;
  background: #f1f5f9;
  color: #334155;
  display: inline-grid;
  place-items: center;
  font-weight: 800;
  font-size: 0.78rem;
  line-height: 1;
}

.review-option.option-correct .option-key {
  background: #dcfce7;
  color: #15803d;
}

.review-option.option-wrong .option-key {
  background: #fee2e2;
  color: #b91c1c;
}

.option-copy {
  min-width: 0;
}

.markdown-content :deep(p) {
  margin: 0;
  color: #334155;
  font-size: 0.9rem;
  line-height: 1.58;
}

.markdown-content :deep(p + p) {
  margin-top: 0.16rem;
}

@media (max-width: 1100px) {
  .review-option-list.compact {
    grid-template-columns: 1fr;
  }
}
</style>
