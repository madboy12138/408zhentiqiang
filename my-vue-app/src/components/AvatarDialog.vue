<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  isOpen: {
    type: Boolean,
    default: false
  },
  userName: {
    type: String,
    default: ''
  },
  currentAvatar: {
    type: String,
    default: ''
  },
  loading: {
    type: Boolean,
    default: false
  },
  errorText: {
    type: String,
    default: ''
  },
  deleteLoading: {
    type: Boolean,
    default: false
  },
  deleteErrorText: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['close', 'submit', 'delete-account'])

const nextAvatar = ref('')
const deletePassword = ref('')
const deleteSectionExpanded = ref(false)

const canSubmit = computed(() => {
  if (props.loading) return false
  return nextAvatar.value !== props.currentAvatar
})

watch(
  () => [props.isOpen, props.currentAvatar],
  () => {
    nextAvatar.value = props.currentAvatar || ''
    deletePassword.value = ''
    deleteSectionExpanded.value = false
  },
  { immediate: true }
)

function pickRandomAvatar() {
  const base = props.userName || 'user'
  const seed = `${base}-${Date.now()}`
  nextAvatar.value = `https://api.dicebear.com/7.x/thumbs/svg?seed=${encodeURIComponent(seed)}`
}

function resetToDefault() {
  nextAvatar.value = ''
}

function submitAvatar() {
  if (!canSubmit.value) return
  emit('submit', nextAvatar.value)
}

function submitDeleteAccount() {
  const password = deletePassword.value.trim()
  if (!password || props.deleteLoading) return
  emit('delete-account', password)
}

function toggleDeleteSection() {
  deleteSectionExpanded.value = !deleteSectionExpanded.value
}
</script>

<template>
  <div v-if="isOpen" class="avatar-mask" @click="emit('close')"></div>
  <section v-if="isOpen" class="avatar-dialog" role="dialog" aria-modal="true" aria-label="个人设置">
    <header class="avatar-header">
      <h3>个人设置</h3>
      <button type="button" class="close-btn" @click="emit('close')" aria-label="关闭">×</button>
    </header>

    <div class="avatar-preview-wrap">
      <img :src="nextAvatar || currentAvatar" :alt="`${userName || '用户'}头像`" class="avatar-preview" />
      <p class="avatar-name">{{ userName }}</p>
    </div>

    <p v-if="errorText" class="error-text">{{ errorText }}</p>

    <div class="action-row">
      <button type="button" class="ghost-btn" :disabled="loading" @click="pickRandomAvatar">随机头像</button>
      <button type="button" class="ghost-btn" :disabled="loading" @click="resetToDefault">恢复默认</button>
      <button type="button" class="primary-btn" :disabled="!canSubmit" @click="submitAvatar">
        {{ loading ? '保存中...' : '保存' }}
      </button>
    </div>

    <div class="danger-zone">
      <button type="button" class="danger-link" @click="toggleDeleteSection">注销账号</button>
      <div v-if="deleteSectionExpanded" class="danger-panel">
        <p>请输入密码确认。注销后你的账号数据将被清除且无法恢复。</p>
        <input
          v-model="deletePassword"
          type="password"
          class="danger-input"
          placeholder="请输入登录密码"
          :disabled="deleteLoading"
        />
        <p v-if="deleteErrorText" class="danger-error">{{ deleteErrorText }}</p>
        <button
          type="button"
          class="danger-btn"
          :disabled="!deletePassword.trim() || deleteLoading"
          @click="submitDeleteAccount"
        >
          {{ deleteLoading ? '注销中...' : '确认注销账号' }}
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.avatar-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.36);
  backdrop-filter: blur(1px);
  z-index: 55;
}

.avatar-dialog {
  position: fixed;
  z-index: 56;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  width: min(90vw, 360px);
  border-radius: 14px;
  border: 1px solid #dbe3ee;
  background: #ffffff;
  box-shadow: 0 20px 50px rgba(15, 23, 42, 0.2);
  padding: 0.9rem;
}

.avatar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.8rem;
}

.avatar-header h3 {
  margin: 0;
  font-size: 0.95rem;
  color: #1f2937;
}

.close-btn {
  border: none;
  background: transparent;
  width: 1.8rem;
  height: 1.8rem;
  border-radius: 999px;
  color: #64748b;
  cursor: pointer;
}

.close-btn:hover {
  background: #f1f5f9;
}

.avatar-preview-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.4rem;
  margin-bottom: 0.8rem;
}

.avatar-preview {
  width: 80px;
  height: 80px;
  border-radius: 999px;
  border: 1px solid #dbe3ee;
  background: #e2e8f0;
}

.avatar-name {
  margin: 0;
  font-size: 0.88rem;
  font-weight: 700;
  color: #475569;
}

.error-text {
  margin: 0 0 0.8rem;
  font-size: 0.78rem;
  color: #dc2626;
}

.action-row {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.ghost-btn,
.primary-btn {
  height: 2rem;
  min-width: 4.8rem;
  padding: 0 0.7rem;
  border-radius: 10px;
  font-size: 0.8rem;
  cursor: pointer;
  border: 1px solid transparent;
}

.ghost-btn {
  background: #ffffff;
  border-color: #cbd5e1;
  color: #475569;
}

.primary-btn {
  background: #2563eb;
  border-color: #2563eb;
  color: #ffffff;
}

.ghost-btn:disabled,
.primary-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.danger-zone {
  margin-top: 0.85rem;
  padding-top: 0.68rem;
  border-top: 1px solid #e5e7eb;
}

.danger-link {
  border: none;
  background: transparent;
  padding: 0;
  color: #dc2626;
  font-size: 0.8rem;
  cursor: pointer;
  text-decoration: underline;
}

.danger-panel {
  margin-top: 0.5rem;
}

.danger-panel p {
  margin: 0.3rem 0 0;
  font-size: 0.76rem;
  color: #7f1d1d;
  line-height: 1.45;
}

.danger-input {
  margin-top: 0.5rem;
  width: 100%;
  height: 2rem;
  border-radius: 8px;
  border: 1px solid #fecaca;
  background: #fff7f7;
  font-size: 0.8rem;
  color: #7f1d1d;
  padding: 0 0.55rem;
  box-sizing: border-box;
}

.danger-input:focus {
  outline: none;
  border-color: #ef4444;
  box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.14);
}

.danger-error {
  margin: 0.4rem 0 0;
  color: #dc2626;
  font-size: 0.75rem;
}

.danger-btn {
  margin-top: 0.5rem;
  width: 100%;
  height: 2rem;
  border-radius: 8px;
  border: 1px solid #ef4444;
  background: #ef4444;
  color: #ffffff;
  font-size: 0.8rem;
  cursor: pointer;
}

.danger-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>