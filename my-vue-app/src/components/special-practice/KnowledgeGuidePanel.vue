<script setup>
import { computed, watch } from 'vue'
import { useMarkdownRuntime } from '../../composables/useMarkdownRuntime'
import { getPointGuideMarkdown, getSubjectGuideMarkdown } from '../../data/questionBank/knowledgeGuides'

const props = defineProps({
  subjectName: {
    type: String,
    required: true
  },
  chapters: {
    type: Array,
    default: () => []
  },
  chapter: {
    type: Object,
    default: null
  },
  point: {
    type: Object,
    default: null
  },
  relatedQuestions: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['open-practice', 'pick-chapter', 'pick-point'])

const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()

watch(
  () => [props.subjectName, props.chapter?.id, props.point?.id],
  () => {
    ensureMarkdownRuntime()
  },
  { immediate: true }
)

const panelTitle = computed(() => {
  if (props.point) return props.point.name
  if (props.chapter) return `${props.chapter.displayName || props.chapter.name} · 章节导读`
  return `${props.subjectName} · 学习导览`
})

const panelSubtitle = computed(() => {
  if (props.point) {
    return `${props.point.pointId} · 关联 ${props.relatedQuestions.length} 题`
  }
  if (props.chapter) {
    const focusText = props.chapter.focus ? ` · ${props.chapter.focus}` : ''
    return `${props.chapter.pointCount || props.chapter.points?.length || 0} 个考点 · ${props.relatedQuestions.length} 道相关题目${focusText}`
  }
  return `${props.chapters.length} 个章节可进入学习`
})

const panelMarkdown = computed(() => {
  if (props.point) {
    const preset = getPointGuideMarkdown(props.point.pointId)
    if (preset) return preset

    return `
## 这个考点先抓什么

\`${props.point.pointId}\` 对应的是 **${props.point.name}**。

第一版讲解里，这个考点的详细内容还在补充中。你可以先从下面三个角度进入：

1. 它解决的是什么问题  
2. 真题里最常出现哪种问法  
3. 做题时最容易混淆的概念是什么

## 建议学习顺序

1. 先把定义和典型场景看懂  
2. 再用 1 到 2 道题确认自己会不会判断  
3. 最后回到题目中复盘常见失分点
`
  }

  if (props.chapter) {
    const pointList = props.chapter.points?.map((point) => `- \`${point.pointId}\` ${point.name}`).join('\n') || '- 暂无考点'
    return `
## 这一章适合怎么学

**${props.chapter.name}** 这一章更适合先建立整体框架，再逐个进入考点。

## 本章当前已接入的考点

${pointList}

## 建议节奏

1. 先任选一个你最熟悉的点进入  
2. 看讲解时记下“概念、方法、易错点”  
3. 再点“开始练这一组”，把理解落到题目上
`
  }

  const subjectIntro = getSubjectGuideMarkdown(props.subjectName)
  if (subjectIntro) return subjectIntro

  return `
## 学习导览

这一页适合先用来建立知识树，再决定从哪个考点开始练题。

建议先选一个章节，再进入具体考点看讲解。
`
})

const quickStats = computed(() => {
  const totalQuestions = props.relatedQuestions.length
  const choiceCount = props.relatedQuestions.filter((question) => question.type === 'choice').length
  const subjectiveCount = props.relatedQuestions.filter((question) => question.type === 'subjective').length

  return [
    { label: '关联题目', value: totalQuestions },
    { label: '选择题', value: choiceCount },
    { label: '主观题', value: subjectiveCount }
  ]
})
</script>

<template>
  <section class="guide-panel">
    <header class="guide-hero">
      <div class="guide-copy">
        <span class="guide-eyebrow">知识点讲解</span>
        <h3>{{ panelTitle }}</h3>
        <p>{{ panelSubtitle }}</p>
      </div>
      <button type="button" class="practice-cta" :disabled="relatedQuestions.length === 0" @click="emit('open-practice')">
        {{ relatedQuestions.length > 0 ? '开始练这一组' : '暂时还没有可练题目' }}
      </button>
    </header>

    <div class="guide-stats">
      <article v-for="item in quickStats" :key="item.label" class="guide-stat-card">
        <small>{{ item.label }}</small>
        <strong>{{ item.value }}</strong>
      </article>
    </div>

    <article class="guide-content markdown-content" v-html="renderMarkdown(panelMarkdown)"></article>

    <section v-if="point" class="guide-related">
      <div class="section-head">
        <h4>关联题目</h4>
        <span>{{ relatedQuestions.length }} 题</span>
      </div>
      <div class="question-chip-list">
        <span v-for="question in relatedQuestions" :key="question.key" class="question-chip">
          {{ question.year }} · 第 {{ question.id }} 题
        </span>
      </div>
    </section>

    <section v-else-if="chapter" class="guide-related">
      <div class="section-head">
        <h4>本章考点</h4>
        <span>{{ chapter.points?.length || 0 }} 个</span>
      </div>
      <div class="point-card-grid">
        <button v-for="entry in chapter.points" :key="entry.id" type="button" class="point-card" @click="emit('pick-point', entry.id)">
          <div class="point-card-head">
            <strong>{{ entry.name }}</strong>
            <small>{{ entry.pointId }}</small>
          </div>
          <span>{{ entry.questionIds?.length || 0 }} 题</span>
        </button>
      </div>
    </section>

    <section v-else class="guide-related">
      <div class="section-head">
        <h4>从章节开始</h4>
        <span>{{ chapters.length }} 个章节</span>
      </div>
      <div class="chapter-card-grid">
        <button v-for="entry in chapters" :key="entry.id" type="button" class="chapter-card" @click="emit('pick-chapter', entry.id)">
          <div class="chapter-card-copy">
            <strong>{{ entry.displayName || entry.name }}</strong>
            <small>{{ entry.pointCount }} 个考点<span v-if="entry.focus"> · {{ entry.focus }}</span></small>
          </div>
          <span>{{ entry.questionCount }} 题</span>
        </button>
      </div>
    </section>
  </section>
</template>

<style scoped>
.guide-panel {
  display: grid;
  gap: 0.9rem;
}

.guide-hero {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.8rem;
  padding: 0.9rem 1rem;
  border: 1px solid #dbe7f3;
  border-radius: 14px;
  background:
    radial-gradient(circle at top right, rgba(191, 219, 254, 0.7), transparent 34%),
    linear-gradient(135deg, #f8fbff 0%, #ffffff 70%);
}

.guide-copy {
  display: grid;
  gap: 0.22rem;
  min-width: 0;
}

.guide-eyebrow {
  font-size: 0.76rem;
  color: #2563eb;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.guide-copy h3 {
  margin: 0;
  font-size: 1.02rem;
  color: #0f172a;
}

.guide-copy p {
  margin: 0;
  color: #64748b;
  font-size: 0.84rem;
}

.practice-cta {
  flex-shrink: 0;
  border: 1px solid #2563eb;
  border-radius: 999px;
  background: #2563eb;
  color: #fff;
  font-size: 0.82rem;
  font-weight: 600;
  padding: 0.52rem 0.95rem;
  cursor: pointer;
}

.practice-cta:disabled {
  border-color: #cbd5e1;
  background: #e2e8f0;
  color: #64748b;
  cursor: not-allowed;
}

.guide-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.6rem;
}

.guide-stat-card {
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  background: #f8fafc;
  padding: 0.75rem 0.8rem;
  display: grid;
  gap: 0.12rem;
}

.guide-stat-card small {
  color: #64748b;
  font-size: 0.74rem;
}

.guide-stat-card strong {
  color: #0f172a;
  font-size: 1.1rem;
}

.guide-content {
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  background: #ffffff;
  padding: 1rem 1.05rem;
}

.guide-content :deep(h2) {
  margin: 0 0 0.55rem;
  color: #0f172a;
  font-size: 0.98rem;
}

.guide-content :deep(p),
.guide-content :deep(li) {
  color: #334155;
  font-size: 0.88rem;
  line-height: 1.7;
}

.guide-content :deep(ul),
.guide-content :deep(ol) {
  padding-left: 1.1rem;
}

.guide-related {
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  background: #fff;
  padding: 0.9rem 1rem;
  display: grid;
  gap: 0.7rem;
}

.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.6rem;
}

