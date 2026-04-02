<script setup>
/**
 * QuestionDrawerHeader
 * 抽屉顶部栏，负责题号、错题星标、结果态展示与关闭动作。
 */
import { computed } from 'vue'
import { getQuestionStatusLabel, getQuestionStatusToneClass } from '../../utils/questionStatus'
const props = defineProps({
  question: {
    type: Object,
    default: null
  },
  selectedTag: {
    type: String,
    default: 'unanswered'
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

const emit = defineEmits(['close', 'toggle-wrong', 'require-login'])

function handleToggleWrong() {
  // 错题本入口放在头部，但登录校验仍在组件边界完成，避免外层每次都重复判断。
  if (!props.isLoggedIn) {
    emit('require-login')
    return
  }
  emit('toggle-wrong')
}

const statusLabel = computed(() => getQuestionStatusLabel(props.selectedTag))
const statusToneClass = computed(() => getQuestionStatusToneClass(props.selectedTag, 'status'))
const wrongToggleLabel = computed(() => (props.isWrongCollected ? '移出错题本' : '加入错题本'))
</script>

<template>
  <header class="drawer-head">
    <div class="head-title">
      <h2>{{ question ? `第 ${question.id} 题` : '题目详情' }}</h2>
    </div>
    <div class="head-tools" v-if="question">
      <span class="status-badge" :class="statusToneClass">{{ statusLabel }}</span>
      <button
        class="collect-star wrong-toggle-btn"
        :class="{ active: isWrongCollected, pop: starPop, locked: !isLoggedIn }"
        :title="isLoggedIn ? wrongToggleLabel : '登录后可管理错题本'"
        @click="handleToggleWrong"
      >
        {{ wrongToggleLabel }}
      </button>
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
  border-bottom: 1px solid #f1f5f9;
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

.wrong-toggle-btn {
  min-width: 6.25rem;
  border: none;
  border-radius: 999px;
  background: #f8fafc;
  color: #475569;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s ease;
  padding: 0.34rem 0.78rem;
  font-size: 0.76rem;
  font-weight: 700;
  line-height: 1.1;
}

.wrong-toggle-btn:hover {
  background: #e2e8f0;
  color: #334155;
}

.wrong-toggle-btn.active {
  background: #fef2f2;
  color: #ef4444;
}

.wrong-toggle-btn.locked {
  opacity: 0.82;
}

.wrong-toggle-btn.pop {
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
  border: none;
  border-radius: 999px;
  padding: 0.34rem 0.72rem;
  background: #f1f5f9;
  color: #475569;
  cursor: pointer;
  transition: all 0.2s ease;
}

.close-btn:hover {
  background: #e2e8f0;
  color: #334155;
}

.head-tools {
  display: flex;
  align-items: center;
  gap: 0.45rem;
}

.status-badge {
  border: none;
  border-radius: 999px;
  padding: 0.24rem 0.62rem;
  font-size: 0.76rem;
  font-weight: 700;
  line-height: 1.1;
}

.status-badge.status-unanswered {
  background: #f1f5f9;
  color: #475569;
}

.status-badge.status-answered {
  background: #eff6ff;
  color: #1d4ed8;
}

.status-badge.status-correct {
  background: #f0fdf4;
  color: #16a34a;
}

.status-badge.status-wrong {
  background: #fef2f2;
  color: #ef4444;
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

}
</style>
