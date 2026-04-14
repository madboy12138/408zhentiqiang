<script setup>
/**
 * LoginDialog
 * 登录弹层组件，负责账号输入、提交与错误提示展示。
 */
import { computed, reactive, ref, watch } from 'vue'

const props = defineProps({
  isOpen: {
    type: Boolean,
    default: false
  },
  mode: {
    type: String,
    default: 'login'
  },
  loading: {
    type: Boolean,
    default: false
  },
  errorText: {
    type: String,
    default: ''
  },
  examTitle: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['close', 'submit', 'update:mode', 'forgot-password'])

const form = reactive({
  name: '',
  account: '',
  password: '',
  confirmPassword: ''
})

const localError = ref('')
const showPassword = ref(false)
const isRegister = computed(() => props.mode === 'register')
const dialogSubtitle = computed(() => {
  if (!props.examTitle) {
    return isRegister.value ? '注册你的备考账号' : '登录你的备考账号'
  }
  return isRegister.value ? `注册你的 ${props.examTitle}账号` : `登录你的 ${props.examTitle}账号`
})
const canSubmit = computed(() => {
  if (!form.account.trim() || !form.password) return false
  if (!isRegister.value) return true
  return Boolean(form.confirmPassword)
})

watch(
  () => props.isOpen,
  (next) => {
    if (!next) {
      form.name = ''
      form.account = ''
      form.password = ''
      form.confirmPassword = ''
      localError.value = ''
      showPassword.value = false
    }
  }
)

watch(
  () => props.mode,
  () => {
    localError.value = ''
    form.password = ''
    form.confirmPassword = ''
    showPassword.value = false
  }
)

function onSubmit() {
  localError.value = ''

  if (!form.account.trim()) {
    localError.value = '请输入账号'
    return
  }

  if (!form.password) {
    localError.value = '请输入密码'
    return
  }

  if (isRegister.value) {
    if (form.password.length < 6) {
      localError.value = '密码至少 6 位'
      return
    }
    if (form.password !== form.confirmPassword) {
      localError.value = '两次输入的密码不一致'
      return
    }
  }

  emit('submit', { name: form.name, account: form.account, password: form.password })
}

function switchMode(nextMode) {
  emit('update:mode', nextMode)
}
</script>

<template>
  <Transition name="overlay-fade">
    <div v-if="isOpen" class="login-mask" @click="emit('close')"></div>
  </Transition>
  <Transition name="dialog-pop">
    <section v-if="isOpen" class="login-dialog" role="dialog" aria-modal="true" :aria-label="isRegister ? '注册' : '登录'">
      <button type="button" class="close-btn" aria-label="关闭" @click="emit('close')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M18 6L6 18M6 6l12 12" />
        </svg>
      </button>

      <header class="dialog-head">
        <h3>{{ isRegister ? '创建账号' : '欢迎回来' }}</h3>
        <p>{{ dialogSubtitle }}</p>
      </header>

      <div class="dialog-body">
        <label v-if="isRegister">
          <span>昵称（可选）</span>
          <input v-model="form.name" type="text" placeholder="不填则默认使用账号" />
        </label>

        <label>
          <span>账号</span>
          <div class="input-shell">
            <span class="prefix-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M20 21a8 8 0 0 0-16 0" />
                <circle cx="12" cy="7" r="4" />
              </svg>
            </span>
            <input v-model="form.account" type="text" placeholder="请输入账号" />
          </div>
        </label>

        <label>
          <span>密码</span>
          <div class="input-shell has-suffix">
            <span class="prefix-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <rect x="3" y="11" width="18" height="10" rx="2" ry="2" />
                <path d="M7 11V7a5 5 0 0 1 10 0v4" />
              </svg>
            </span>
            <input
              v-model="form.password"
              :type="showPassword ? 'text' : 'password'"
              placeholder="请输入密码"
              @keyup.enter="onSubmit"
            />
            <button
              type="button"
              class="suffix-btn"
              :aria-label="showPassword ? '隐藏密码' : '显示密码'"
              @click="showPassword = !showPassword"
            >
              <svg v-if="!showPassword" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8S1 12 1 12Z" />
                <circle cx="12" cy="12" r="3" />
              </svg>
              <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M17.94 17.94A10.9 10.9 0 0 1 12 20C5 20 1 12 1 12a21.76 21.76 0 0 1 5.06-6.94" />
                <path d="M9.9 4.24A10.94 10.94 0 0 1 12 4c7 0 11 8 11 8a22.13 22.13 0 0 1-3.1 4.44" />
                <path d="M14.12 14.12a3 3 0 1 1-4.24-4.24" />
                <path d="M1 1l22 22" />
              </svg>
            </button>
          </div>
        </label>

        <label v-if="isRegister">
          <span>确认密码</span>
          <div class="input-shell">
            <span class="prefix-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <rect x="3" y="11" width="18" height="10" rx="2" ry="2" />
                <path d="M7 11V7a5 5 0 0 1 10 0v4" />
              </svg>
            </span>
            <input v-model="form.confirmPassword" type="password" placeholder="请再次输入密码" @keyup.enter="onSubmit" />
          </div>
        </label>

        <p v-if="!isRegister" class="forgot-line">
          <a href="#" class="forgot-link" @click.prevent="emit('forgot-password')">忘记密码？</a>
        </p>

        <p v-if="localError || errorText" class="error-text">{{ localError || errorText }}</p>

        <button type="button" class="submit-btn" :disabled="loading || !canSubmit" @click="onSubmit">
          {{ loading ? (isRegister ? '注册中...' : '登录中...') : (isRegister ? '注册并登录' : '登录') }}
        </button>

        <p class="assist-text">
          {{ isRegister ? '已有账号？' : '还没有账号？' }}
          <a href="#" class="text-link" @click.prevent="switchMode(isRegister ? 'login' : 'register')">
            {{ isRegister ? '立即登录' : '立即注册' }}
          </a>
        </p>
      </div>
    </section>
  </Transition>
</template>

<style scoped>
.login-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  z-index: 40;
}

