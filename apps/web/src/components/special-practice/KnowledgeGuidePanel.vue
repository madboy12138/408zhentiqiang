<script setup>
import { computed, ref, watch } from 'vue'
import { useMarkdownRuntime } from '../../composables/useMarkdownRuntime'
import { useAuthSessionState } from '../../composables/auth/useAuthSessionState'
import { useNoteBlockStore } from '../../stores/useNoteBlockStore'
import { parseGuideBlocks, hashBlockMarkdown } from '../../notes/parseGuideBlocks'
import { mergeBlocksView } from '../../notes/mergeBlocksView'
import GuideBlock from '../guide-notes/GuideBlock.vue'
import TrashBinPanel from '../guide-notes/TrashBinPanel.vue'
import HighlightToolbar from '../guide-notes/HighlightToolbar.vue'

const GUIDE_STAT_ICONS = {
  points: [
    { tag: 'circle', attrs: { cx: '12', cy: '12', r: '6' } },
    { tag: 'path', attrs: { d: 'M12 4v3' } },
    { tag: 'path', attrs: { d: 'M12 17v3' } },
    { tag: 'path', attrs: { d: 'M4 12h3' } },
    { tag: 'path', attrs: { d: 'M17 12h3' } }
  ],
  stars: [{ tag: 'path', attrs: { d: 'M12 3.8l2.55 5.16 5.7.83-4.12 4.01.97 5.67L12 16.76 6.9 19.47l.97-5.67-4.12-4.01 5.7-.83Z' } }],
  route: [
    { tag: 'circle', attrs: { cx: '6.5', cy: '8', r: '2' } },
    { tag: 'circle', attrs: { cx: '17.5', cy: '16', r: '2' } },
    { tag: 'path', attrs: { d: 'M8.5 8h4a3 3 0 0 1 3 3v3' } }
  ]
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
  guide: {
    type: Object,
    default: null
  },
  resolvedKind: {
    type: String,
    default: ''
  },
  hasExactMatch: {
    type: Boolean,
    default: false
  },
  guideLoading: {
    type: Boolean,
    default: false
  },
  guideError: {
    type: String,
    default: ''
  },
  relatedQuestions: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['open-practice'])

const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const { authState, isLoggedIn } = useAuthSessionState()
const noteBlockStore = useNoteBlockStore()

const noteScope = computed(() => {
  const userId = String(authState.user?.id || authState.user?.account || '').trim()
  const examCode = String(props.guide?.examCode || '').trim()
  const pointId = String(props.guide?.pointId || props.point?.pointId || '').trim()
  return { userId, examCode, pointId }
})

const canTakeNotes = computed(
  () => Boolean(noteScope.value.userId && noteScope.value.examCode && noteScope.value.pointId)
)

watch(
  () => [props.subjectName, props.chapter?.id, props.point?.id],
  () => {
    ensureMarkdownRuntime()
  },
  { immediate: true }
)

watch(
  noteScope,
  async (scope) => {
    if (!canTakeNotes.value) return
    await noteBlockStore.ensureLoaded(scope)
    await noteBlockStore.ensureTrashLoaded(scope.userId)
  },
  { immediate: true, deep: true }
)

const editingItemId = ref('')
const highlightState = ref({ active: false, blockId: '', quote: '', rect: null })
const trashBinOpen = ref(false)
const noteFeedback = ref('')

const officialBlocks = computed(() => parseGuideBlocks(props.guide?.contentMarkdown || ''))

const noteSnapshot = computed(() => {
  if (!canTakeNotes.value) {
    return { userBlocks: [], annotations: [], requestState: 'idle', errorText: '' }
  }
  return noteBlockStore.getSnapshotState(noteScope.value)
})

const mergedView = computed(() => {
  const { userBlocks } = noteSnapshot.value
  return mergeBlocksView({
    officialBlocks: officialBlocks.value,
    userBlocks: canTakeNotes.value ? userBlocks : []
  })
})

