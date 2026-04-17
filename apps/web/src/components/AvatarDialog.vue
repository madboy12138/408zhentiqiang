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
  userAccount: {
    type: String,
    default: ''
  },
  currentAvatarValue: {
    type: String,
    default: ''
  },
  currentExamTitle: {
    type: String,
    default: ''
  },
  loading: {
    type: Boolean,
    default: false
  },
  uploadLoading: {
    type: Boolean,
    default: false
  },
  errorText: {
    type: String,
    default: ''
  },
  successText: {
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

const emit = defineEmits(['close', 'submit', 'upload-avatar', 'delete-account'])

const nextName = ref('')
const nextAvatar = ref('')
const committedName = ref('')
const committedAvatar = ref('')
const deletePassword = ref('')
const deleteSectionExpanded = ref(false)
const fileInputRef = ref(null)
const pendingUploadSync = ref(false)

const canSubmit = computed(() => {
  if (props.loading) return false
  const normalizedName = nextName.value.trim()
  const normalizedAvatar = nextAvatar.value.trim()
  if (!normalizedName) return false
  return normalizedName !== committedName.value || normalizedAvatar !== committedAvatar.value
})

const previewAvatar = computed(() => {
  return nextAvatar.value.trim() || buildDefaultAvatar(nextName.value.trim() || props.userName || props.userAccount || 'user')
})

const currentExamMeta = computed(() => {
  const title = String(props.currentExamTitle || '').trim()
  if (!title) {
    return {
      code: '',
      label: '未选择备考科目'
    }
  }

  const match = title.match(/^(\d+)\s*(.*)$/)
  if (!match) {
    return {
      code: '',
      label: title
    }
  }

  return {
    code: match[1],
    label: String(match[2] || '').trim() || title
  }
})

watch(
  () => props.isOpen,
  (isOpen) => {
    if (!isOpen) return
    committedName.value = props.userName || ''
    committedAvatar.value = props.currentAvatarValue || ''
    nextName.value = committedName.value
    nextAvatar.value = committedAvatar.value
    deletePassword.value = ''
    deleteSectionExpanded.value = false
    pendingUploadSync.value = false
  },
  { immediate: true }
)

watch(
  () => props.userName,
  (nextValue) => {
    if (!props.isOpen) return
    const previousCommitted = committedName.value
    const normalizedNext = nextValue || ''
    committedName.value = normalizedNext
    if (nextName.value === previousCommitted) {
      nextName.value = normalizedNext
    }
  }
)

watch(
  () => props.currentAvatarValue,
  (nextValue) => {
    if (!props.isOpen) return
    const previousCommitted = committedAvatar.value
    const normalizedNext = nextValue || ''
    committedAvatar.value = normalizedNext
    if (pendingUploadSync.value || nextAvatar.value === previousCommitted) {
      nextAvatar.value = normalizedNext
    }
    pendingUploadSync.value = false
  }
)

function buildDefaultAvatar(seed) {
  return `https://api.dicebear.com/7.x/thumbs/svg?seed=${encodeURIComponent(seed || 'user')}`
}

function pickRandomAvatar() {
  const base = nextName.value.trim() || props.userName || props.userAccount || 'user'
  const seed = `${base}-${Date.now()}`
  nextAvatar.value = `https://api.dicebear.com/7.x/thumbs/svg?seed=${encodeURIComponent(seed)}`
}

function resetToDefault() {
  nextAvatar.value = ''
}

function openUploadPicker() {
  if (props.uploadLoading || props.loading) return
  fileInputRef.value?.click()
}

function onFileChange(event) {
  const [file] = event?.target?.files || []
  if (event?.target) {
    event.target.value = ''
  }
  if (!file) return
  pendingUploadSync.value = true
  emit('upload-avatar', file)
}

function submitProfile() {
  if (!canSubmit.value) return
  emit('submit', {
    name: nextName.value.trim(),
    avatar: nextAvatar.value.trim()
  })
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
  <Transition name="overlay-fade">
    <div v-if="isOpen" class="profile-mask" @click="emit('close')"></div>
  </Transition>

  <Transition name="dialog-pop">
    <section v-if="isOpen" class="profile-dialog" role="dialog" aria-modal="true" aria-label="个人资料">
      <header class="dialog-header">
        <h3>个人资料</h3>
        <button type="button" class="close-btn" aria-label="关闭" @click="emit('close')">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M18 6L6 18M6 6l12 12" />
          </svg>
        </button>
      </header>

      <div class="dialog-body">
        <section class="profile-section">
          <div class="profile-top-row">
            <img :src="previewAvatar" :alt="`${nextName || '用户'}头像`" class="avatar-preview" />

            <div class="profile-top-copy">
              <input
                ref="fileInputRef"
                class="hidden-file-input"
                type="file"
                accept="image/png,image/jpeg,image/webp,image/gif"
                @change="onFileChange"
              />

              <div class="avatar-action-row">
                <button type="button" class="ghost-btn ghost-btn-sm" :disabled="loading || uploadLoading" @click="pickRandomAvatar">
                  随机头像
                </button>
                <button type="button" class="ghost-btn ghost-btn-sm" :disabled="loading || uploadLoading" @click="openUploadPicker">
                  {{ uploadLoading ? '上传中...' : '上传图片' }}
                </button>
                <button type="button" class="ghost-btn ghost-btn-sm" :disabled="loading || uploadLoading" @click="resetToDefault">
                  恢复默认
                </button>
              </div>

              <p class="avatar-helper">支持 PNG / JPG / WebP / GIF，大小不超过 2MB</p>
              <p v-if="errorText" class="feedback error">{{ errorText }}</p>
              <p v-if="successText" class="feedback success">{{ successText }}</p>
            </div>
          </div>

          <label class="field-group">
            <span class="field-label">用户名</span>
            <div class="input-wrapper has-icon">
              <svg class="input-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                <circle cx="12" cy="7" r="4" />
              </svg>
              <input
                v-model="nextName"
                type="text"
                maxlength="32"
                aria-label="用户名"
                placeholder="请输入用户名"
                :disabled="loading"
                class="profile-name-input"
              />
            </div>
          </label>
        </section>

        <div class="section-divider" aria-hidden="true"></div>

        <section class="subject-section">
          <div class="subject-card">
            <div class="subject-icon-box" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/>
              </svg>
            </div>
            <div class="subject-copy">
              <span class="subject-caption">当前备考科目</span>
              <div class="subject-value">
                <strong v-if="currentExamMeta.code" class="subject-code">{{ currentExamMeta.code }}</strong>
                <span class="subject-label">{{ currentExamMeta.label }}</span>
              </div>
            </div>
          </div>
        </section>

        <div v-if="deleteSectionExpanded" class="danger-panel">
          <p class="danger-copy">请输入密码确认。注销后账号数据将被清除，且无法恢复。</p>
          <div class="input-wrapper has-icon">
            <svg class="input-icon danger-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
              <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
            </svg>
            <input
              v-model="deletePassword"
              type="password"
              class="danger-input"
              placeholder="请输入登录密码"
              :disabled="deleteLoading"
            />
          </div>
          <p v-if="deleteErrorText" class="feedback error">{{ deleteErrorText }}</p>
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

      <footer class="dialog-footer">
        <button type="button" class="danger-link" :aria-expanded="deleteSectionExpanded" @click="toggleDeleteSection">注销账号</button>

        <div class="footer-actions">
          <button type="button" class="ghost-btn footer-ghost-btn" @click="emit('close')">取消</button>
          <button type="button" class="primary-btn footer-primary-btn" :disabled="!canSubmit" @click="submitProfile">
            {{ loading ? '保存中...' : '保存资料' }}
          </button>
        </div>
      </footer>
    </section>
  </Transition>
</template>

<style scoped>
.profile-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.42);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  z-index: 55;
}

