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
  currentAvatar: {
    type: String,
    default: ''
  },
  currentAvatarValue: {
    type: String,
    default: ''
  },
  examStats: {
    type: Object,
    default: null
  },
  examStatsLoading: {
    type: Boolean,
    default: false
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

const examOverview = computed(() => props.examStats?.overall || null)
const examHighlights = computed(() => [
  {
    label: '最近一次',
    value: examOverview.value?.latestYear
      ? `${Number(examOverview.value.latestObjectiveScore || 0)} / ${Number(examOverview.value.latestObjectiveTotalScore || 0)}`
      : '--',
    hint: examOverview.value?.latestYear ? `${Number(examOverview.value.latestYear)} 年整卷` : '还没有完整模考'
  },
  {
    label: '全部均分',
    value: examOverview.value?.endedSessionCount ? `${Number(examOverview.value.averageObjectiveScore || 0)}` : '--',
    hint: examOverview.value?.endedSessionCount
      ? `已结束试卷 ${Number(examOverview.value.endedSessionCount || 0)} 场`
      : '完成首场后开始累计'
  },
  {
    label: '平均耗时',
    value: examOverview.value?.averageDurationMinutes ? formatMinutesCompact(examOverview.value.averageDurationMinutes) : '--',
    hint: examOverview.value?.averageDurationMinutes ? formatMinutesLong(examOverview.value.averageDurationMinutes) : '暂无模考耗时'
  },
  {
    label: '最佳成绩',
    value: examOverview.value?.bestObjectiveTotalScore
      ? `${Number(examOverview.value.bestObjectiveScore || 0)} / ${Number(examOverview.value.bestObjectiveTotalScore || 0)}`
      : '--',
    hint: examOverview.value?.bestYear ? `${Number(examOverview.value.bestYear)} 年最佳表现` : '完成首场后生成'
  }
])
const examSummaryLine = computed(() => {
  if (!examOverview.value?.endedSessionCount) {
    return '模考整体水平会沉淀在这里，首页只保留开始、继续和年份决策。'
  }
  const trend = Number(examOverview.value.recentTrendDelta || 0)
  if (trend >= 5) {
    return `最近几场客观题正在回升，近阶段趋势 ${trend > 0 ? '+' : ''}${trend}。`
  }
  if (trend <= -5) {
    return `最近几场客观题有回落，近阶段趋势 ${trend}，建议优先看模考页的推荐年份。`
  }
  return '当前模考整体比较稳定，建议继续按推荐年份补薄弱卷。'
})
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

function formatMinutesCompact(value) {
  const minutes = Number(value || 0)
  if (!minutes) return '--'
  return `${Math.floor(minutes / 60)}:${String(Math.round(minutes % 60)).padStart(2, '0')}`
}

function formatMinutesLong(value) {
  const minutes = Number(value || 0)
  if (!minutes) return '暂无数据'
  const hour = Math.floor(minutes / 60)
  const minute = Math.round(minutes % 60)
  if (!hour) return `${minute} 分钟`
  return minute ? `${hour} 小时 ${minute} 分` : `${hour} 小时`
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
  <div v-if="isOpen" class="profile-mask" @click="emit('close')"></div>
  <section v-if="isOpen" class="profile-dialog" role="dialog" aria-modal="true" aria-label="个人资料">
    <header class="dialog-header">
      <div>
        <p class="kicker">Profile</p>
        <h3>个人资料</h3>
      </div>
      <button type="button" class="close-btn" @click="emit('close')" aria-label="关闭">×</button>
    </header>

    <div class="dialog-body">
      <div class="profile-hero">
        <img :src="previewAvatar" :alt="`${nextName || '用户'}头像`" class="avatar-preview" />
        <div class="profile-copy">
          <strong>{{ nextName || userName || '未命名用户' }}</strong>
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
        </div>
      </div>

      <div class="form-section">
        <div class="form-grid">
          <label>
            <span>昵称</span>
            <input v-model="nextName" type="text" maxlength="32" placeholder="请输入昵称" :disabled="loading" />
          </label>
        </div>

        <p v-if="errorText" class="feedback error">{{ errorText }}</p>
        <p v-if="successText" class="feedback success">{{ successText }}</p>
      </div>

      <div class="section-divider" aria-hidden="true"></div>

      <section class="stats-panel exam-panel">
        <div class="section-head">
          <div>
            <h4>模考概览</h4>
            <p>整体水平统一放在这里，模拟考试首页只负责下一步行动。</p>
          </div>
        </div>

        <div v-if="examStatsLoading" class="stats-placeholder">正在汇总你的模考整体表现...</div>
        <template v-else-if="examOverview">
          <div class="stats-grid exam-stats-grid">
            <article v-for="item in examHighlights" :key="item.label" class="stats-card exam-card">
              <span>{{ item.label }}</span>
              <strong>{{ item.value }}</strong>
              <p>{{ item.hint }}</p>
            </article>
          </div>

          <p class="stats-note exam-note">{{ examSummaryLine }}</p>
        </template>
        <div v-else class="stats-placeholder">还没有模考整体水平数据，先去完成一场整卷模拟。</div>
      </section>

      <div v-if="deleteSectionExpanded" class="danger-panel">
        <p>请输入密码确认。注销后你的账号数据将被清除且无法恢复。</p>
        <input
          v-model="deletePassword"
          type="password"
          class="danger-input"
          placeholder="请输入登录密码"
          :disabled="deleteLoading"
        />
        <p v-if="deleteErrorText" class="feedback error compact">{{ deleteErrorText }}</p>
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
      <button type="button" class="danger-link" @click="toggleDeleteSection">
        {{ deleteSectionExpanded ? '收起账号注销' : '注销账号' }}
      </button>
      <div class="footer-actions">
        <button type="button" class="ghost-btn footer-ghost-btn" @click="emit('close')">取消</button>
        <button type="button" class="primary-btn footer-primary-btn" :disabled="!canSubmit" @click="submitProfile">
          {{ loading ? '保存中...' : '保存资料' }}
        </button>
      </div>
    </footer>
  </section>
</template>

<style scoped>
.profile-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.36);
  backdrop-filter: blur(2px);
  z-index: 55;
}