const viewItems = computed(() => mergedView.value.items)
const hiddenCount = computed(() => mergedView.value.hiddenCount)
const annotations = computed(() => noteSnapshot.value.annotations || [])
const trashItems = computed(() => noteBlockStore.getTrashForUser(noteScope.value.userId))

function keyForItem(item) {
  if (item.kind === 'inserted' && item.userBlock) return `insert:${item.userBlock.id}`
  if (item.userBlock) return `user:${item.userBlock.id}`
  return `official:${item.blockId}`
}

async function ensureForkThenEdit(item) {
  if (!canTakeNotes.value) {
    noteFeedback.value = '登录后即可开启 Block Fork 编辑，本地加密保存。'
    return
  }
  const existingId = item.userBlock?.id
  if (existingId) {
    editingItemId.value = keyForItem(item)
    return
  }
  const record = await noteBlockStore.beginFork({
    scope: noteScope.value,
    officialBlock: item.official
  })
  editingItemId.value = `user:${record.id}`
}

async function handleEdit(item) {
  await ensureForkThenEdit(item)
}

async function handleInsert(item) {
  if (!canTakeNotes.value) {
    noteFeedback.value = '登录后即可在官方块之间插入自定义笔记块。'
    return
  }
  const anchorBlockId = item.kind === 'inserted' ? item.userBlock?.anchorBlockId : item.blockId
  if (!anchorBlockId) return
  const record = await noteBlockStore.insertBelow({
    scope: noteScope.value,
    anchorBlockId,
    markdown: '## 我的笔记\n\n在此记录灵感、易错点或补充示例。\n'
  })
  editingItemId.value = `insert:${record.id}`
}

async function handleHide(item) {
  if (!canTakeNotes.value) {
    noteFeedback.value = '登录后即可隐藏官方块，仅对当前账号生效。'
    return
  }
  await noteBlockStore.hideOfficial({
    scope: noteScope.value,
    officialBlock: item.official
  })
}

async function handleRestoreHidden(item) {
  if (!item.userBlock?.id) return
  await noteBlockStore.trashUserBlock({
    scope: noteScope.value,
    userBlockId: item.userBlock.id
  })
}

async function handleRestoreOfficial(item) {
  if (!item.userBlock?.id) return
  await noteBlockStore.trashUserBlock({
    scope: noteScope.value,
    userBlockId: item.userBlock.id
  })
  noteFeedback.value = '已恢复官方版本，原有编辑保留在回收站 30 天内可还原。'
}

async function handleTrash(item) {
  if (!item.userBlock?.id) return
  await noteBlockStore.trashUserBlock({
    scope: noteScope.value,
    userBlockId: item.userBlock.id
  })
  editingItemId.value = ''
}

async function handleSave({ item, markdown }) {
  if (!item.userBlock?.id) return
  await noteBlockStore.saveOverride({
    scope: noteScope.value,
    userBlockId: item.userBlock.id,
    markdown
  })
}

function handleCancelEdit() {
  editingItemId.value = ''
}

function handleHighlightRequest(payload) {
  if (!canTakeNotes.value) {
    noteFeedback.value = '登录后即可保存划词高亮与旁批。'
    return
  }
  highlightState.value = {
    active: true,
    blockId: payload.blockId,
    quote: payload.quote,
    rect: payload.rect
  }
}

async function applyHighlightColor(color) {
  const { blockId, quote } = highlightState.value
  if (!blockId || !quote) return
  await noteBlockStore.addAnnotation({
    scope: noteScope.value,
    blockId,
    range: { startOffset: 0, endOffset: quote.length, quote },
    color,
    comment: ''
  })
  highlightState.value = { active: false, blockId: '', quote: '', rect: null }
  window.getSelection?.()?.removeAllRanges()
}

