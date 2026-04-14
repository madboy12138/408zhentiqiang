<script setup>
/**
 * AppTopBar
 * 顶部导航栏组件，负责工作区切换与用户登录区交互。
 */
const props = defineProps({
  workspaceMode: {
    type: String,
    default: 'practice'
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
  }
})

const emit = defineEmits(['update:workspaceMode', 'login-click', 'logout-click', 'change-avatar-click'])

function switchMode(mode) {
  emit('update:workspaceMode', mode)
}
</script>

<template>
  <header class="topbar">
    <h1 class="brand-title" :aria-label="examTitle ? `${examTitle}真题墙` : '考研真题墙'">
      <span class="brand-decor">&lt;</span>
      <span class="brand-core">
        <span class="brand-number">{{ examTitle || '考研' }}</span>
        <span class="brand-text">真题墙</span>
      </span>
      <span class="brand-decor">/&gt;</span>
      <span class="brand-caret" aria-hidden="true"></span>
    </h1>
    <div class="top-actions">
      <nav class="segmented-nav">
        <button type="button" :class="{ active: workspaceMode === 'practice' }" @click="switchMode('practice')">专项训练</button>
        <button type="button" :class="{ active: workspaceMode === 'mockExam' }" @click="switchMode('mockExam')">真题模考</button>
        <button type="button" :class="{ active: workspaceMode === 'wrongBook' }" @click="switchMode('wrongBook')">错题复盘</button>
      </nav>
      <button v-if="!isLoggedIn" type="button" class="login-link" @click="emit('login-click')">登录</button>
      <div v-else class="user-actions">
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
    </div>
  </header>
</template>

<style scoped>
.topbar {
  display: flex;
  justify-content: flex-start;
  align-items: center;
  gap: 1rem;
  margin-bottom: 0.8rem;
  padding: 0.1rem 0;
}

.topbar h1 {
  margin: 0;
  font-size: 1.35rem;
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
  gap: 0.85rem;
  width: 100%;
}

.segmented-nav {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  padding: 0.22rem;
  border: 1px solid var(--learn-line-soft);
  border-radius: 999px;
  background: var(--learn-panel-bg-solid);
  box-shadow: var(--learn-panel-shadow-soft);
  backdrop-filter: blur(18px);
}

.segmented-nav button {
  font-size: 0.88rem;
  border: none;
  background: transparent;
  color: var(--learn-text-body);
  padding: 0.38rem 0.9rem;
  border-radius: 999px;
  transition: all 0.2s ease;
  cursor: pointer;
  font-weight: 700;
}

.segmented-nav button:hover {
  background: rgba(239, 246, 255, 0.9);
  color: var(--learn-text-strong);
}

.segmented-nav button.active {
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 54%, #1d4ed8 100%);
  color: #ffffff;
  font-weight: 800;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 12px 22px rgba(37, 99, 235, 0.24);
}

.login-link {
  margin-left: auto;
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
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
}

.user-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.38rem;
  border: 1px solid var(--learn-line-soft);
  border-radius: 999px;
  padding: 0.24rem 0.52rem 0.24rem 0.28rem;
  background: var(--learn-panel-bg-solid);
  cursor: pointer;
  transition: all 0.2s ease;
  box-shadow: var(--learn-panel-shadow-soft);
  backdrop-filter: blur(18px);
}

.user-pill:hover {
  border-color: rgba(191, 219, 254, 0.88);
  background: linear-gradient(180deg, rgba(239, 246, 255, 0.84) 0%, rgba(224, 231, 255, 0.74) 100%);
}

.user-avatar {
  width: 1.35rem;
  height: 1.35rem;
  border-radius: 999px;
  border: 1px solid var(--learn-line-soft);
  object-fit: cover;
  background: #e2e8f0;
}

.user-name {
  font-size: 0.8rem;
  color: var(--learn-text-body);
  max-width: 7.2rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 700;
}

.logout-btn {
  width: 1.9rem;
  height: 1.9rem;
  border: 1px solid var(--learn-line-soft);
  border-radius: 999px;
  background: var(--learn-panel-bg-solid);
  color: var(--learn-text-soft);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s ease;
  box-shadow: var(--learn-panel-shadow-soft);
}

.logout-btn svg {
  width: 1rem;
  height: 1rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.9;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.logout-btn:hover {
  border-color: #fecaca;
  color: var(--learn-danger-text);
  background: linear-gradient(180deg, rgba(255, 247, 247, 0.96) 0%, rgba(254, 226, 226, 0.9) 100%);
}

@media (max-width: 900px) {
  .topbar {
    flex-direction: column;
    align-items: flex-start;
  }

  .top-actions {
    width: 100%;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.6rem;
  }

  .segmented-nav {
    width: 100%;
    justify-content: space-between;
  }

  .segmented-nav button {
    flex: 1;
    text-align: center;
    padding: 0.38rem 0.45rem;
  }

  .login-link {
    margin-left: 0;
    height: 1.9rem;
    padding-top: 0;
    padding-bottom: 0;
  }

  .user-actions {
    margin-left: 0;
    min-height: 1.9rem;
    align-items: stretch;
  }

  .user-pill {
    height: 1.9rem;
    box-sizing: border-box;
  }
}
</style>
