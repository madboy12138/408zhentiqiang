<script setup>
import { computed } from 'vue'
import { getVisibleSubQuestions } from '../../utils/subQuestionDisplay'

const props = defineProps({
  sections: {
    type: Array,
    default: () => []
  },
  stemText: {
    type: String,
    default: ''
  },
  subQuestions: {
    type: Array,
    default: () => []
  },
  renderMarkdown: {
    type: Function,
    required: true
  }
})

const visibleSubQuestions = computed(() => getVisibleSubQuestions(props.subQuestions, props.stemText))
</script>

<template>
  <article v-if="visibleSubQuestions.length" class="review-block requirement-block">
    <h4>作答要求</h4>
    <div class="subjective-requirement-list">
      <section
        v-for="item in visibleSubQuestions"
        :key="item.id"
        class="subjective-requirement-item"
      >
        <div class="markdown-content" v-html="renderMarkdown(item.stem)"></div>
      </section>
    </div>
  </article>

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

.subjective-requirement-list {
  display: grid;
  gap: 0.65rem;
}

.subjective-requirement-item + .subjective-requirement-item {
  padding-top: 0.65rem;
  border-top: 1px solid #e2e8f0;
}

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

.subjective-image-wrap {
  display: grid;
  gap: 0.65rem;
}

.subjective-answer-image {
  display: block;
  max-width: 100%;
  max-height: 420px;
  object-fit: contain;
  border-radius: 16px;
  border: 1px solid #dbe3ee;
  background: #f8fafc;
}

.subjective-image-link {
  color: #2563eb;
  font-size: 0.84rem;
  text-decoration: none;
}

.subjective-warning-list {
  margin: 0;
  padding-left: 1.1rem;
  color: #475569;
  line-height: 1.7;
  font-size: 0.9rem;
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