.profile-dialog {
  position: fixed;
  z-index: 56;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  width: min(92vw, 640px);
  max-height: min(86vh, 720px);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  border: 1px solid rgba(255, 255, 255, 0.6);
  border-radius: 20px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.88) 0%, rgba(248, 250, 252, 0.82) 100%);
  box-shadow: 0 24px 70px rgba(15, 23, 42, 0.16);
  backdrop-filter: blur(24px);
  -webkit-backdrop-filter: blur(24px);
}

.dialog-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 24px 24px 0;
  flex-shrink: 0;
}

.dialog-header h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1.4rem;
  line-height: 1.2;
  font-weight: 800;
}

.close-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 2rem;
  height: 2rem;
  border: 1px solid rgba(226, 232, 240, 0.8);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.6);
  color: #64748b;
  cursor: pointer;
  transition: transform 0.2s ease, border-color 0.2s ease, color 0.2s ease, background-color 0.2s ease;
}

.close-btn:hover {
  transform: scale(1.05);
  border-color: rgba(148, 163, 184, 0.4);
  color: #0f172a;
  background: rgba(255, 255, 255, 0.9);
}

.close-btn svg {
  width: 0.95rem;
  height: 0.95rem;
}

.dialog-body {
  padding: 20px 24px 24px;
  overflow: auto;
  min-height: 0;
}