async function saveHighlightWithComment({ color, comment }) {
  const { blockId, quote } = highlightState.value
  if (!blockId || !quote) return
  await noteBlockStore.addAnnotation({
    scope: noteScope.value,
    blockId,
    range: { startOffset: 0, endOffset: quote.length, quote },
    color,
    comment
  })
  highlightState.value = { active: false, blockId: '', quote: '', rect: null }
  window.getSelection?.()?.removeAllRanges()
}

function dismissHighlightToolbar() {
  highlightState.value = { active: false, blockId: '', quote: '', rect: null }
  window.getSelection?.()?.removeAllRanges()
}

async function restoreTrashedBlock(id) {
  await noteBlockStore.restoreTrashedBlock({
    scope: noteScope.value,
    userBlockId: id
  })
}

async function purgeExpiredTrash() {
  await noteBlockStore.purgeTrash(noteScope.value.userId)
}

function openTrashBin() {
  trashBinOpen.value = true
}

function closeTrashBin() {
  trashBinOpen.value = false
}

watch(
  [() => props.guide?.examCode, () => props.guide?.pointId],
  () => {
    editingItemId.value = ''
    noteFeedback.value = ''
  }
)

const chapterPointCount = computed(() => props.chapter?.points?.length || props.chapter?.pointCount || 0)

const totalPointCount = computed(() => {
  return props.chapters.reduce((sum, chapter) => sum + Number(chapter.pointCount || chapter.points?.length || 0), 0)
})

const hasRelatedQuestions = computed(() => props.relatedQuestions.length > 0)
const hasGuideContent = computed(() => Boolean(String(props.guide?.contentMarkdown || '').trim()))
const guideTitle = computed(() => String(props.guide?.title || '').trim())
const guideSummary = computed(() => String(props.guide?.summary || '').trim())
const resolvedKindLabelMap = {
  subject: '学科总览',
  chapter: '章节导读',
  point: '考点讲解'
}
const guideSourceHint = computed(() => {
  if (props.guideLoading && !hasGuideContent.value) {
    return '正在拉取当前节点的已发布讲解内容。'
  }

  if (props.guideError) {
    return '讲解内容加载失败，请稍后重试或前往讲解工作台检查发布状态。'
  }

  if (!hasGuideContent.value) {
    return '当前节点还没有已发布讲解，可在讲解工作台补录后回到这里查看。'
  }

  if (props.hasExactMatch) {
    return `当前展示的是该节点的${resolvedKindLabelMap[props.resolvedKind] || '讲解内容'}。`
  }

  if (props.resolvedKind) {
    return `当前节点暂无精确讲解，已自动回退到${resolvedKindLabelMap[props.resolvedKind] || props.resolvedKind}。`
  }

  return ''
})

const panelTitle = computed(() => {
  if (guideTitle.value) return guideTitle.value
  if (props.point) return props.point.name
  if (props.chapter) return `${props.chapter.displayName || props.chapter.name} · 章节导读`
  return `${props.subjectName} · 学习导览`
})

const panelSubtitle = computed(() => {
  if (guideSummary.value) {
    return guideSourceHint.value ? `${guideSummary.value} · ${guideSourceHint.value}` : guideSummary.value
  }

  if (props.point) {
    return guideSourceHint.value || `${props.point.pointId} · 更适合沉下心来建立稳定判断`
  }
  if (props.chapter) {
    return guideSourceHint.value || `${chapterPointCount.value} 个考点待串联 · ${props.chapter.focus || '先把章节主线搭起来'}`
  }
  return guideSourceHint.value || `${props.chapters.length} 个章节可进入 · 先从知识树而不是题量开始`
})

const importanceLevel = computed(() => {
  if (props.point) {
    if (props.point.pointId === 'UNASSIGNED') return 3
    return hasGuideContent.value ? 5 : 4
  }

  if (props.chapter) {
    if (hasGuideContent.value || props.chapter.focus) return 5
    return chapterPointCount.value >= 4 ? 5 : 4
  }

  return 4
})

