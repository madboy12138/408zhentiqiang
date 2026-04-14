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

        <p v-if="devCode" class="dev-code-tip">开发环境验证码：{{ devCode }}</p>
        <p v-if="localError || errorText" class="error-text">{{ localError || errorText }}</p>
        <p v-if="successText" class="success-text">{{ successText }}</p>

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
  background: rgba(15, 23, 42, 0.45);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  z-index: 42;
}

.dialog {
  position: fixed;
  z-index: 43;
  width: min(440px, calc(100vw - 2rem));
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  border: 1px solid #e5e7eb;
  border-radius: 24px;
  background: #ffffff;
  box-shadow: 0 24px 70px rgba(15, 23, 42, 0.18);
  padding: 1.6rem;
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
  border: 1px solid #d1d5db;
  border-radius: 12px;
  background: #f9fafb;
  min-height: 2.9rem;
  padding: 0.68rem 0.78rem;
  font-size: 0.9rem;
  color: #111827;
  transition: border-color 0.2s, box-shadow 0.2s;
}

input:focus,
input:focus-visible {
  outline: none;
  background: #ffffff;
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12);
}

.code-row {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 0.55rem;
}

.code-btn {
  min-height: 2.9rem;
  border: 1px solid #d1d5db;
  border-radius: 12px;
  background: #ffffff;
  color: #374151;
  padding: 0 0.9rem;
  cursor: pointer;
}

.code-btn:hover:not(:disabled) {
  border-color: #93c5fd;
  color: #1d4ed8;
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

.submit-btn:disabled,
.code-btn:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}
</style>
