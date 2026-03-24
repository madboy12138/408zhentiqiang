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
      'sub-question-block': section.kind === 'sub-questions',
      'subjective-answer-block': section.key === 'subjective-answer',
      'reference-answer-block': section.key === 'reference-answer'
    }"
  >
    <h4>{{ section.title }}</h4>
    <template v-if="section.kind === 'sub-questions'">
      <div class="sub-question-list">
        <article v-for="item in section.items || []" :key="item.id" class="sub-question-item">
          <strong>小问 {{ item.id }}</strong>
          <p>{{ item.stem }}</p>
        </article>
      </div>
    </template>
    <template v-else-if="section.kind === 'markdown'">
      <div class="markdown-content" v-html="renderMarkdown(section.value || '')"></div>
    </template>
    <template v-else>
      <p v-if="section.value" class="subjective-answer-text">{{ section.value }}</p>
      <p v-else class="subjective-empty-tip">{{ section.emptyText || '暂时还没有内容。' }}</p>
    </template>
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

.sub-question-list {
  display: grid;
  gap: 0.55rem;
}

.sub-question-item {
  border: 1px solid #dbe3ee;
  border-radius: 14px;
  background: #f8fafc;
  padding: 0.72rem 0.78rem;
}

.sub-question-item strong {
  color: #0f172a;
  font-size: 0.88rem;
}

.sub-question-item p,
.subjective-answer-text,
.subjective-empty-tip {
  margin: 0.35rem 0 0;
  color: #475569;
  line-height: 1.72;
  white-space: pre-wrap;
  word-break: break-word;
}

.subjective-empty-tip {
  color: #64748b;
}

.markdown-content :deep(p) {
  margin: 0.28rem 0;
  color: #334155;
  font-size: 0.94rem;
  line-height: 1.82;
}

.markdown-content :deep(pre) {
  margin: 0.55rem 0;
  padding: 0.8rem 0.9rem;
  border-radius: 14px;
  border: 1px solid #dbe3ee;
  background: #f8fbff;
  overflow-x: auto;
}

.markdown-content :deep(img) {
  display: block;
  max-width: 100%;
  margin: 0.55rem auto;
  border-radius: 14px;
}
</style>