const importanceHelper = computed(() => {
  if (props.point) {
    if (props.point.pointId === 'UNASSIGNED') return '当前更适合先补清概念归属，再逐步完善题目标签。'
    return hasGuideContent.value ? '已有已发布讲解，更适合精读和做笔记。' : '先把定义、场景和误区讲透，再回到题目里验证。'
  }

  if (props.chapter) {
    return hasGuideContent.value || props.chapter.focus ? '章节主线清晰，适合先整体读一遍，再逐个点突破。' : '按 syllabus 顺序推进，阅读体验会更顺。'
  }

  return hasGuideContent.value ? '当前已存在已发布学科导读，可先整体浏览再决定切入顺序。' : '先建立整门课知识图，再选择一个章节深入。'
})

const learningPosition = computed(() => {
  if (props.point) {
    return {
      value: '单点突破',
      helper: '把一个知识点讲透，形成稳定判断。'
    }
  }

  if (props.chapter) {
    return {
      value: '章节串联',
      helper: '先把多个考点放进同一条主线里理解。'
    }
  }

  return {
    value: '全局建图',
    helper: '先理解整门课的章节结构，再决定切入顺序。'
  }
})

const quickStats = computed(() => {
  return [
    {
      label: '考点数',
      value: String(props.point ? 1 : props.chapter ? chapterPointCount.value : totalPointCount.value),
      helper: props.point ? '先沉下心吃透当前单点。' : props.chapter ? '本章适合先顺着主线读下去。' : '从章节总览进入，会更像看教辅书。',
      icon: 'points',
      kind: 'numeric'
    },
    {
      label: '重点星级',
      value: formatStarRating(importanceLevel.value),
      helper: importanceHelper.value,
      icon: 'stars',
      kind: 'stars'
    },
    {
      label: '学习定位',
      value: learningPosition.value.value,
      helper: learningPosition.value.helper,
      icon: 'route',
      kind: 'text'
    }
  ]
})

const lectureLeadTitle = computed(() => {
  if (hasGuideContent.value) return '先顺着正文阅读，再结合知识脉络回看结构'
  if (props.guideLoading) return '正在加载当前节点的讲解内容'
  if (props.guideError) return '讲解内容暂时无法显示'
  return '当前节点暂未发布讲解'
})

const lectureLeadText = computed(() => {
  if (guideSummary.value) {
    return guideSourceHint.value ? `${guideSummary.value} ${guideSourceHint.value}` : guideSummary.value
  }

  if (hasGuideContent.value) {
    return guideSourceHint.value || '当前正文已发布，可先完整阅读，再回看知识脉络和练题入口。'
  }

  return guideSourceHint.value || '这里暂时还没有可阅读的正文内容。'
})

const lectureLeadItems = computed(() => {
  if (hasGuideContent.value) {
    return [
      '先完整通读已发布正文，再回看章节位置和知识脉络。',
      '如果正文引用了上级导读，优先理解当前回退层级的结构提示。',
      '学完后可直接切到练题矩阵，用题目验证理解。'
    ]
  }

  return [
    '发布完成后，这里会直接展示对应节点的 Markdown 正文。',
    '下方知识脉络仍可帮助你确认当前节点在整棵目录树中的位置。',
    hasRelatedQuestions.value ? '如果想继续推进，可以先切到练题矩阵刷题。' : '当前节点暂无可练题目，可先切换到其他章节或考点。'
  ]
})

const knowledgeOutlineMarkdown = computed(() => {
  if (props.point) {
    const chapterPoints = props.chapter?.points || []
    if (!chapterPoints.length) {
      return `- **当前考点**：\`${props.point.pointId}\` ${props.point.name}`
    }

    return chapterPoints
      .map((entry) => {
        const prefix = entry.id === props.point.id ? '**当前：** ' : ''
        return `- ${prefix}\`${entry.pointId}\` ${entry.name}`
      })
      .join('\n')
  }

  if (props.chapter) {
    const chapterPoints = props.chapter?.points || []
    if (!chapterPoints.length) {
      return '- 当前章节暂时还没有可展示的考点。'
    }

    return chapterPoints.map((entry) => `- \`${entry.pointId}\` ${entry.name}`).join('\n')
  }

  if (!props.chapters.length) {
    return '- 当前学科暂时还没有可展示的章节。'
  }

  return props.chapters
    .map((entry) => {
      const focusText = entry.focus ? `：${entry.focus}` : ''
      return `- **${entry.displayName || entry.name}**${focusText}`
    })
    .join('\n')
})