.section-head h4 {
  margin: 0;
  color: #0f172a;
  font-size: 0.92rem;
}

.section-head span {
  color: #64748b;
  font-size: 0.78rem;
}

.question-chip-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.question-chip {
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  background: #f8fafc;
  color: #475569;
  font-size: 0.76rem;
  padding: 0.28rem 0.6rem;
}

.point-card-grid,
.chapter-card-grid {
  display: grid;
  gap: 0.55rem;
}

.point-card,
.chapter-card {
  border: 1px solid #dbe3ee;
  border-radius: 12px;
  background: #f8fafc;
  padding: 0.72rem 0.78rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.7rem;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.18s ease, transform 0.18s ease, box-shadow 0.18s ease;
}

.point-card:hover,
.chapter-card:hover {
  border-color: #93c5fd;
  box-shadow: 0 10px 18px rgba(37, 99, 235, 0.08);
  transform: translateY(-1px);
}

.point-card-head,
.chapter-card-copy {
  display: grid;
  gap: 0.14rem;
}

.point-card strong,
.chapter-card strong {
  color: #0f172a;
  font-size: 0.85rem;
}

.point-card small,
.chapter-card small {
  color: #64748b;
  font-size: 0.74rem;
}

.point-card span,
.chapter-card span {
  flex-shrink: 0;
  color: #2563eb;
  font-size: 0.76rem;
  font-weight: 600;
}

@media (max-width: 640px) {
  .guide-hero {
    flex-direction: column;
  }

  .practice-cta {
    width: 100%;
  }

  .guide-stats {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 420px) {
  .guide-hero,
  .guide-content,
  .guide-related {
    padding: 0.8rem 0.85rem;
  }

  .guide-copy h3 {
    font-size: 0.98rem;
  }

  .guide-copy p {
    font-size: 0.82rem;
  }

  .section-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .point-card,
  .chapter-card {
    flex-direction: column;
    align-items: flex-start;
    gap: 0.45rem;
  }

  .point-card span,
  .chapter-card span {
    align-self: flex-start;
  }

  .guide-content :deep(p),
  .guide-content :deep(li) {
    font-size: 0.84rem;
  }
}
</style>
