<script setup>
defineProps({
  sections: {
    type: Array,
    default: () => []
  },
  renderMarkdown: {
    type: Function,
    required: true
  }
})
</script>

<template>
  <article
    v-for="section in sections"
    :key="section.key"
    class="review-block"
    :class="{
      'subjective-answer-block': section.key === 'subjective-answer',
      'reference-answer-block': section.key === 'reference-answer'
    }"
  >
    <h4>{{ section.title }}</h4>
    <template v-if="section.kind === 'markdown'">
      <div class="markdown-content" v-html="renderMarkdown(section.value || '')"></div>
    </template>
    <template v-else-if="section.kind === 'image'">
      <div class="subjective-image-wrap">
        <img :src="section.value" :alt="section.title || '主观题作答图片'" class="subjective-answer-image">
        <a :href="section.value" target="_blank" rel="noreferrer" class="subjective-image-link">
          {{ section.filename || '查看原图' }}
        </a>
      </div>
    </template>
    <template v-else-if="section.kind === 'list'">
      <ul class="subjective-warning-list">
        <li v-for="item in section.value" :key="item">{{ item }}</li>
      </ul>
    </template>
    <template v-else>
      <p v-if="section.value" class="subjective-answer-text">{{ section.value }}</p>
      <p v-else class="subjective-empty-tip">{{ section.emptyText || '暂无内容。' }}</p>
    </template>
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

.subjective-answer-text,
.subjective-empty-tip {
  margin: 0.35rem 0 0;
  color: var(--learn-text-body);
  line-height: 1.72;
  white-space: pre-wrap;
  word-break: break-word;
}

.subjective-empty-tip {
  color: var(--learn-text-muted);
}

.subjective-image-wrap {
  display: grid;
  gap: 0.65rem;
}

.subjective-answer-image {
  display: block;
  max-width: 100%;
  max-height: 420px;
  object-fit: contain;
  border-radius: var(--learn-radius-sm);
  border: 1px solid var(--learn-line-soft);
  background: rgba(248, 250, 252, 0.88);
  box-shadow: var(--learn-panel-shadow-xs);
}

.subjective-image-link {
  color: var(--card-accent-strong, var(--learn-primary-strong));
  font-size: 0.84rem;
  text-decoration: none;
}

.subjective-warning-list {
  margin: 0;
  padding-left: 1.1rem;
  color: var(--learn-text-body);
  line-height: 1.7;
  font-size: 0.9rem;
}

.markdown-content :deep(p) {
  margin: 0.28rem 0;
  color: var(--learn-text-body);
  font-size: 0.94rem;
  line-height: 1.82;
}

.markdown-content :deep(pre) {
  margin: 0.55rem 0;
  padding: 0.8rem 0.9rem;
  border-radius: var(--learn-radius-sm);
  border: 1px solid color-mix(in srgb, var(--card-accent, var(--learn-primary)) 16%, rgba(255, 255, 255, 0.84) 84%);
  background: linear-gradient(180deg, rgba(248, 251, 255, 0.92) 0%, rgba(255, 255, 255, 0.9) 100%);
  overflow-x: auto;
}

.markdown-content :deep(img) {
  display: block;
  max-width: 100%;
  margin: 0.55rem auto;
  border-radius: var(--learn-radius-sm);
}
</style>
