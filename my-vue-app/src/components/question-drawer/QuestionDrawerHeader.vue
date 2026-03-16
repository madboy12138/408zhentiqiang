<script setup>
/**
 * QuestionDrawerHeader
 * 抽屉顶部栏，负责题号、错题星标、标签切换与关闭动作。
 */
const props = defineProps({
  question: {
    type: Object,
    default: null
  },
  selectedTag: {
    type: String,
    default: '未做'
  },
  isWrongCollected: {
    type: Boolean,
    default: false
  },
  starPop: {
    type: Boolean,
    default: false
  },
  isLoggedIn: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['close', 'toggle-wrong', 'apply-tag', 'require-login'])

function handleToggleWrong() {
  if (!props.isLoggedIn) {
    emit('require-login')
    return
  }
  emit('toggle-wrong')
}

function handleApplyTag(tag) {
  if (!props.isLoggedIn) {
    emit('require-login')
    return
  }
  emit('apply-tag', tag)
}
</script>

<template>
  <header class="drawer-head">
    <div class="head-title">
      <h2>{{ question ? `第 ${question.id} 题` : '题目详情' }}</h2>
      <button
        v-if="question"
        class="collect-star"
        :class="{ active: isWrongCollected, pop: starPop, locked: !isLoggedIn }"
        :title="isLoggedIn ? (isWrongCollected ? '取消错题收录' : '收录到错题多刷') : '登录后可管理错题多刷'"
        @click="handleToggleWrong"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 3.2l2.77 5.62 6.2.9-4.49 4.38 1.06 6.17L12 17.35 6.46 20.27l1.06-6.17L3.03 9.72l6.2-.9L12 3.2z" />
        </svg>
      </button>
    </div>
    <div class="head-tools" v-if="question">
      <div class="tag-group compact" :class="{ locked: !isLoggedIn }">
        <button :class="['tag-btn', 'tone-learned', { active: selectedTag === '熟练', locked: !isLoggedIn }]" @click="handleApplyTag('熟练')">熟练</button>
        <button :class="['tag-btn', 'tone-fuzzy', { active: selectedTag === '模糊', locked: !isLoggedIn }]" @click="handleApplyTag('模糊')">模糊</button>
        <button :class="['tag-btn', 'tone-wrong', { active: selectedTag === '不会', locked: !isLoggedIn }]" @click="handleApplyTag('不会')">不会</button>
        <button :class="['tag-btn', 'tone-unseen', { active: selectedTag === '未做', locked: !isLoggedIn }]" @click="handleApplyTag('未做')">未做</button>
      </div>
      <button class="close-btn" @click="emit('close')">关闭</button>
    </div>
    <button v-else class="close-btn" @click="emit('close')">关闭</button>
  </header>
</template>

<style scoped>
.drawer-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.9rem 1rem;
  border-bottom: 1px solid #e2e8f0;
  gap: 0.6rem;
}

.drawer-head h2 {
  margin: 0;
  font-size: 1.05rem;
}

.head-title {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}

.collect-star {
  width: 1.8rem;
  height: 1.8rem;
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  background: #ffffff;
  color: #94a3b8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s ease;
}

.collect-star svg {
  width: 0.95rem;
  height: 0.95rem;
  fill: currentColor;
}

.collect-star:hover {
  border-color: #f59e0b;
  color: #d97706;
}

.collect-star.active {
  border-color: #f59e0b;
  background: #fff7ed;
  color: #d97706;
}

.collect-star.locked {
  border-style: dashed;
}

.collect-star.pop {
  animation: star-pop 0.24s ease-out;
}

@keyframes star-pop {
  0% {
    transform: scale(1);
  }
  45% {
    transform: scale(1.22);
  }
  100% {
    transform: scale(1);
  }
}

.close-btn {
  border: 1px solid #d1d5db;
  border-radius: 6px;
  padding: 0.25rem 0.55rem;
  background: #fff;
  cursor: pointer;
}

.head-tools {
  display: flex;
  align-items: center;
  gap: 0.45rem;
}

.tag-group {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.tag-group.compact {
  gap: 0.28rem;
  padding: 0.18rem;
  border: 1px solid rgba(203, 213, 225, 0.65);
  border-radius: 999px;
  background: rgba(248, 250, 252, 0.78);
  backdrop-filter: blur(4px);
}

.tag-group.compact.locked {
  border-style: dashed;
}

.tag-btn {
  border: 1px solid #dbe3ee;
  background: rgba(255, 255, 255, 0.72);
  color: #334155;
  border-radius: 999px;
  padding: 0.18rem 0.52rem;
  font-size: 0.76rem;
  transition: all 0.2s ease;
}

.tag-btn.locked {
  border-style: dashed;
}

.tag-btn:hover {
  border-color: #94a3b8;
}

.tag-btn.active {
  border-color: #2563eb;
  background: rgba(37, 99, 235, 0.92);
  color: #fff;
}

.tag-btn.tone-learned.active {
  border-color: #86efac;
  background: var(--status-learned-bg);
  color: var(--status-learned-text);
}

.tag-btn.tone-fuzzy.active {
  border-color: #fdba74;
  background: var(--status-fuzzy-bg);
  color: var(--status-fuzzy-text);
}

.tag-btn.tone-wrong.active {
  border-color: #fca5a5;
  background: var(--status-wrong-bg);
  color: var(--status-wrong-text);
}

@media (max-width: 560px) {
  .drawer-head {
    align-items: flex-start;
    flex-direction: column;
  }

  .head-title {
    width: 100%;
    justify-content: space-between;
  }

  .head-tools {
    width: 100%;
    justify-content: space-between;
  }

  .tag-group.compact {
    max-width: 100%;
    overflow-x: auto;
    scrollbar-width: thin;
  }
}
</style>