.profile-dialog {
  position: fixed;
  z-index: 56;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  width: min(92vw, 760px);
  max-height: min(88vh, 860px);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  border-radius: 24px;
  border: none;
  background:
    radial-gradient(circle at top right, rgba(59, 130, 246, 0.1), transparent 28%),
    linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
  box-shadow: 0 24px 56px rgba(15, 23, 42, 0.22);
}

.dialog-body {
  padding: 18px 22px 22px;
  overflow: auto;
  min-height: 0;
  display: grid;
  gap: 18px;
}

.dialog-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 22px 22px 0;
  flex-shrink: 0;
}

.kicker {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #2563eb;
}

.dialog-header h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1.18rem;
}

.close-btn {
  border: none;
  background: transparent;
  width: 2rem;
  height: 2rem;
  border-radius: 999px;
  color: #64748b;
  cursor: pointer;
}

.close-btn:hover {
  background: #f1f5f9;
}

.profile-hero {
  display: flex;
  gap: 16px;
  align-items: center;
  padding: 18px;
  border-radius: 16px;
  background: #f8fafc;
  box-shadow: none;
}

.avatar-preview {
  width: 104px;
  height: 104px;
  border-radius: 999px;
  border: none;
  background: #e2e8f0;
  flex-shrink: 0;
  box-shadow: 0 6px 18px rgba(15, 23, 42, 0.06);
}

.profile-copy {
  min-width: 0;
  display: grid;
  gap: 10px;
}

.profile-copy strong {
  display: block;
  color: #0f172a;
  font-size: 1.24rem;
  line-height: 1.2;
}

.avatar-action-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 14px;
}

.form-section {
  display: grid;
  gap: 12px;
}

label {
  display: grid;
  gap: 8px;
}

label span,
.stats-card span {
  color: #334155;
  font-size: 13px;
  font-weight: 700;
}

input {
  width: 100%;
  border: none;
  border-radius: 10px;
  background: #f1f5f9;
  color: #0f172a;
  font: inherit;
  padding: 12px 14px;
  transition: box-shadow 0.2s ease, background-color 0.2s ease;
}

input:focus {
  outline: none;
  background: #ffffff;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.14);
}

input:disabled {
  background: #f8fafc;
}

.hidden-file-input {
  display: none;
}

.ghost-btn,
.primary-btn,
.danger-btn {
  border-radius: 999px;
  padding: 10px 16px;
  font-size: 13px;
  font-weight: 800;
  cursor: pointer;
  transition: background-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}

.ghost-btn {
  border: none;
  background: #f1f5f9;
  color: #475569;
  font-weight: 600;
}

.ghost-btn:hover:not(:disabled) {
  background: #e2e8f0;
  color: #334155;
}