.profile-section,
.subject-section,
.danger-panel {
  display: grid;
  gap: 18px;
}

.profile-top-row {
  display: flex;
  align-items: flex-start;
  gap: 16px;
}

.avatar-preview {
  width: 80px;
  height: 80px;
  border-radius: 999px;
  background: #e2e8f0;
  flex-shrink: 0;
  object-fit: cover;
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08);
}

.profile-top-copy {
  min-width: 0;
  flex: 1;
  display: grid;
  gap: 10px;
}

.avatar-action-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.avatar-helper {
  margin: 0;
  color: #9ca3af;
  font-size: 0.76rem;
  line-height: 1.5;
}

.field-group {
  display: grid;
  gap: 8px;
}

.field-label {
  color: #475569;
  font-size: 0.82rem;
  font-weight: 700;
}

.input-wrapper {
  position: relative;
  display: flex;
  align-items: center;
}

.input-icon {
  position: absolute;
  left: 14px;
  width: 1.1rem;
  height: 1.1rem;
  color: #94a3b8;
  pointer-events: none;
  transition: color 0.2s ease, transform 0.2s ease;
}

.input-wrapper:focus-within .input-icon:not(.danger-icon) {
  color: var(--card-accent, #3b82f6);
  transform: scale(1.05);
}

.input-wrapper:focus-within .danger-icon {
  color: #ef4444;
  transform: scale(1.05);
}

.profile-name-input,
.danger-input {
  width: 100%;
  min-width: 0;
  height: 48px;
  border: 1px solid rgba(255, 255, 255, 0.8);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.6);
  color: #0f172a;
  font: inherit;
  padding: 0 14px 0 42px;
  font-weight: 600;
  transition: background-color 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
  box-shadow: inset 0 2px 4px rgba(15, 23, 42, 0.02), 0 2px 8px rgba(15, 23, 42, 0.02);
}

.profile-name-input::placeholder,
.danger-input::placeholder {
  color: #94a3b8;
  font-weight: 500;
}

