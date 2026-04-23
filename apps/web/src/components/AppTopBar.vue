<script setup>
import ExamCountdownBadge from './countdown/ExamCountdownBadge.vue'

/**
 * AppTopBar
 * 顶部导航栏组件，负责工作区切换与用户登录区交互。
 */
const props = defineProps({
  workspaceMode: {
    type: String,
    default: 'mockExam'
  },
  showCurrentExamEntry: {
    type: Boolean,
    default: true
  },
  showSpecialPracticeTab: {
    type: Boolean,
    default: false
  },
  showWorkspaceNav: {
    type: Boolean,
    default: true
  },
  showUserActions: {
    type: Boolean,
    default: true
  },
  isLoggedIn: {
    type: Boolean,
    default: false
  },
  userName: {
    type: String,
    default: ''
  },
  userAvatar: {
    type: String,
    default: ''
  },
  examTitle: {
    type: String,
    default: ''
  },
  examCode: {
    type: String,
    default: ''
  }
})

const emit = defineEmits([
  'update:workspaceMode',
  'login-click',
  'logout-click',
  'change-avatar-click',
  'change-subject-click'
])

function switchMode(mode) {
  emit('update:workspaceMode', mode)
}
</script>

<template>
  <header class="topbar">
    <h1 class="brand-title" :aria-label="examTitle ? `${examTitle}真题墙` : 'zhentiqiang'">
      <span class="brand-decor">&lt;</span>
      <span class="brand-core">
        <span class="brand-number">{{ examTitle || 'zhentiqiang' }}</span>
        <span v-if="examTitle" class="brand-text">真题墙</span>
      </span>
      <span class="brand-decor">/&gt;</span>
      <span class="brand-caret" aria-hidden="true"></span>
    </h1>

    <nav v-if="showWorkspaceNav" class="segmented-nav" aria-label="主导航">
      <button
        v-if="showSpecialPracticeTab"
        type="button"
        class="nav-tab"
        :class="{ active: workspaceMode === 'specialPractice' }"
        :aria-current="workspaceMode === 'specialPractice' ? 'page' : undefined"
        @click="switchMode('specialPractice')"
      >
        专项训练
      </button>
      <button
        type="button"
        class="nav-tab"
        :class="{ active: workspaceMode === 'mockExam' }"
        :aria-current="workspaceMode === 'mockExam' ? 'page' : undefined"
        @click="switchMode('mockExam')"
      >
        真题模考
      </button>
      <button
        type="button"
        class="nav-tab"
        :class="{ active: workspaceMode === 'wrongBook' }"
        :aria-current="workspaceMode === 'wrongBook' ? 'page' : undefined"
        @click="switchMode('wrongBook')"
      >
        错题中心
      </button>
    </nav>

    <div class="top-actions">
      <ExamCountdownBadge v-if="examCode" :exam-code="examCode" class="topbar-countdown" />
      <template v-if="showUserActions">
        <button v-if="!isLoggedIn" type="button" class="login-link" @click="emit('login-click')">登录</button>
        <div v-else class="user-actions">
        <button
          v-if="showCurrentExamEntry"
          type="button"
          class="current-exam-link"
          :title="examTitle ? `当前科目：${examTitle}` : '当前科目'"
          @click="emit('change-subject-click')"
        >
          换科目
        </button>
        <button type="button" class="user-pill" :title="userName" @click="emit('change-avatar-click')">
          <img :src="userAvatar" :alt="`${userName || '用户'}头像`" class="user-avatar" />
          <span class="user-name">{{ userName }}</span>
        </button>
        <button type="button" class="logout-btn" aria-label="退出登录" title="退出登录" @click="emit('logout-click')">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M14 3h5a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-5" />
            <path d="M10 17l5-5-5-5" />
            <path d="M15 12H3" />
          </svg>
        </button>
        </div>
      </template>
    </div>
  </header>
</template>

<style scoped>
.topbar {
  display: flex;
  align-items: center;
  gap: 1.5rem;
  min-height: 4.2rem;
  padding: 0;
}

.topbar h1 {
  margin: 0;
  font-size: 1.32rem;
  flex-shrink: 0;
}

.brand-title {
  display: inline-flex;
  align-items: baseline;
  gap: 0.16rem;
  color: var(--learn-text-strong);
  font-family: 'Fira Code', 'Courier New', Consolas, Monaco, monospace;
  font-weight: 600;
  letter-spacing: 0.02em;
}

.brand-core {
  display: inline-flex;
  align-items: baseline;
  gap: 0.08rem;
}

.brand-number {
  color: var(--learn-primary);
  font-weight: 800;
}

.brand-text {
  color: var(--learn-text-strong);
}

.brand-decor {
  color: #cbd5e1;
  font-weight: 500;
}

.brand-caret {
  width: 0.65em;
  height: 2px;
  margin-left: 0.08rem;
  background: var(--learn-primary);
  border-radius: 2px;
  animation: caret-blink 1.15s steps(1, end) infinite;
}

@keyframes caret-blink {
  0%,
  46% {
    opacity: 1;
  }
  47%,
  100% {
    opacity: 0;
  }
}

.top-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.75rem;
  margin-left: auto;
  flex: 0 0 auto;
}