.ghost-btn-sm {
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 600;
}

.primary-btn {
  border: none;
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  box-shadow: 0 4px 14px rgba(59, 130, 246, 0.3);
}

.primary-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 10px 22px rgba(37, 99, 235, 0.24);
}

.ghost-btn:disabled,
.primary-btn:disabled,
.danger-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  box-shadow: none;
}

.feedback {
  margin: 0;
  border-radius: 14px;
  padding: 12px 14px;
  font-size: 13px;
}

.feedback.error {
  background: #fef2f2;
  color: #b91c1c;
}

.feedback.success {
  background: #f0fdf4;
  color: #166534;
}

.feedback.compact {
  margin-top: 10px;
}

.avatar-helper {
  margin: 0;
  color: #94a3b8;
  line-height: 1.5;
  font-size: 0.76rem;
}

.section-divider {
  border-top: 1px solid #f1f5f9;
  margin: 2px 0;
}

.stats-panel {
  padding: 16px;
  border-radius: 16px;
  background: rgba(248, 250, 252, 0.92);
  box-shadow: none;
}

.section-head h4 {
  margin: 0;
  color: #0f172a;
  font-size: 1rem;
}

.section-head p {
  margin: 6px 0 0;
  color: #64748b;
  line-height: 1.6;
}

.stats-placeholder {
  margin-top: 14px;
  border-radius: 16px;
  background: #f8fafc;
  padding: 14px;
  color: #64748b;
}

.stats-grid {
  margin-top: 14px;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.stats-card {
  padding: 14px;
  border-radius: 16px;
  background: #ffffff;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.02);
}

.stats-card strong {
  display: block;
  margin-top: 8px;
  color: #0f172a;
  font-size: 1.35rem;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.stats-card p {
  margin: 8px 0 0;
  color: #64748b;
  line-height: 1.6;
  font-size: 0.83rem;
}

.stats-note {
  margin: 12px 0 0;
  padding: 12px 14px;
  border-radius: 16px;
  background: #eff6ff;
  border: none;
  color: #2563eb;
  line-height: 1.6;
  font-size: 0.88rem;
}

.exam-panel {
  background:
    radial-gradient(circle at top right, rgba(37, 99, 235, 0.08), transparent 30%),
    rgba(255, 255, 255, 0.9);
}

.exam-stats-grid {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.exam-card strong {
  color: #1e3a8a;
}

.danger-link {
  border: none;
  background: #fef2f2;
  padding: 0.52rem 0.82rem;
  border-radius: 999px;
  color: #dc2626;
  font-size: 0.88rem;
  font-weight: 700;
  cursor: pointer;
  opacity: 0.82;
  transition: background-color 0.2s ease, opacity 0.2s ease;
}

.danger-link:hover {
  background: #fee2e2;
  opacity: 1;
}

.danger-panel {
  margin-top: 0;
  padding: 14px;
  border-radius: 16px;
  background: #fff7f7;
  border: none;
}

.danger-panel p {
  margin: 0;
  color: #7f1d1d;
  line-height: 1.6;
}

.danger-input {
  margin-top: 12px;
  background: #fff1f2;
  color: #7f1d1d;
}

.danger-input:focus {
  background: #ffffff;
  box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.12);
}

.danger-btn {
  margin-top: 12px;
  width: 100%;
  border: none;
  background: #ef4444;
  color: #ffffff;
}

.dialog-footer {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 14px 22px 18px;
  border-top: 1px solid #f1f5f9;
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(8px);
}

.footer-actions {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
}

.footer-ghost-btn {
  background: #f1f5f9;
}

.footer-primary-btn {
  min-width: 104px;
}

@media (max-width: 760px) {
  .profile-dialog {
    width: min(96vw, 760px);
  }

  .dialog-header {
    flex-direction: column;
    align-items: flex-start;
  }

  .dialog-body {
    padding: 16px;
  }

  .profile-hero {
    flex-direction: column;
    align-items: flex-start;
  }

  .form-grid,
  .stats-grid,
  .exam-stats-grid {
    grid-template-columns: 1fr;
  }

  .dialog-footer,
  .footer-actions {
    width: 100%;
  }

  .dialog-footer {
    flex-direction: column;
    align-items: stretch;
    padding: 14px 16px 16px;
  }

  .footer-actions {
    justify-content: stretch;
  }

  .footer-actions > * {
    flex: 1;
  }
}
</style>
