<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'

const props = defineProps({
  isLoggedIn: {
    type: Boolean,
    default: false
  },
  userName: {
    type: String,
    default: ''
  },
  userAccount: {
    type: String,
    default: ''
  },
  userAvatar: {
    type: String,
    default: ''
  },
  identityLabel: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['login', 'add-account', 'open-settings', 'logout'])

const open = ref(false)
const rootRef = ref(null)

const initial = computed(() => {
  const source = props.userName || props.userAccount || '?'
  return source.trim().charAt(0).toUpperCase() || '?'
})

const maskedAccount = computed(() => {
  const raw = String(props.userAccount || '').trim()
  if (!raw) return ''
  if (/^1\d{10}$/.test(raw)) return `${raw.slice(0, 3)}****${raw.slice(7)}`
  if (raw.includes('@')) {
    const [name, domain] = raw.split('@')
    if (!name) return raw
    const visible = name.length > 2 ? `${name.slice(0, 2)}${'*'.repeat(Math.max(1, name.length - 2))}` : name
    return `${visible}@${domain}`
  }
  return raw
})

const primaryLine = computed(() => {
  const parts = []
  if (props.userName) parts.push(props.userName)
  if (maskedAccount.value) parts.push(maskedAccount.value)
  return parts.join(' · ')
})

function toggle() {
  if (!props.isLoggedIn) {
    emit('login')
    return
  }
  open.value = !open.value
  if (open.value) {
    document.addEventListener('mousedown', handleOutside, true)
    document.addEventListener('keydown', handleKey, true)
  } else {
    unbind()
  }
}

function close() {
  if (!open.value) return
  open.value = false
  unbind()
}

function handleOutside(event) {
  const root = rootRef.value
  if (root && event.target instanceof Node && root.contains(event.target)) return
  close()
}

function handleKey(event) {
  if (event.key === 'Escape') close()
}

function unbind() {
  document.removeEventListener('mousedown', handleOutside, true)
  document.removeEventListener('keydown', handleKey, true)
}

function onAddAccount() {
  close()
  emit('add-account')
}

function onOpenSettings() {
  close()
  emit('open-settings')
}

function onLogout() {
  close()
  emit('logout')
}

onBeforeUnmount(unbind)
</script>

<template>
  <div ref="rootRef" class="account-dock" :data-open="open">
    <button
      type="button"
      class="dock-trigger"
      :class="{ 'is-loggedout': !isLoggedIn }"
      :aria-haspopup="isLoggedIn ? 'menu' : undefined"
      :aria-expanded="isLoggedIn ? open : undefined"
      @click="toggle"
    >
      <span class="avatar" aria-hidden="true">
        <img v-if="isLoggedIn && userAvatar" :src="userAvatar" :alt="userName || '用户头像'" />
        <span v-else class="avatar-fallback">{{ isLoggedIn ? initial : '登' }}</span>
      </span>
      <span class="trigger-text">
        <span class="primary">{{ isLoggedIn ? (primaryLine || '当前账号') : '未登录' }}</span>
        <span class="secondary">{{ isLoggedIn ? (identityLabel || '考研 · 当前') : '点击登录学习助手' }}</span>
      </span>
      <span v-if="isLoggedIn" class="caret" aria-hidden="true">
        <svg viewBox="0 0 12 12" width="10" height="10">
          <path d="M3 7.2 L6 4.2 L9 7.2" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </span>
    </button>

    <div v-if="isLoggedIn && open" class="dock-menu" role="menu">
      <p class="menu-section-label">账号</p>
      <div class="menu-account-row" role="menuitem">
        <span class="avatar avatar-sm" aria-hidden="true">
          <img v-if="userAvatar" :src="userAvatar" :alt="userName || '用户头像'" />
          <span v-else class="avatar-fallback">{{ initial }}</span>
        </span>
        <span class="account-text">
          <span class="account-name">{{ userName || '当前账号' }}</span>
          <span class="account-sub">{{ maskedAccount || '' }}</span>
        </span>
        <span class="account-check" aria-label="当前账号">
          <svg viewBox="0 0 14 14" width="12" height="12">
            <path d="M3 7.4 L6 10 L11 4.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
        </span>
      </div>

      <div class="menu-divider" role="separator"></div>

      <button type="button" class="menu-item" role="menuitem" @click="onAddAccount">
        <span class="menu-icon" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="14" height="14">
            <line x1="8" y1="3" x2="8" y2="13" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
            <line x1="3" y1="8" x2="13" y2="8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
          </svg>
        </span>
        <span>添加账号</span>
      </button>
      <button type="button" class="menu-item" role="menuitem" @click="onOpenSettings">
        <span class="menu-icon" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="14" height="14">
            <circle cx="8" cy="8" r="2.1" fill="none" stroke="currentColor" stroke-width="1.4" />
            <path d="M8 1.5 V3 M8 13 V14.5 M1.5 8 H3 M13 8 H14.5 M3.2 3.2 L4.3 4.3 M11.7 11.7 L12.8 12.8 M3.2 12.8 L4.3 11.7 M11.7 4.3 L12.8 3.2" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" />
          </svg>
        </span>
        <span>账号设置</span>
      </button>
      <button type="button" class="menu-item danger" role="menuitem" @click="onLogout">
        <span class="menu-icon" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="14" height="14">
            <path d="M9 2.5 H12.5 V13.5 H9" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" />
            <path d="M6 5.2 L3 8 L6 10.8" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" />
            <line x1="3" y1="8" x2="10" y2="8" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
          </svg>
        </span>
        <span>退出登录</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.account-dock {
  position: relative;
}

.dock-trigger {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 0.55rem;
  width: 100%;
  padding: 0.5rem 0.6rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-md);
  background: var(--agent-paper);
  color: var(--agent-ink);
  font-family: var(--agent-font-body);
  cursor: pointer;
  text-align: left;
  transition: background 0.15s ease, border-color 0.15s ease, transform 0.15s ease;
}