.login-dialog {
  position: fixed;
  z-index: 41;
  width: min(420px, calc(100vw - 2rem));
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  border: 1px solid #e5e7eb;
  border-radius: 24px;
  background: #ffffff;
  box-shadow: 0 24px 70px rgba(15, 23, 42, 0.18);
  padding: 1.6rem;
}

.dialog-head {
  display: grid;
  gap: 0.45rem;
  justify-items: center;
  text-align: center;
  margin-bottom: 1.2rem;
}

.dialog-head h3 {
  margin: 0;
  font-size: 1.5rem;
  line-height: 1.2;
  font-weight: 700;
  color: #111827;
}

.close-btn {
  position: absolute;
  top: 0.85rem;
  right: 0.85rem;
  width: 2rem;
  height: 2rem;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: #6b7280;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.close-btn:hover {
  background: #f3f4f6;
  color: #111827;
}

.close-btn svg {
  width: 1rem;
  height: 1rem;
}

.dialog-head p {
  margin: 0;
  color: #9ca3af;
  font-size: 0.9rem;
}

.dialog-body {
  display: grid;
  gap: 0.85rem;
}

label {
  display: grid;
  gap: 0.42rem;
}

label span {
  font-size: 0.82rem;
  color: #4b5563;
  font-weight: 500;
}

input {
  width: 100%;
  border: 1px solid #d1d5db;
  border-radius: 12px;
  background: #f9fafb;
  min-height: 2.9rem;
  padding: 0.68rem 0.78rem;
  font-size: 0.9rem;
  color: #111827;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.input-shell {
  position: relative;
}

.input-shell input {
  padding-left: 2.45rem;
}

.input-shell.has-suffix input {
  padding-right: 2.45rem;
}

.prefix-icon {
  position: absolute;
  left: 0.78rem;
  top: 50%;
  transform: translateY(-50%);
  color: #9ca3af;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  pointer-events: none;
}

.prefix-icon svg {
  width: 1rem;
  height: 1rem;
}

.suffix-btn {
  position: absolute;
  right: 0.55rem;
  top: 50%;
  transform: translateY(-50%);
  border: none;
  width: 1.8rem;
  height: 1.8rem;
  border-radius: 999px;
  background: transparent;
  color: #9ca3af;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.suffix-btn svg {
  width: 1rem;
  height: 1rem;
}

.suffix-btn:hover {
  background: #f3f4f6;
  color: #6b7280;
}

input:focus,
input:focus-visible {
  outline: none;
  background: #ffffff;
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12);
}

.forgot-line {
  margin: -0.2rem 0 0;
  text-align: right;
}

.forgot-link {
  font-size: 0.78rem;
  color: #9ca3af;
  text-decoration: none;
}

.forgot-link:hover {
  color: #3b82f6;
}

.error-text {
  margin: 0;
  font-size: 0.8rem;
  color: #dc2626;
}

.assist-text {
  margin: 0.2rem 0 0;
  font-size: 0.8rem;
  color: #6b7280;
  text-align: center;
}

.text-link {
  border: none;
  background: transparent;
  color: #3b82f6;
  text-decoration: none;
  padding: 0;
  margin-left: 0.22rem;
  font-size: inherit;
  cursor: pointer;
}

.text-link:hover {
  text-decoration: underline;
}

.submit-btn {
  border: none;
  width: 100%;
  border-radius: 12px;
  background: #2563eb;
  color: #fff;
  min-height: 2.9rem;
  padding: 0.72rem 0.75rem;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s, transform 0.15s;
}

.submit-btn:hover:not(:disabled) {
  background: #1d4ed8;
  transform: translateY(-1px);
}

.submit-btn:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}
</style>
