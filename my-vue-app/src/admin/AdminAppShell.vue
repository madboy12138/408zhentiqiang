<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import AdminAuthoringApp from './AdminAuthoringApp.vue'
import AdminGuideAuthoringApp from './AdminGuideAuthoringApp.vue'
import AdminQuestionManager from './AdminQuestionManager.vue'
import { fetchAdminProfile, loginAdmin } from './services/adminAuthApi'

// 管理台会话与工作区视图都只保存在当前标签页，避免共享设备上长期残留管理员令牌。
const STORAGE_KEY = 'admin.auth.session.v1'
const VIEW_STORAGE_KEY = 'admin.workspace.view.v1'

const session = reactive({
  user: null,
  accessToken: ''
})

const form = reactive({
  account: 'admin',
  password: 'admin123456'
})

const booting = ref(true)
const submitting = ref(false)
const errorText = ref('')
const activeView = ref('authoring')
const showDevSeedHint =
  typeof window !== 'undefined' && ['127.0.0.1', 'localhost'].includes(window.location.hostname)

const isLoggedIn = computed(() => Boolean(session.user && session.accessToken))

function clearSession() {
  session.user = null
  session.accessToken = ''
  sessionStorage.removeItem(STORAGE_KEY)
}

function persistSession() {
  if (!session.user || !session.accessToken) {
    sessionStorage.removeItem(STORAGE_KEY)
    return
  }
  sessionStorage.setItem(
    STORAGE_KEY,
    JSON.stringify({
      user: session.user,
      accessToken: session.accessToken
    })
  )
}

function hydrateSession(raw) {
  session.user = raw.user
  session.accessToken = raw.accessToken
}

async function restoreSession() {
  booting.value = true
  errorText.value = ''
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY)
    if (!raw) return
    const parsed = JSON.parse(raw)
    if (!parsed?.user || !parsed?.accessToken) {
      clearSession()
      return
    }
    // 先回填本地快照，再通过 /me 校验令牌是否仍然有效，减少刷新时的登录态闪烁。
    hydrateSession(parsed)
    session.user = await fetchAdminProfile(parsed.accessToken)
    persistSession()
  } catch {
    clearSession()
  } finally {
    booting.value = false
  }
}

async function submitLogin() {
  submitting.value = true
  errorText.value = ''
  try {
    const result = await loginAdmin({
      account: form.account.trim(),
      password: form.password
    })
    hydrateSession(result)
    persistSession()
  } catch (error) {
    clearSession()
    errorText.value = error?.message || '管理员登录失败，请稍后重试'
  } finally {
    submitting.value = false
  }
}

function logout() {
  clearSession()
  errorText.value = ''
}

function handleAuthExpired() {
  clearSession()
  errorText.value = '登录已过期，请重新进入管理台'
}

function switchView(view) {
  // 管理台暴露三个一级工作区，未知值统一回退到录题页，避免本地残留非法状态。
  activeView.value = ['authoring', 'guides', 'manager'].includes(view) ? view : 'authoring'
  sessionStorage.setItem(VIEW_STORAGE_KEY, activeView.value)
}

onMounted(() => {
  const savedView = sessionStorage.getItem(VIEW_STORAGE_KEY)
  if (savedView === 'manager' || savedView === 'authoring' || savedView === 'guides') {
    activeView.value = savedView
  }
  restoreSession()
})
</script>