.dock-trigger:hover {
  background: var(--agent-paper-2);
  border-color: color-mix(in srgb, var(--agent-line) 72%, var(--agent-ink-4));
}

.account-dock[data-open='true'] .dock-trigger {
  background: var(--agent-white);
  border-color: color-mix(in srgb, var(--agent-plan) 30%, var(--agent-line));
  box-shadow: 0 0 0 3px rgba(24, 95, 165, 0.08);
}

.dock-trigger.is-loggedout {
  background: var(--agent-white);
  border-style: dashed;
}

.avatar {
  width: 2rem;
  height: 2rem;
  border-radius: 999px;
  overflow: hidden;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--agent-ink);
  color: var(--agent-paper);
  font-size: 0.82rem;
  font-weight: 800;
  flex: 0 0 auto;
}

.avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar-fallback {
  line-height: 1;
}

.avatar-sm {
  width: 1.7rem;
  height: 1.7rem;
  font-size: 0.72rem;
}

.trigger-text {
  min-width: 0;
  display: grid;
  gap: 0.1rem;
}

.trigger-text .primary {
  color: var(--agent-ink);
  font-size: 0.84rem;
  font-weight: 800;
  line-height: 1.2;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.trigger-text .secondary {
  color: var(--agent-ink-3);
  font-size: 0.72rem;
  line-height: 1.25;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.caret {
  color: var(--agent-ink-4);
  display: inline-flex;
  transition: transform 0.15s ease;
}

.account-dock[data-open='true'] .caret {
  transform: rotate(180deg);
  color: var(--agent-ink);
}

.dock-menu {
  position: absolute;
  bottom: calc(100% + 0.45rem);
  left: 0;
  right: 0;
  padding: 0.45rem 0.35rem 0.5rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-md);
  background: var(--agent-white);
  box-shadow: 0 18px 42px rgba(26, 24, 20, 0.14);
  display: grid;
  gap: 0.15rem;
  z-index: 20;
}

.menu-section-label {
  margin: 0.1rem 0.6rem 0.1rem;
  color: var(--agent-ink-4);
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.02em;
}

.menu-account-row {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: 0.5rem;
  align-items: center;
  padding: 0.4rem 0.5rem;
  border-radius: 8px;
  background: var(--agent-paper-2);
}

.account-text {
  min-width: 0;
  display: grid;
  gap: 0.05rem;
}

.account-name {
  color: var(--agent-ink);
  font-size: 0.82rem;
  font-weight: 800;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.account-sub {
  color: var(--agent-ink-3);
  font-size: 0.7rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.account-check {
  color: var(--agent-video);
  display: inline-flex;
}

.menu-divider {
  height: 1px;
  margin: 0.2rem 0.35rem;
  background: var(--agent-line-2);
}

.menu-item {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.42rem 0.55rem;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--agent-ink);
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  text-align: left;
  transition: background 0.12s ease, color 0.12s ease;
}

.menu-item:hover {
  background: var(--agent-paper-2);
}

.menu-item.danger {
  color: var(--agent-alert);
}

.menu-item.danger:hover {
  background: var(--agent-alert-bg);
}

.menu-icon {
  color: var(--agent-ink-3);
  display: inline-flex;
}

.menu-item:hover .menu-icon {
  color: inherit;
}
</style>