const outlineMarkdown = computed(() => {
  return `
## 知识脉络

${knowledgeOutlineMarkdown.value}
`
})

const emptyStateTitle = computed(() => {
  if (props.guideLoading) return '正在获取讲解内容'
  if (props.guideError) return '讲解内容加载失败'
  return '当前节点暂未发布讲解'
})

const emptyStateText = computed(() => {
  if (props.guideLoading) {
    return '系统正在拉取当前节点的已发布讲解，请稍候。'
  }

  if (props.guideError) {
    return props.guideError || '请稍后重试，或前往讲解工作台检查该节点是否已发布。'
  }

  return '这里不会再展示组件内置的默认正文。待讲解工作台发布对应 Markdown 后，这里会自动显示正式内容。'
})

function resolveGuideStatIcon(icon) {
  const key = String(icon || '').trim()
  return GUIDE_STAT_ICONS[key] || GUIDE_STAT_ICONS.route
}

function formatStarRating(level) {
  const normalized = Math.max(0, Math.min(5, Number(level) || 0))
  return `${'★'.repeat(normalized)}${'☆'.repeat(5 - normalized)}`
}
</script>

<template>
  <section class="guide-panel">
    <header class="guide-hero learn-glass-card learn-accent-panel">
      <span class="guide-eyebrow learn-eyebrow">知识点讲解</span>
      <h3>{{ panelTitle }}</h3>
      <p>{{ panelSubtitle }}</p>
    </header>

    <div class="guide-stats">
      <article v-for="item in quickStats" :key="item.label" class="guide-stat-card learn-glass-card">
        <div class="guide-stat-copy">
          <small>{{ item.label }}</small>
          <strong :class="['guide-stat-value', `is-${item.kind}`]">{{ item.value }}</strong>
          <p>{{ item.helper }}</p>
        </div>
        <span class="guide-stat-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24">
            <template v-for="(shape, index) in resolveGuideStatIcon(item.icon)" :key="`${item.label}-${index}`">
              <circle v-if="shape.tag === 'circle'" v-bind="shape.attrs" />
              <path v-else v-bind="shape.attrs" />
            </template>
          </svg>
        </span>
      </article>
    </div>

    <section class="guide-callout learn-glass-card" aria-label="讲师导读">
      <div class="guide-callout-icon" aria-hidden="true">💡</div>
      <div class="guide-callout-copy">
        <small>讲师导读</small>
        <h4>{{ lectureLeadTitle }}</h4>
        <p>{{ lectureLeadText }}</p>
        <ul>
          <li v-for="item in lectureLeadItems" :key="item">{{ item }}</li>
        </ul>
      </div>
    </section>

    <article
      v-if="hasGuideContent"
      class="guide-content learn-glass-panel prose prose-slate max-w-none markdown-content"
    >
      <div v-if="guideSourceHint" class="guide-source-hint">{{ guideSourceHint }}</div>

      <div class="guide-note-status" role="status">
        <span v-if="!canTakeNotes" class="guide-note-hint">
          登录并进入具体知识点后可开启个人 Fork 编辑、划词高亮与回收站。
        </span>
        <span v-else class="guide-note-hint">
          本块支持 hover 右上角工具条：编辑 / 插入下方 / 隐藏，非编辑态下选中文本可加 4 色高亮。
        </span>
        <button
          v-if="canTakeNotes"
          type="button"
          class="guide-note-chip"
          @click="openTrashBin"
        >
          回收站 · {{ trashItems.length }}
        </button>
      </div>

      <div v-if="hiddenCount > 0" class="guide-hidden-summary">
        已隐藏 {{ hiddenCount }} 块官方内容（仅本账号视图）
      </div>

      <div v-if="noteFeedback" class="guide-note-feedback">{{ noteFeedback }}</div>

      <GuideBlock
        v-for="item in viewItems"
        :key="keyForItem(item)"
        :item="item"
        :annotations="annotations"
        :is-editing="editingItemId === keyForItem(item)"
        :can-edit="canTakeNotes && item.kind !== 'hidden-placeholder'"
        @request-edit="handleEdit"
        @request-insert="handleInsert"
        @request-hide="handleHide"
        @request-restore-hidden="handleRestoreHidden"
        @request-restore-official="handleRestoreOfficial"
        @request-trash="handleTrash"
        @request-highlight="handleHighlightRequest"
        @save="handleSave"
        @cancel-edit="handleCancelEdit"
      />
    </article>

    <section v-else class="guide-empty learn-inline-state" aria-live="polite">
      <span class="guide-empty-badge">暂无正文</span>
      <h4>{{ emptyStateTitle }}</h4>
      <p>{{ emptyStateText }}</p>
    </section>

    <HighlightToolbar
      :active="highlightState.active"
      :rect="highlightState.rect"
      @select-color="applyHighlightColor"
      @save-comment="saveHighlightWithComment"
      @dismiss="dismissHighlightToolbar"
    />

    <TrashBinPanel
      :items="trashItems"
      :open="trashBinOpen"
      @close="closeTrashBin"
      @restore="restoreTrashedBlock"
      @purge="purgeExpiredTrash"
    />

    <article class="guide-content guide-outline learn-glass-panel prose prose-slate max-w-none markdown-content" v-html="renderMarkdown(outlineMarkdown)"></article>

    <footer class="guide-footer">
      <div class="guide-divider" aria-hidden="true"></div>
      <button type="button" class="guide-action-btn learn-btn learn-btn-primary" :disabled="!hasRelatedQuestions" @click="emit('open-practice')">
        <span class="guide-action-text">
          {{ hasRelatedQuestions ? '🎯 当前知识点已学完，去刷题测试' : '🎯 当前知识点暂无可刷题内容' }}
        </span>
        <span class="guide-action-arrow" aria-hidden="true">→</span>
      </button>
    </footer>
  </section>