<template>
  <div v-if="booting" class="shell loading-shell">
    <section class="login-card">
      <p class="kicker">Admin Access</p>
      <h1>正在恢复管理台</h1>
      <p class="muted">正在为你恢复上次的登录状态。</p>
    </section>
  </div>

  <div v-else-if="!isLoggedIn" class="shell">
    <section class="login-card">
      <p class="kicker">Admin Access</p>
      <h1>管理员登录</h1>
      <p class="muted">使用管理员账号登录后，可进入录题、讲解录入与题库管理。</p>

      <form class="login-form" @submit.prevent="submitLogin">
        <label>
          <span>管理员账号</span>
          <input v-model="form.account" type="text" autocomplete="username" placeholder="请输入管理员账号" />
        </label>

        <label>
          <span>密码</span>
          <input v-model="form.password" type="password" autocomplete="current-password" placeholder="请输入密码" />
        </label>

        <button type="submit" class="primary-btn" :disabled="submitting">
          {{ submitting ? '登录中...' : '进入管理台' }}
        </button>
      </form>

      <p v-if="errorText" class="feedback error">{{ errorText }}</p>

      <div v-if="showDevSeedHint" class="hint-card">
        <strong>开发环境默认账号</strong>
        <p>账号：`admin`</p>
        <p>密码：`admin123456`</p>
        <p class="muted">可在 `backend/.env` 里用 `ADMIN_SEED_*` 覆盖。</p>
      </div>
    </section>
  </div>

  <div v-else class="workspace-shell">
    <header class="workspace-topbar">
      <nav class="workspace-nav">
        <button type="button" :class="{ active: activeView === 'authoring' }" @click="switchView('authoring')">录题工作台</button>
        <button type="button" :class="{ active: activeView === 'guides' }" @click="switchView('guides')">讲解工作台</button>
        <button type="button" :class="{ active: activeView === 'manager' }" @click="switchView('manager')">题库管理</button>
      </nav>
    </header>

    <AdminAuthoringApp
      v-if="activeView === 'authoring'"
      :access-token="session.accessToken"
      :admin-user="session.user"
      @logout="logout"
      @auth-expired="handleAuthExpired"
    />

    <AdminGuideAuthoringApp
      v-else-if="activeView === 'guides'"
      :access-token="session.accessToken"
      :admin-user="session.user"
      @logout="logout"
      @auth-expired="handleAuthExpired"
    />

    <AdminQuestionManager
      v-else
      :access-token="session.accessToken"
      :admin-user="session.user"
      @logout="logout"
      @auth-expired="handleAuthExpired"
    />
  </div>
</template>

<style scoped>
:global(#app) {
  width: 100%;
  max-width: none;
  margin: 0;
  padding: 0;
}

.shell {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
  background:
    radial-gradient(circle at top left, rgba(59, 130, 246, 0.12), transparent 22%),
    radial-gradient(circle at bottom right, rgba(16, 185, 129, 0.12), transparent 22%),
    linear-gradient(180deg, #f8fbff 0%, #eef4fb 100%);
}

.loading-shell {
  text-align: center;
}

.login-card {
  width: min(520px, 100%);
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.9);
  box-shadow: 0 24px 56px rgba(15, 23, 42, 0.1);
  padding: 30px;
}

.kicker {
  margin: 0 0 8px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #2563eb;
}

.login-card h1 {
  margin: 0;
  color: #0f172a;
}

.muted {
  color: #64748b;
  line-height: 1.7;
}

.login-form {
  display: grid;
  gap: 16px;
  margin-top: 20px;
}

.login-form label {
  display: grid;
  gap: 8px;
}

.login-form span,
.hint-card strong {
  color: #334155;
  font-size: 13px;
  font-weight: 700;
}

.login-form input {
  width: 100%;
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #ffffff;
  color: #0f172a;
  font: inherit;
  padding: 12px 14px;
}

.login-form input:focus {
  outline: none;
  border-color: #60a5fa;
  box-shadow: 0 0 0 4px rgba(96, 165, 250, 0.15);
}

.primary-btn {
  border: 1px solid #2563eb;
  border-radius: 999px;
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  padding: 12px 16px;
  font-size: 14px;
  font-weight: 800;
  cursor: pointer;
  box-shadow: 0 12px 24px rgba(37, 99, 235, 0.22);
}

.primary-btn:disabled {
  opacity: 0.7;
  cursor: not-allowed;
  box-shadow: none;
}

.feedback.error {
  margin: 16px 0 0;
  border-radius: 14px;
  padding: 12px 14px;
  font-size: 13px;
  background: #fef2f2;
  color: #b91c1c;
}

.hint-card {
  margin-top: 18px;
  border: 1px solid #dbeafe;
  border-radius: 18px;
  background: #eff6ff;
  padding: 14px 16px;
}

.hint-card p {
  margin: 6px 0 0;
  color: #1e3a8a;
}

.workspace-shell {
  width: 100%;
  min-height: 100vh;
  padding: 24px;
  background:
    radial-gradient(circle at top left, rgba(59, 130, 246, 0.12), transparent 22%),
    radial-gradient(circle at bottom right, rgba(16, 185, 129, 0.12), transparent 22%),
    linear-gradient(180deg, #f8fbff 0%, #eef4fb 100%);
}

.workspace-topbar {
  width: min(1720px, 100%);
  margin: 0 auto 16px;
}

.workspace-nav {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px;
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.82);
  box-shadow: 0 12px 24px rgba(15, 23, 42, 0.08);
}

.workspace-nav button {
  border: none;
  background: transparent;
  color: #475569;
  padding: 10px 18px;
  border-radius: 999px;
  font-size: 14px;
  font-weight: 800;
  cursor: pointer;
}

.workspace-nav button.active {
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  box-shadow: 0 10px 22px rgba(37, 99, 235, 0.2);
}
</style>