.segmented-nav {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  min-width: 0;
  flex: 0 1 auto;
  padding: 0.35rem;
  background: var(--learn-panel-bg-solid, rgba(255, 255, 255, 0.8));
  border: 1px solid var(--learn-line-soft, #e2e8f0);
  border-radius: 999px;
  box-shadow: var(--learn-panel-shadow-soft, 0 4px 6px -1px rgba(0, 0, 0, 0.05));
  backdrop-filter: blur(18px);
}

.nav-tab {
  position: relative;
  min-height: 36px;
  padding: 0.5rem 1.4rem;
  border: none;
  background: transparent;
  color: var(--learn-text-body);
  font-size: 0.95rem;
  line-height: 1.1;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  cursor: pointer;
  font-weight: 700;
  border-radius: 999px;
}

.nav-tab:hover:not(.active) {
  color: var(--learn-text-strong);
  background: rgba(226, 232, 240, 0.4);
}

.nav-tab.active {
  color: #ffffff;
  font-weight: 800;
  background: linear-gradient(135deg, #3b82f6 0%, #1d4ed8 100%);
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.25), inset 0 1px 1px rgba(255, 255, 255, 0.3);
  transform: scale(1.02);
}

.login-link {
  display: inline-flex;
  align-items: center;
  gap: 0.36rem;
  font-size: 0.82rem;
  color: var(--learn-text-body);
  font-weight: 700;
  letter-spacing: 0.01em;
  border: 1px solid var(--learn-line-soft);
  border-radius: 999px;
  padding: 0.24rem 0.62rem 0.24rem 0.28rem;
  background: var(--learn-panel-bg-solid);
  box-shadow: var(--learn-panel-shadow-soft);
  transition: all 0.2s ease;
  cursor: pointer;
  backdrop-filter: blur(18px);
}

.login-link::before {
  content: '';
  width: 1.35rem;
  height: 1.35rem;
  border-radius: 999px;
  background: #e2e8f0;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8);
}

.login-link:hover {
  border-color: rgba(191, 219, 254, 0.88);
  color: var(--learn-primary-strong);
  background: linear-gradient(180deg, rgba(239, 246, 255, 0.84) 0%, rgba(224, 231, 255, 0.74) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.76),
    0 12px 22px rgba(96, 165, 250, 0.12);
}

.user-actions {
  display: inline-flex;
  align-items: center;
  gap: 0.6rem;
}

.current-exam-link {
  display: inline-flex;
  align-items: center;
  height: 2.4rem;
  padding: 0 1.1rem;
  border: 1px solid rgba(37, 99, 235, 0.15);
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.06);
  color: var(--learn-primary-strong, #1d4ed8);
  font-size: 0.88rem;
  font-weight: 800;
  cursor: pointer;
  transition: all 0.25s ease;
  backdrop-filter: blur(18px);
  white-space: nowrap;
}

.current-exam-link:hover {
  background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  border-color: transparent;
  box-shadow: 0 6px 16px rgba(37, 99, 235, 0.25);
  transform: translateY(-2px);
}

.user-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  height: 2.4rem;
  border: 1px solid var(--learn-line-soft);
  border-radius: 999px;
  padding: 0.2rem 1rem 0.2rem 0.2rem;
  background: var(--learn-panel-bg-solid);
  cursor: pointer;
  transition: all 0.25s ease;
  box-shadow: var(--learn-panel-shadow-soft);
  backdrop-filter: blur(18px);
}

.user-pill:hover {
  border-color: rgba(191, 219, 254, 0.88);
  background: linear-gradient(180deg, rgba(239, 246, 255, 0.84) 0%, rgba(224, 231, 255, 0.74) 100%);
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(15, 23, 42, 0.05);
}

.user-avatar {
  width: 1.9rem;
  height: 1.9rem;
  border-radius: 999px;
  border: 1px solid #ffffff;
  object-fit: cover;
  background: #e2e8f0;
  box-shadow: 0 2px 6px rgba(0,0,0,0.06);
}

.user-name {
  font-size: 0.85rem;
  color: var(--learn-text-body);
  max-width: 7.2rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 800;
}

.logout-btn {
  width: 2.4rem;
  height: 2.4rem;
  border: 1px solid var(--learn-line-soft);
  border-radius: 999px;
  background: var(--learn-panel-bg-solid);
  color: var(--learn-text-soft);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.25s ease;
  box-shadow: var(--learn-panel-shadow-soft);
}

.logout-btn svg {
  width: 1.1rem;
  height: 1.1rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.logout-btn:hover {
  border-color: #fca5a5;
  color: var(--learn-danger-text);
  background: linear-gradient(180deg, rgba(254, 242, 242, 0.96) 0%, rgba(254, 226, 226, 0.9) 100%);
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(239, 68, 68, 0.12);
}

@media (max-width: 900px) {
  .topbar {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    grid-template-areas:
      'brand user'
      'nav nav';
    align-items: center;
    gap: 0.55rem;
  }

  .brand-title {
    grid-area: brand;
  }

  .top-actions {
    grid-area: user;
    justify-content: flex-end;
    margin-left: 0;
    min-height: 1.9rem;
    width: auto;
  }

  .segmented-nav {
    grid-area: nav;
    width: 100%;
    justify-content: center;
    gap: 0.4rem;
  }

  .nav-tab {
    flex: 1;
    text-align: center;
  }

  .login-link {
    height: 1.9rem;
    padding-top: 0;
    padding-bottom: 0;
  }

  .user-actions {
    align-items: stretch;
  }

  .user-pill {
    height: 1.9rem;
    box-sizing: border-box;
  }
}

@media (max-width: 640px) {
  .brand-title {
    font-size: 1.12rem;
  }

  .current-exam-link {
    padding-left: 0.55rem;
    padding-right: 0.55rem;
    font-size: 0.76rem;
  }

  .segmented-nav {
    gap: 0.25rem;
    padding: 0.25rem;
  }

  .nav-tab {
    font-size: 0.88rem;
    padding-top: 0.4rem;
    padding-bottom: 0.4rem;
  }

  .user-name {
    max-width: 5.6rem;
  }
}
</style>