</template>

<style scoped>
.guide-panel {
  display: grid;
  gap: 1.25rem;
  width: 100%;
  max-width: 64rem;
  margin-inline: auto;
  padding-bottom: 0.35rem;
}

.guide-hero {
  display: grid;
  gap: 0.34rem;
  padding: 1rem 1.05rem;
}

.guide-eyebrow {
  letter-spacing: 0.04em;
}

.guide-hero h3 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 1.24rem;
  letter-spacing: -0.035em;
}

.guide-hero p {
  margin: 0;
  color: var(--learn-text-body);
  font-size: 0.92rem;
  line-height: 1.75;
}

.guide-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0;
  padding: 0.85rem 0;
  border-top: 1px solid rgba(226, 232, 240, 0.78);
  border-bottom: 1px solid rgba(226, 232, 240, 0.78);
}

.guide-stat-card {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.9rem;
  min-height: 7rem;
  padding: 0.2rem 1.15rem;
  border: 0;
  border-radius: 0;
  background: transparent;
  box-shadow: none;
  backdrop-filter: none;
}

.guide-stat-card + .guide-stat-card {
  border-left: 1px solid rgba(148, 163, 184, 0.22);
}

.guide-stat-copy {
  display: grid;
  gap: 0.34rem;
  min-width: 0;
}

.guide-stat-copy small {
  color: var(--learn-text-muted);
  font-size: 0.74rem;
}

.guide-stat-value {
  color: var(--learn-text-strong);
  line-height: 1.05;
}

.guide-stat-value.is-numeric {
  font-size: 2.15rem;
  font-weight: 800;
  letter-spacing: -0.05em;
}

