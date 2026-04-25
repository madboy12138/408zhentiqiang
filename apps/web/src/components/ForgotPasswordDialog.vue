<script setup>
/**
 * ForgotPasswordDialog
 * 忘记密码弹层：获取验证码并重置密码。
 */
import { reactive, ref, watch } from 'vue'

const props = defineProps({
  isOpen: {
    type: Boolean,
    default: false
  },
  loading: {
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
  devCode: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['close', 'request-code', 'submit'])

const form = reactive({
  account: '',
  code: '',
  newPassword: '',
  confirmPassword: ''
})

const localError = ref('')

watch(
  () => props.isOpen,
  (next) => {
    if (!next) {
      form.account = ''
      form.code = ''
      form.newPassword = ''
      form.confirmPassword = ''
      localError.value = ''
    }
  }
)

function onRequestCode() {
  localError.value = ''
  if (!form.account.trim()) {
    localError.value = '请输入账号'
    return
  }
  emit('request-code', form.account.trim())
}

function onSubmit() {
  localError.value = ''

  if (!form.account.trim()) {
    localError.value = '请输入账号'
    return
  }
  if (!form.code.trim()) {
    localError.value = '请输入验证码'
    return
  }
  if (!form.newPassword) {
    localError.value = '请输入新密码'
    return
  }
  if (form.newPassword.length < 6) {
    localError.value = '新密码至少 6 位'
    return
  }
  if (form.newPassword !== form.confirmPassword) {
    localError.value = '两次输入的新密码不一致'
    return
  }

  emit('submit', {
    account: form.account.trim(),
    code: form.code.trim(),
    newPassword: form.newPassword
  })
}
</script>

<template>
  <Transition name="overlay-fade">
    <div v-if="isOpen" class="dialog-mask" @click="emit('close')"></div>
  </Transition>
  <Transition name="dialog-pop">
    <section v-if="isOpen" class="dialog" role="dialog" aria-modal="true" aria-label="重置密码">
      <button type="button" class="close-btn" aria-label="关闭" @click="emit('close')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M18 6L6 18M6 6l12 12" />
        </svg>
      </button>

      <header class="dialog-head">
        <h3>重置密码</h3>
        <p>请输入账号、验证码和新密码</p>
      </header>

      <div class="dialog-body">
        <label>
          <span>账号</span>
          <input v-model="form.account" type="text" placeholder="请输入账号" />
        </label>

        <label>
          <span>验证码</span>
          <div class="code-row">
            <input v-model="form.code" type="text" maxlength="6" placeholder="请输入 6 位验证码" />
            <button type="button" class="code-btn" :disabled="loading" @click="onRequestCode">获取验证码</button>
          </div>
        </label>

        <label>
          <span>新密码</span>
          <input v-model="form.newPassword" type="password" placeholder="请输入新密码" />
        </label>

        <label>
          <span>确认新密码</span>
          <input v-model="form.confirmPassword" type="password" placeholder="请再次输入新密码" @keyup.enter="onSubmit" />
        </label>

        <p v-if="localError || errorText" class="error-text">{{ localError || errorText }}</p>
        <p v-if="successText" class="success-text">{{ successText }}</p>
        <p v-if="devCode" class="dev-code-tip">开发验证码：{{ devCode }}</p>

        <button type="button" class="submit-btn" :disabled="loading" @click="onSubmit">
          {{ loading ? '提交中...' : '重置密码' }}
        </button>
      </div>
    </section>
  </Transition>
</template>

<style scoped>
.dialog-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.42);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  z-index: 42;
}

.dialog {
  position: fixed;
  z-index: 43;
  width: min(440px, calc(100vw - 2rem));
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

.dialog-head {
  display: grid;
  gap: 0.4rem;
  justify-items: center;
  text-align: center;
  margin-bottom: 1.1rem;
}

.dialog-head h3 {
  margin: 0;
  font-size: 1.4rem;
  font-weight: 700;
  color: #111827;
}

.dialog-head p {
  margin: 0;
  color: #9ca3af;
  font-size: 0.9rem;
}

.dialog-body {
  display: grid;
  gap: 0.78rem;
}

label {
  display: grid;
  gap: 0.4rem;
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

input:focus,
input:focus-visible {
  outline: none;
  background: #ffffff;
  border-color: rgba(59, 130, 246, 0.4);
  box-shadow: 0 0 0 4px color-mix(in srgb, var(--card-accent, #3b82f6) 12%, transparent), 0 4px 12px rgba(15, 23, 42, 0.04);
}

.code-row {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 0.55rem;
}

.code-btn {
  min-height: 2.9rem;
  border: 1px solid rgba(226, 232, 240, 0.8);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.6);
  color: #475569;
  padding: 0 0.9rem;
  font-weight: 700;
  cursor: pointer;
  transition: border-color 0.2s ease, background-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease;
}

.code-btn:hover:not(:disabled) {
  border-color: color-mix(in srgb, var(--card-accent, #3b82f6) 40%, transparent);
  background: rgba(255, 255, 255, 0.95);
  color: var(--card-accent-strong, #1d4ed8);
  box-shadow: 0 6px 12px rgba(15, 23, 42, 0.04);
}

.error-text {
  margin: 0;
  font-size: 0.8rem;
  color: #dc2626;
}

.success-text {
  margin: 0;
  font-size: 0.8rem;
  color: #166534;
}

.dev-code-tip {
  margin: 0;
  font-size: 0.78rem;
  color: #1d4ed8;
  background: #eff6ff;
  border-radius: 8px;
  padding: 0.35rem 0.55rem;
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

.submit-btn:disabled,
.code-btn:disabled {
  opacity: 0.58;
  cursor: not-allowed;
  box-shadow: none;
}
</style>
