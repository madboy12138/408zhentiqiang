<script setup>
import { computed, reactive } from 'vue'
import { useAdminAuthStore } from '../stores/admin/useAdminAuthStore'

const adminAuth = useAdminAuthStore()
const form = reactive({
  account: 'admin',
  password: 'admin123456'
})

const showDevSeedHint =
  typeof window !== 'undefined' && ['127.0.0.1', 'localhost', '::1'].includes(window.location.hostname)

const errorText = computed(() => adminAuth.loginError.value)
const loginLoading = adminAuth.loginLoading

async function submitLogin() {
  await adminAuth.submitLogin({
    account: form.account,
    password: form.password
  })
}
</script>

<template>
  <div class="shell">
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

        <button type="submit" class="primary-btn" :disabled="loginLoading">
          {{ loginLoading ? '登录中...' : '进入管理台' }}
        </button>
      </form>

      <p v-if="errorText" class="feedback error">{{ errorText }}</p>

      <div v-if="showDevSeedHint" class="hint-card">
        <strong>开发环境默认账号</strong>
        <p>账号：`admin`</p>
        <p>密码：`admin123456`</p>
        <p class="muted">可在 `apps/api/.env` 里用 `ADMIN_SEED_*` 覆盖。</p>
      </div>
    </section>
  </div>
</template>

<style scoped>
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
</style>