.guide-stat-value.is-stars {
  font-size: 1.18rem;
  font-weight: 800;
  letter-spacing: 0.16em;
}

.guide-stat-value.is-text {
  font-size: 1.08rem;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.guide-stat-copy p {
  margin: 0;
  color: var(--learn-text-body);
  font-size: 0.82rem;
  line-height: 1.68;
}

.guide-stat-icon {
  width: 2rem;
  height: 2rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: rgba(37, 99, 235, 0.72);
}

.guide-stat-card:nth-child(2) .guide-stat-icon {
  color: rgba(217, 119, 6, 0.78);
}

.guide-stat-card:nth-child(3) .guide-stat-icon {
  color: rgba(5, 150, 105, 0.76);
}

.guide-stat-icon svg {
  width: 1.36rem;
  height: 1.36rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.guide-callout {
  display: flex;
  align-items: flex-start;
  gap: 0.95rem;
  padding: 1rem 0;
  border-top: 1px solid rgba(226, 232, 240, 0.78);
  border-bottom: 1px solid rgba(226, 232, 240, 0.78);
  border-right: 0;
  border-left: 0;
  border-radius: 0;
  background: transparent;
  box-shadow: none;
  backdrop-filter: none;
}

.guide-callout-icon {
  flex-shrink: 0;
  width: 1.9rem;
  height: 1.9rem;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 1.08rem;
}

.guide-callout-copy {
  display: grid;
  gap: 0.36rem;
}

.guide-callout-copy small {
  color: var(--learn-primary);
  font-size: 0.76rem;
  font-weight: 700;
  letter-spacing: 0.06em;
}

.guide-callout-copy h4 {
  margin: 0;
  color: #0f172a;
  font-size: 1.02rem;
}

.guide-callout-copy p {
  margin: 0;
  color: var(--learn-text-body);
  font-size: 0.9rem;
  line-height: 1.8;
}

.guide-callout-copy ul {
  margin: 0.15rem 0 0;
  padding-left: 1.1rem;
  display: grid;
  gap: 0.32rem;
}

.guide-callout-copy li {
  color: var(--learn-text-body);
  font-size: 0.86rem;
  line-height: 1.72;
}

.guide-content {
  padding: 2.25rem 2.5rem 2.4rem;
}

.guide-empty {
  display: grid;
  gap: 0.65rem;
  padding: 1.65rem 1.75rem;
}

.guide-empty-badge {
  width: fit-content;
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.34rem 0.68rem;
  background: #e2e8f0;
  color: #334155;
  font-size: 0.76rem;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.guide-empty h4 {
  margin: 0;
  color: #0f172a;
  font-size: 1.05rem;
}

.guide-empty p {
  margin: 0;
  color: var(--learn-text-body);
  font-size: 0.94rem;
  line-height: 1.85;
}

.guide-content.prose {
  max-width: none;
}

.guide-source-hint {
  margin: 0 0 0.85rem;
  padding: 0.6rem 0.85rem;
  border-radius: 12px;
  background: rgba(37, 99, 235, 0.08);
  color: #1d4ed8;
  font-size: 0.85rem;
  line-height: 1.65;
}

.guide-note-status {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
  flex-wrap: wrap;
  margin-bottom: 0.85rem;
  padding: 0.55rem 0.85rem;
  border-radius: 12px;
  background: rgba(226, 232, 240, 0.5);
}

.guide-note-hint {
  color: #334155;
  font-size: 0.82rem;
  line-height: 1.6;
}

.guide-note-chip {
  border: 0;
  padding: 0.3rem 0.85rem;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.15);
  color: #1d4ed8;
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}

.guide-note-chip:hover {
  background: rgba(37, 99, 235, 0.25);
}

.guide-hidden-summary {
  margin: 0 0 0.85rem;
  padding: 0.45rem 0.8rem;
  border-radius: 10px;
  background: rgba(250, 204, 21, 0.18);
  color: #92400e;
  font-size: 0.82rem;
}

.guide-note-feedback {
  margin: 0 0 0.85rem;
  padding: 0.5rem 0.85rem;
  border-radius: 10px;
  background: rgba(217, 119, 6, 0.14);
  color: #92400e;
  font-size: 0.82rem;
}

.guide-outline :deep(h2) {
  margin-top: 0;
}

.guide-content :deep(h2) {
  margin: 0 0 1rem;
  color: #0f172a;
  font-size: 1.42rem;
  font-weight: 800;
  letter-spacing: -0.03em;
  line-height: 1.4;
}

.guide-content :deep(h3) {
  margin: 1.7rem 0 0.8rem;
  color: #0f172a;
  font-size: 1.08rem;
  font-weight: 700;
  letter-spacing: -0.01em;
}

.guide-content :deep(p) {
  margin: 0 0 1rem;
  color: var(--learn-text-body);
  font-size: 1.02rem;
  line-height: 1.95;
}

.guide-content :deep(ul),
.guide-content :deep(ol) {
  margin: 0.8rem 0 1rem;
  padding-left: 1.3rem;
}

.guide-content :deep(li) {
  color: var(--learn-text-body);
  font-size: 0.98rem;
  line-height: 1.9;
  margin-bottom: 0.36rem;
}

.guide-content :deep(strong) {
  color: #0f172a;
}

.guide-content :deep(code) {
  font-size: 0.92em;
}

.guide-content :deep(p code),
.guide-content :deep(li code) {
  padding: 0.12rem 0.4rem;
  border-radius: 999px;
  background: #eef2ff;
  color: #1d4ed8;
}

.guide-content :deep(pre) {
  margin: 1.15rem 0 1.35rem;
  padding: 1.05rem 1.15rem;
  border-radius: 20px;
  background: #0f172a;
  color: #e2e8f0;
  overflow-x: auto;
}

.guide-content :deep(pre code) {
  padding: 0;
  background: transparent;
  color: inherit;
  border-radius: 0;
  font-size: 0.92rem;
  line-height: 1.8;
}

.guide-footer {
  display: grid;
  gap: 1rem;
}

.guide-divider {
  width: 100%;
  border-top: 1px solid #e2e8f0;
}

.guide-action-btn {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  border-radius: 24px;
  padding: 1.05rem 1.3rem;
}

.guide-action-btn:disabled {
  color: var(--learn-text-body);
}

.guide-action-text {
  text-align: left;
  font-size: 0.98rem;
  font-weight: 700;
  line-height: 1.7;
}

.guide-action-arrow {
  flex-shrink: 0;
  font-size: 1.2rem;
  line-height: 1;
}

@media (max-width: 900px) {
  .guide-content {
    padding: 1.9rem 1.75rem 2rem;
  }
}

@media (max-width: 640px) {
  .guide-stats {
    grid-template-columns: 1fr;
  }

  .guide-stat-card {
    min-height: auto;
    padding: 0.85rem 0;
  }

  .guide-stat-card:first-child {
    padding-top: 0;
  }

  .guide-stat-card + .guide-stat-card {
    border-left: 0;
    border-top: 1px solid rgba(148, 163, 184, 0.22);
  }

  .guide-callout {
    padding: 1rem 0;
  }

  .guide-content {
    padding: 1.5rem 1.15rem 1.7rem;
  }

  .guide-action-btn {
    padding: 0.96rem 1rem;
  }

  .guide-action-text {
    font-size: 0.92rem;
  }
}

@media (max-width: 420px) {
  .guide-hero p,
  .guide-callout-copy p,
  .guide-callout-copy li {
    font-size: 0.84rem;
  }

  .guide-content :deep(h2) {
    font-size: 1.22rem;
  }

  .guide-content :deep(h3) {
    font-size: 1rem;
  }

  .guide-content :deep(p),
  .guide-content :deep(li) {
    font-size: 0.92rem;
  }
}
</style>