.profile-name-input:focus,
.danger-input:focus {
  outline: none;
  background: #ffffff;
  border-color: rgba(59, 130, 246, 0.4);
  box-shadow: 0 0 0 4px color-mix(in srgb, var(--card-accent, #3b82f6) 12%, transparent), 0 4px 12px rgba(15, 23, 42, 0.04);
}

.profile-name-input:disabled,
.danger-input:disabled {
  background: rgba(248, 250, 252, 0.6);
  color: #94a3b8;
}

.hidden-file-input {
  display: none;
}

.ghost-btn,
.primary-btn,
.danger-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 36px;
  border-radius: 8px;
  padding: 0 14px;
  font-size: 0.82rem;
  line-height: 1;
  font-weight: 700;
  cursor: pointer;
  transition: border-color 0.2s ease, background-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease;
}

.ghost-btn {
  border: 1px solid rgba(226, 232, 240, 0.8);
  background: rgba(255, 255, 255, 0.6);
  color: #475569;
}

.ghost-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  border-color: color-mix(in srgb, var(--card-accent, #3b82f6) 40%, transparent 60%);
  background: rgba(255, 255, 255, 0.95);
  color: var(--card-accent-strong, #1d4ed8);
  box-shadow: 0 6px 12px rgba(15, 23, 42, 0.04);
}

.ghost-btn-sm {
  min-height: 32px;
  padding: 0 12px;
  font-size: 0.76rem;
}

.primary-btn {
  border: 1px solid transparent;
  background: linear-gradient(135deg, var(--card-accent, #3b82f6) 0%, var(--card-accent-strong, #1d4ed8) 100%);
  color: #ffffff;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.2),
    0 10px 24px color-mix(in srgb, var(--card-accent, #3b82f6) 18%, rgba(15, 23, 42, 0.04));
}

.primary-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  filter: brightness(1.03);
  box-shadow: 0 14px 30px color-mix(in srgb, var(--card-accent, #3b82f6) 24%, rgba(15, 23, 42, 0.08));
}

.danger-btn {
  border: 1px solid transparent;
  background: #dc2626;
  color: #ffffff;
}

.ghost-btn:disabled,
.primary-btn:disabled,
.danger-btn:disabled {
  opacity: 0.58;
  cursor: not-allowed;
  box-shadow: none;
}

.feedback {
  margin: 0;
  font-size: 0.78rem;
  line-height: 1.5;
}

.feedback.error {
  color: var(--learn-danger-text);
}

.feedback.success {
  color: var(--learn-success-text);
}

.section-divider {
  margin: 20px 0;
  border-top: 1px solid rgba(255, 255, 255, 0.6);
}

.subject-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px 20px;
  border-radius: 16px;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.8), rgba(248, 250, 252, 0.6));
  border: 1px solid rgba(255, 255, 255, 0.9);
  box-shadow: 0 4px 20px rgba(15, 23, 42, 0.03), inset 0 2px 4px rgba(255, 255, 255, 0.4);
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.subject-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 30px rgba(15, 23, 42, 0.06), inset 0 2px 4px rgba(255, 255, 255, 0.6);
}

.subject-icon-box {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: linear-gradient(135deg, var(--card-accent, #3b82f6) 0%, var(--card-accent-strong, #1d4ed8) 100%);
  color: white;
  box-shadow: 0 8px 16px color-mix(in srgb, var(--card-accent, #3b82f6) 24%, transparent);
  flex-shrink: 0;
}

.subject-icon-box svg {
  width: 22px;
  height: 22px;
}

.subject-copy {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.subject-caption {
  color: #64748b;
  font-size: 0.8rem;
  font-weight: 600;
  letter-spacing: 0.02em;
}

.subject-value {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.subject-code {
  color: var(--card-accent-strong, #1d4ed8);
  font-size: 1.25rem;
  font-weight: 800;
  line-height: 1;
  letter-spacing: -0.02em;
}

.subject-label {
  color: #0f172a;
  font-size: 1.05rem;
  font-weight: 700;
  line-height: 1.2;
}

.danger-panel {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid rgba(255, 255, 255, 0.6);
}

.danger-copy {
  margin: 0;
  color: #7f1d1d;
  font-size: 0.82rem;
  line-height: 1.6;
}

.danger-input {
  border-color: rgba(248, 113, 113, 0.28);
  background: rgba(254, 242, 242, 0.6);
  color: #991b1b;
}

.danger-input:focus {
  background: #ffffff;
  border-color: rgba(239, 68, 68, 0.6);
  box-shadow: 0 0 0 4px rgba(239, 68, 68, 0.12), 0 4px 12px rgba(15, 23, 42, 0.04);
}

.dialog-footer {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 24px 24px;
  border-top: 1px solid rgba(255, 255, 255, 0.6);
  background: rgba(255, 255, 255, 0.3);
}

.danger-link {
  border: none;
  padding: 0;
  background: transparent;
  color: var(--learn-danger-text);
  font-size: 0.88rem;
  font-weight: 700;
  cursor: pointer;
}

.danger-link:hover {
  color: #991b1b;
}

.footer-actions {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
}

.footer-ghost-btn,
.footer-primary-btn {
  min-width: 96px;
}

@media (max-width: 760px) {
  .profile-dialog {
    width: min(96vw, 640px);
    max-height: min(88vh, 720px);
  }

  .dialog-header {
    padding: 20px 20px 0;
  }

  .dialog-body {
    padding: 18px 20px 20px;
  }

  .profile-top-row,
  .dialog-footer {
    flex-direction: column;
    align-items: stretch;
  }

  .avatar-preview {
    width: 72px;
    height: 72px;
  }

  .footer-actions {
    width: 100%;
  }

  .footer-actions > * {
    flex: 1;
  }

  .dialog-footer {
    padding: 16px 20px 20px;
  }
}
</style>
