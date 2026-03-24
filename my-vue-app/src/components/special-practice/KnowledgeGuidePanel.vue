<script setup>
import { computed, watch } from 'vue'
import { useMarkdownRuntime } from '../../composables/useMarkdownRuntime'
import { getPointGuideMarkdown, getSubjectGuideMarkdown } from '../../data/questionBank/knowledgeGuides'
import { getSpecialPracticeGroup, listQuestionTypeDefinitions } from '../../question-types/registry'

const GUIDE_STAT_ICONS = {
  stack: [
    { tag: 'rect', attrs: { x: '5', y: '6', width: '10', height: '7', rx: '2' } },
    { tag: 'rect', attrs: { x: '9', y: '11', width: '10', height: '7', rx: '2' } }
  ],
  choice: [
    { tag: 'circle', attrs: { cx: '8', cy: '8', r: '1.8' } },
    { tag: 'circle', attrs: { cx: '8', cy: '16', r: '1.8' } },
    { tag: 'path', attrs: { d: 'M12 8h5' } },
    { tag: 'path', attrs: { d: 'M12 16h5' } }
  ],
  note: [{ tag: 'path', attrs: { d: 'M8 5h8a2 2 0 0 1 2 2v10l-3-2-3 2-3-2-3 2V7a2 2 0 0 1 2-2Z' } }]
}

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
  const typeCards = listQuestionTypeDefinitions().map((definition) => ({
    label: definition.label,
    value: props.relatedQuestions.filter(
      (question) => getSpecialPracticeGroup(question.type) === definition.specialPracticeGroup
    ).length,
    icon: definition.guideStatIcon || 'stack'
  }))

  return [{ label: '关联题目', value: totalQuestions, icon: 'stack' }, ...typeCards]
})

function resolveGuideStatIcon(icon) {
  const key = String(icon || '').trim()
  return GUIDE_STAT_ICONS[key] || GUIDE_STAT_ICONS.note
}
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
        <div class="guide-stat-copy">
          <small>{{ item.label }}</small>
          <strong>{{ item.value }}</strong>
        </div>
        <span class="guide-stat-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24">
            <template v-for="(shape, index) in resolveGuideStatIcon(item.icon)" :key="`${item.label}-${index}`">
              <rect v-if="shape.tag === 'rect'" v-bind="shape.attrs" />
              <circle v-else-if="shape.tag === 'circle'" v-bind="shape.attrs" />
              <path v-else v-bind="shape.attrs" />
            </template>
          </svg>
        </span>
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
          <div class="point-card-copy">
            <strong>{{ entry.name }}</strong>
            <div class="point-card-meta">
              <small>{{ entry.pointId }}</small>
              <span>{{ entry.questionIds?.length || 0 }} 题</span>
            </div>
          </div>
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
            <div class="chapter-card-meta">
              <small>{{ entry.pointCount }} 个考点<span v-if="entry.focus"> · {{ entry.focus }}</span></small>
              <span>{{ entry.questionCount }} 题</span>
            </div>
          </div>
        </button>
      </div>
    </section>
  </section>
</template>

<style scoped>
.guide-panel {
  display: grid;
  gap: 1rem;
  width: 100%;
  max-width: 56rem;
  margin-inline: auto;
}

.guide-hero {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.8rem;
  padding: 1.2rem 1.3rem;
  border: none;
  border-radius: 20px;
  background:
    radial-gradient(circle at top right, rgba(191, 219, 254, 0.5), transparent 34%),
    linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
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
  border: none;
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
  width: 100%;
  max-width: 48rem;
  padding: 0.48rem;
  border-radius: 20px;
  background: #f8fafc;
}

.guide-stat-card {
  border: none;
  border-radius: 16px;
  background: #f8fafc;
  padding: 0.82rem 0.86rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.85rem;
  min-height: 6.1rem;
  transition: all 0.2s ease;
}

.guide-stat-card:hover {
  background: #ffffff;
  box-shadow: 0 14px 28px rgba(15, 23, 42, 0.06);
}

.guide-stat-copy {
  display: grid;
  gap: 0.2rem;
}

.guide-stat-card small {
  color: #64748b;
  font-size: 0.74rem;
}

.guide-stat-card strong {
  color: #0f172a;
  font-size: 2.15rem;
  font-weight: 800;
  letter-spacing: -0.04em;
  line-height: 1.02;
}

.guide-stat-icon {
  width: 2.85rem;
  height: 2.85rem;
  border-radius: 14px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background: linear-gradient(135deg, rgba(239, 246, 255, 0.95), rgba(226, 232, 240, 0.72));
  color: rgba(100, 116, 139, 0.72);
}

.guide-stat-card:nth-child(2) .guide-stat-icon {
  background: linear-gradient(135deg, rgba(239, 246, 255, 0.95), rgba(219, 234, 254, 0.8));
  color: rgba(37, 99, 235, 0.7);
}

.guide-stat-card:nth-child(3) .guide-stat-icon {
  background: linear-gradient(135deg, rgba(255, 247, 237, 0.95), rgba(254, 215, 170, 0.72));
  color: rgba(234, 88, 12, 0.7);
}

.guide-stat-icon svg {
  width: 1.32rem;
  height: 1.32rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.guide-content {
  border: none;
  border-radius: 20px;
  background: #ffffff;
  padding: 1.5rem;
}

.guide-content :deep(h2) {
  margin: 0 0 0.55rem;
  color: #0f172a;
  font-size: 1rem;
  font-weight: 700;
  letter-spacing: -0.01em;
}

.guide-content :deep(p),
.guide-content :deep(li) {
  color: #64748b;
  font-size: 0.9rem;
  line-height: 1.72;
}

.guide-content :deep(ul),
.guide-content :deep(ol) {
  padding-left: 1.1rem;
}

.guide-related {
  border: none;
  border-radius: 20px;
  background: #fff;
  padding: 1.1rem 1.2rem;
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
  border: none;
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
  width: 100%;
  max-width: 48rem;
}

.point-card,
.chapter-card {
  border: none;
  border-bottom: 1px solid #f1f5f9;
  border-radius: 0;
  background: transparent;
  padding: 1rem 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.7rem;
  text-align: left;
  cursor: pointer;
  transition: all 0.2s ease;
}

.point-card:hover,
.chapter-card:hover {
  background: #f8fafc;
  box-shadow: none;
  transform: none;
}

.point-card-copy,
.chapter-card-copy {
  display: grid;
  gap: 0.14rem;
  min-width: 0;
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

.point-card,
.chapter-card {
  justify-content: flex-start;
  align-items: flex-start;
}

.point-card-meta,
.chapter-card-meta {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  flex-wrap: wrap;
}

.point-card-meta small,
.chapter-card-meta small {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.point-card-meta span,
.chapter-card-meta span {
  flex-shrink: 0;
  color: #2563eb;
  font-size: 0.76rem;
  font-weight: 600;
}

.practice-cta {
  transition: all 0.2s ease;
}

.practice-cta:not(:disabled):hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 24px rgba(37, 99, 235, 0.16);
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
    padding: 1rem;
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
  .chapter-card-meta span {
    align-self: flex-start;
  }

  .point-card-meta,
  .chapter-card-meta {
    align-items: flex-start;
    gap: 0.3rem;
  }

  .guide-content :deep(p),
  .guide-content :deep(li) {
    font-size: 0.84rem;
  }
}
</style>
