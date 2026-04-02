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
  }
})

const emit = defineEmits(['update:workspaceMode', 'login-click', 'logout-click', 'change-avatar-click'])

function switchMode(mode) {
  emit('update:workspaceMode', mode)
}
</script>

<template>
  <header class="topbar">
    <h1 class="brand-title" aria-label="408真题墙">
      <span class="brand-decor">&lt;</span>
      <span class="brand-core">
        <span class="brand-number">408</span>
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
  color: #1e293b;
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
  color: #2563eb;
  font-weight: 800;
}

.brand-text {
  color: #1e293b;
}

.brand-decor {
  color: #cbd5e1;
  font-weight: 500;
}

.brand-caret {
  width: 0.65em;
  height: 2px;
  margin-left: 0.08rem;
  background: #2563eb;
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
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8), 0 6px 16px rgba(15, 23, 42, 0.06);
}

.segmented-nav button {
  font-size: 0.88rem;
  border: none;
  background: transparent;
  color: #475569;
  padding: 0.38rem 0.9rem;
  border-radius: 999px;
  transition: all 0.2s ease;
  cursor: pointer;
}

.segmented-nav button:hover {
  background: #eef2ff;
  color: #334155;
}

.segmented-nav button.active {
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  font-weight: 600;
  box-shadow: 0 6px 14px rgba(37, 99, 235, 0.28);
}

.login-link {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 0.36rem;
  font-size: 0.82rem;
  color: #334155;
  font-weight: 500;
  letter-spacing: 0.01em;
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  padding: 0.24rem 0.62rem 0.24rem 0.28rem;
  background: #f8fafc;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.7);
  transition: all 0.2s ease;
  cursor: pointer;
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
  border-color: #bfdbfe;
  color: #1d4ed8;
  background: #eff6ff;
  box-shadow: 0 6px 16px rgba(37, 99, 235, 0.12);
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
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  padding: 0.24rem 0.52rem 0.24rem 0.28rem;
  background: #f8fafc;
  cursor: pointer;
  transition: all 0.2s ease;
}

.user-pill:hover {
  border-color: #bfdbfe;
  background: #eff6ff;
}

.user-avatar {
  width: 1.35rem;
  height: 1.35rem;
  border-radius: 999px;
  border: 1px solid #dbe3ee;
  object-fit: cover;
  background: #e2e8f0;
}

.user-name {
  font-size: 0.8rem;
  color: #334155;
  max-width: 7.2rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.logout-btn {
  width: 1.9rem;
  height: 1.9rem;
  border: 1px solid #e2e8f0;
  border-radius: 999px;
  background: #ffffff;
  color: #94a3b8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s ease;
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
  color: #dc2626;
  background: #fff5f5;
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
