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
  background: rgba(15, 23, 42, 0.42);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  z-index: 40;
}

.login-dialog {
  position: fixed;
  z-index: 41;
  width: min(420px, calc(100vw - 2rem));
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  border: 1px solid rgba(255, 255, 255, 0.6);
  border-radius: 24px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.88) 0%, rgba(248, 250, 252, 0.82) 100%);
  box-shadow: 0 24px 70px rgba(15, 23, 42, 0.16);
  backdrop-filter: blur(24px);
  -webkit-backdrop-filter: blur(24px);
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
  border: 1px solid rgba(226, 232, 240, 0.8);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.6);
  color: #64748b;
  display: inline-flex;
  align-items: center;
  justify-content: center;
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
  border: 1px solid rgba(255, 255, 255, 0.8);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.5);
  min-height: 2.9rem;
  padding: 0.68rem 0.78rem;
  font-size: 0.9rem;
  color: #0f172a;
  font-weight: 600;
  transition: background-color 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
  box-shadow: inset 0 2px 4px rgba(15, 23, 42, 0.02), 0 2px 8px rgba(15, 23, 42, 0.02);
}

input::placeholder {
  color: #94a3b8;
  font-weight: 500;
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
  color: #94a3b8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  pointer-events: none;
  transition: color 0.2s ease, transform 0.2s ease;
}

.input-shell:focus-within .prefix-icon {
  color: var(--card-accent, #3b82f6);
  transform: translateY(-50%) scale(1.05);
}

.prefix-icon svg {
  width: 1.1rem;
  height: 1.1rem;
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
  color: #94a3b8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background-color 0.2s ease, color 0.2s ease;
}

.suffix-btn svg {
  width: 1rem;
  height: 1rem;
}

.suffix-btn:hover {
  background: rgba(255, 255, 255, 0.6);
  color: #475569;
}

input:focus,
input:focus-visible {
  outline: none;
  background: #ffffff;
  border-color: rgba(59, 130, 246, 0.4);
  box-shadow: 0 0 0 4px color-mix(in srgb, var(--card-accent, #3b82f6) 12%, transparent), 0 4px 12px rgba(15, 23, 42, 0.04);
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
  border: 1px solid transparent;
  width: 100%;
  border-radius: 12px;
  background: linear-gradient(135deg, var(--card-accent, #3b82f6) 0%, var(--card-accent-strong, #1d4ed8) 100%);
  color: #ffffff;
  min-height: 2.9rem;
  padding: 0.72rem 0.75rem;
  font-size: 1rem;
  font-weight: 700;
  cursor: pointer;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.2),
    0 10px 24px color-mix(in srgb, var(--card-accent, #3b82f6) 18%, rgba(15, 23, 42, 0.04));
  transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease;
}

.submit-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  filter: brightness(1.03);
  box-shadow: 0 14px 30px color-mix(in srgb, var(--card-accent, #3b82f6) 24%, rgba(15, 23, 42, 0.08));
}

.submit-btn:disabled {
  opacity: 0.58;
  cursor: not-allowed;
  box-shadow: none;
}
</style>
