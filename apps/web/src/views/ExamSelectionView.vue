<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { listExamDefinitions } from '@408zhentiqiang/frontend-shared/exams'
import { useAuth } from '../composables/useAuth'
import {
  buildRedirectLocationWithExam,
  resolveExamSelectionRedirectTarget
} from '../router/examRouteContext'

const route = useRoute()
const router = useRouter()
const {
  isLoggedIn,
  userName,
  userAvatar,
  openLoginDialog,
  openRegisterDialog,
  openAvatarDialog,
  logout
} = useAuth()
const activeExamCode = ref('')

const ACCENT_STYLES = {
  blue: {
    accent: '#2563eb',
    accentStrong: '#0f5bd7',
    ring: 'rgba(37, 99, 235, 0.2)',
    border: 'rgba(148, 163, 184, 0.24)',
    gradient:
      'linear-gradient(180deg, rgba(255, 255, 255, 0.97) 0%, rgba(237, 246, 255, 0.92) 55%, rgba(227, 240, 255, 0.88) 100%)',
    glow:
      'radial-gradient(circle at 50% 28%, rgba(59, 130, 246, 0.18) 0%, rgba(34, 211, 238, 0.1) 38%, rgba(255, 255, 255, 0) 72%)'
  },
  plum: {
    accent: '#7c3aed',
    accentStrong: '#6d28d9',
    ring: 'rgba(124, 58, 237, 0.18)',
    border: 'rgba(148, 163, 184, 0.24)',
    gradient:
      'linear-gradient(180deg, rgba(255, 255, 255, 0.97) 0%, rgba(248, 246, 255, 0.95) 60%, rgba(242, 240, 255, 0.9) 100%)',
    glow:
      'radial-gradient(circle at 50% 28%, rgba(124, 58, 237, 0.13) 0%, rgba(45, 212, 191, 0.08) 42%, rgba(255, 255, 255, 0) 74%)'
  }
}

const exams = computed(() =>
  listExamDefinitions().map((exam) => {
    const accent = ACCENT_STYLES[exam.workspaceCard.accentTone] || ACCENT_STYLES.blue
    return {
      ...exam,
      cardTitle: exam.workspaceCard.title,
      cardSubtitle: exam.workspaceCard.subtitle,
      iconKey: exam.workspaceCard.iconKey,
      accentTone: exam.workspaceCard.accentTone,
      accentStyle: {
        '--card-accent': accent.accent,
        '--card-accent-strong': accent.accentStrong,
        '--card-ring': accent.ring,
        '--card-border': accent.border,
        '--card-gradient': accent.gradient,
        '--card-glow': accent.glow
      }
    }
  })
)
const redirectTarget = computed(() => resolveExamSelectionRedirectTarget(route.query))

let navigationTimer = 0

function clearNavigationTimer() {
  if (navigationTimer) {
    window.clearTimeout(navigationTimer)
    navigationTimer = 0
  }
}

function handleSelectExam(examCode) {
  if (activeExamCode.value) return
  activeExamCode.value = examCode
  clearNavigationTimer()
  navigationTimer = window.setTimeout(() => {
    router.replace(buildRedirectLocationWithExam(redirectTarget.value, examCode))
  }, 120)
}

function handleLoginClick() {
  openLoginDialog()
}

function handleRegisterClick() {
  openRegisterDialog()
}

function handleProfileClick() {
  openAvatarDialog()
}

onBeforeUnmount(() => {
  clearNavigationTimer()
})
</script>

<template>
  <section class="welcome-view">
    <div class="welcome-background" aria-hidden="true">
      <div class="welcome-grid"></div>
      <div class="welcome-wash welcome-wash-left"></div>
      <div class="welcome-wash welcome-wash-right"></div>
    </div>

    <header class="welcome-header">
      <div class="welcome-brand">
        <span class="brand-mark">&lt;/&gt;</span>
        <div class="brand-copy">
          <strong>考研真题墙</strong>
          <span>Exam Workspace</span>
        </div>
      </div>

      <div class="welcome-auth">
        <template v-if="!isLoggedIn">
          <button type="button" class="auth-button auth-button-secondary" @click="handleLoginClick">登录</button>
          <button type="button" class="auth-button auth-button-primary" @click="handleRegisterClick">
            免费注册
          </button>
        </template>
        <template v-else>
          <button type="button" class="auth-profile user-pill" :title="userName" @click="handleProfileClick">
            <img :src="userAvatar" :alt="`${userName || '用户'}头像`" class="auth-avatar user-avatar" />
            <span class="user-name">{{ userName }}</span>
          </button>
          <button type="button" class="auth-button logout-btn" @click="logout">退出</button>
        </template>
      </div>
    </header>

    <main class="welcome-main">
      <div class="welcome-copy">
        <h1>选择你的专属备考阵地</h1>
        <p>选择后，我们将为你生成独立的知识图谱与刷题环境。全程沉浸，互不干扰。</p>
      </div>

      <div class="welcome-grid-cards">
        <button
          v-for="exam in exams"
          :key="exam.code"
          type="button"
          class="exam-card"
          :class="{
            'is-active': activeExamCode === exam.code,
            'is-dimmed': activeExamCode && activeExamCode !== exam.code
          }"
          :style="exam.accentStyle"
          @click="handleSelectExam(exam.code)"
        >
          <div class="exam-card-icon" :class="`tone-${exam.accentTone}`" aria-hidden="true">
            <span class="exam-card-icon-halo exam-card-icon-halo-primary"></span>
            <span class="exam-card-icon-halo exam-card-icon-halo-secondary"></span>
            <svg v-if="exam.iconKey === 'cpu-core'" viewBox="0 0 160 110" class="card-illustration">
              <defs>
                <linearGradient :id="`cpuStroke-${exam.code}`" x1="10%" x2="90%" y1="14%" y2="86%">
                  <stop offset="0%" stop-color="#22d3ee" />
                  <stop offset="48%" stop-color="#38bdf8" />
                  <stop offset="100%" stop-color="#2563eb" />
                </linearGradient>
                <linearGradient :id="`cpuFace-${exam.code}`" x1="18%" x2="82%" y1="16%" y2="88%">
                  <stop offset="0%" stop-color="rgba(255,255,255,0.92)" />
                  <stop offset="100%" stop-color="rgba(191,219,254,0.22)" />
                </linearGradient>
                <linearGradient :id="`cpuCore-${exam.code}`" x1="20%" x2="80%" y1="16%" y2="84%">
                  <stop offset="0%" stop-color="#67e8f9" />
                  <stop offset="100%" stop-color="#2563eb" />
                </linearGradient>
                <filter :id="`cpuShadow-${exam.code}`" x="-20%" y="-20%" width="140%" height="160%">
                  <feDropShadow dx="0" dy="8" stdDeviation="8" flood-color="rgba(37,99,235,0.2)" />
                </filter>
              </defs>
              <g :filter="`url(#cpuShadow-${exam.code})`">
                <rect
                  x="44"
                  y="18"
                  width="72"
                  height="72"
                  rx="18"
                  :fill="`url(#cpuFace-${exam.code})`"
                  :stroke="`url(#cpuStroke-${exam.code})`"
                  stroke-width="5"
                />
                <rect
                  x="60"
                  y="34"
                  width="40"
                  height="40"
                  rx="12"
                  :fill="`url(#cpuCore-${exam.code})`"
                  fill-opacity="0.16"
                  :stroke="`url(#cpuStroke-${exam.code})`"
                  stroke-width="4.5"
                />
              </g>
              <path
                d="M54 11v18M72 8v18M88 8v18M106 11v18M54 79v20M72 82v20M88 82v20M106 79v20M37 28h18M37 46h18M37 63h18M37 80h18M105 28h18M105 46h18M105 63h18M105 80h18"
                :stroke="`url(#cpuStroke-${exam.code})`"
                stroke-linecap="round"
                stroke-width="4.4"
              />
              <path
                d="M68 50h24M80 38v24"
                :stroke="`url(#cpuCore-${exam.code})`"
                stroke-linecap="round"
                stroke-width="5"
              />
              <circle cx="80" cy="54" r="6.5" fill="#dbeafe" opacity="0.92" />
              <circle cx="30" cy="20" r="5" fill="rgba(37,99,235,0.14)" />
              <circle cx="130" cy="84" r="6" fill="rgba(34,211,238,0.18)" />
            </svg>
            <svg v-else viewBox="0 0 160 110" class="card-illustration">
              <defs>
                <linearGradient :id="`logicStroke-${exam.code}`" x1="12%" x2="88%" y1="12%" y2="86%">
                  <stop offset="0%" stop-color="#2dd4bf" />
                  <stop offset="50%" stop-color="#60a5fa" />
                  <stop offset="100%" stop-color="#7c3aed" />
                </linearGradient>
                <linearGradient :id="`logicFace-${exam.code}`" x1="14%" x2="86%" y1="10%" y2="90%">
                  <stop offset="0%" stop-color="rgba(255,255,255,0.94)" />
                  <stop offset="100%" stop-color="rgba(233,213,255,0.3)" />
                </linearGradient>
                <filter :id="`logicShadow-${exam.code}`" x="-20%" y="-20%" width="140%" height="160%">
                  <feDropShadow dx="0" dy="8" stdDeviation="8" flood-color="rgba(124,58,237,0.18)" />
                </filter>
              </defs>
              <g :filter="`url(#logicShadow-${exam.code})`">
                <path
                  d="M58 24 91 12l34 19-33 13z"
                  :fill="`url(#logicFace-${exam.code})`"
                  :stroke="`url(#logicStroke-${exam.code})`"
                  stroke-width="4.2"
                  stroke-linejoin="round"
                />
                <path
                  d="M58 24v34l34 19V43z"
                  fill="rgba(124,58,237,0.12)"
                  :stroke="`url(#logicStroke-${exam.code})`"
                  stroke-width="4.2"
                  stroke-linejoin="round"
                />
                <path
                  d="M92 43v34l33-13V31z"
                  fill="rgba(45,212,191,0.15)"
                  :stroke="`url(#logicStroke-${exam.code})`"
                  stroke-width="4.2"
                  stroke-linejoin="round"
                />
              </g>
              <path d="M28 80h26M28 67h40M28 54h18" stroke="#7c3aed" stroke-linecap="round" stroke-width="5.2" />
              <circle cx="28" cy="80" r="6" fill="#2dd4bf" />
              <circle cx="54" cy="80" r="6" fill="#7c3aed" />
              <circle cx="68" cy="67" r="6" fill="#2dd4bf" />
              <circle cx="46" cy="54" r="6" fill="#7c3aed" />
              <circle cx="127" cy="73" r="6" fill="rgba(124,58,237,0.24)" />
            </svg>
          </div>

          <div class="exam-card-content">
            <div class="exam-card-head">
              <span class="exam-code">{{ exam.code }}</span>
            </div>
            <h2>{{ exam.cardTitle }}</h2>
            <p class="exam-card-subtitle">{{ exam.cardSubtitle }}</p>

            <div class="exam-section-pills">
              <span v-for="section in exam.sections" :key="section.code" class="section-pill">{{ section.label }}</span>
            </div>
          </div>

          <div class="exam-card-meta">
            <span class="meta-chip">
              <svg viewBox="0 0 20 20" aria-hidden="true">
                <path d="M4 6.5h12M6.5 4v5M13.5 4v5M5.5 9.5h9v5h-9z" />
              </svg>
              {{ exam.totalScore }} 分
            </span>
            <span class="meta-chip">
              <svg viewBox="0 0 20 20" aria-hidden="true">
                <circle cx="10" cy="10" r="6.8" />
                <path d="M10 6.5v4l2.7 1.7" />
              </svg>
              {{ exam.standardDurationMinutes }} 分钟
            </span>
          </div>
        </button>
      </div>
    </main>
  </section>
</template>

<style scoped>
.welcome-view {
  position: relative;
  min-height: 100vh;
  min-height: 100dvh;
  overflow: hidden;
  padding: 1.2rem clamp(1rem, 2.5vw, 1.75rem) 1.75rem;
  background:
    linear-gradient(180deg, #f7fbff 0%, #eef5ff 54%, #f6f8ff 100%);
}

.welcome-background,
.welcome-grid,
.welcome-wash {
  position: absolute;
  inset: 0;
}

.welcome-background {
  pointer-events: none;
}

.welcome-grid {
  background-image:
    linear-gradient(rgba(148, 163, 184, 0.12) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148, 163, 184, 0.12) 1px, transparent 1px);
  background-size: 30px 30px;
  mask-image: linear-gradient(180deg, rgba(15, 23, 42, 0.36) 0%, rgba(15, 23, 42, 0.12) 48%, transparent 88%);
}

.welcome-wash {
  opacity: 0.95;
}

.welcome-wash-left {
  background:
    radial-gradient(88% 70% at 0% 0%, rgba(59, 130, 246, 0.18) 0%, rgba(59, 130, 246, 0.06) 36%, transparent 72%);
}

.welcome-wash-right {
  background:
    radial-gradient(90% 72% at 100% 100%, rgba(124, 58, 237, 0.1) 0%, rgba(45, 212, 191, 0.05) 36%, transparent 74%);
}

.welcome-header,
.welcome-main {
  position: relative;
  z-index: 1;
}

.welcome-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.welcome-brand {
  display: inline-flex;
  align-items: center;
  gap: 0.8rem;
}

.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 3rem;
  height: 3rem;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.22);
  box-shadow: 0 18px 34px rgba(15, 23, 42, 0.08);
  color: #2563eb;
  font-family: 'Fira Code', 'Courier New', Consolas, Monaco, monospace;
  font-size: 0.95rem;
  font-weight: 700;
}

.brand-copy {
  display: grid;
  gap: 0.18rem;
}

.brand-copy strong {
  color: #0f172a;
  font-size: 1rem;
  font-weight: 800;
}

.brand-copy span {
  color: #64748b;
  font-size: 0.76rem;
  font-weight: 600;
  text-transform: uppercase;
}

.welcome-auth {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
}

.auth-button,
.auth-profile {
  min-height: 2.7rem;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.26);
  background: rgba(255, 255, 255, 0.78);
  color: #0f172a;
  font-size: 0.9rem;
  font-weight: 700;
  box-shadow: 0 16px 30px rgba(15, 23, 42, 0.08);
  backdrop-filter: blur(18px);
}

.auth-button {
  padding: 0.62rem 1rem;
  cursor: pointer;
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease,
    border-color 0.18s ease,
    background 0.18s ease;
}

.auth-button:hover,
.auth-profile:hover {
  transform: translateY(-1px);
  border-color: rgba(37, 99, 235, 0.26);
  box-shadow: 0 20px 36px rgba(37, 99, 235, 0.12);
}

.auth-button-primary {
  border-color: rgba(37, 99, 235, 0.42);
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 54%, #1d4ed8 100%);
  color: #ffffff;
  box-shadow:
    0 18px 32px rgba(37, 99, 235, 0.18),
    inset 0 1px 0 rgba(255, 255, 255, 0.22);
}

.auth-button-secondary {
  background: rgba(255, 255, 255, 0.82);
}

.auth-profile {
  display: inline-flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0.38rem 0.85rem 0.38rem 0.45rem;
  cursor: pointer;
}

.auth-avatar {
  width: 1.85rem;
  height: 1.85rem;
  border-radius: 999px;
  object-fit: cover;
  background: #dbeafe;
}

.welcome-main {
  width: min(1120px, 100%);
  min-height: calc(100vh - 4.8rem);
  min-height: calc(100dvh - 4.8rem);
  margin: 0 auto;
  display: grid;
  align-content: center;
  justify-items: center;
  gap: 2rem;
  padding: clamp(2rem, 8vh, 5rem) 0 0.8rem;
}

.welcome-copy {
  display: grid;
  justify-items: center;
  gap: 0.9rem;
  max-width: 42rem;
  text-align: center;
  animation: fade-lift 180ms ease-out both;
}

.welcome-copy h1,
.welcome-copy p {
  margin: 0;
}

.welcome-copy h1 {
  color: #0f172a;
  font-size: clamp(2rem, 3vw, 3.35rem);
  font-weight: 900;
  line-height: 1.08;
}

.welcome-copy p {
  color: #64748b;
  font-size: clamp(0.98rem, 1.4vw, 1.08rem);
  line-height: 1.75;
}

.welcome-grid-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(320px, 360px));
  justify-content: center;
  gap: 1.1rem;
  width: 100%;
}

.exam-card {
  position: relative;
  display: grid;
  grid-template-rows: auto 1fr auto;
  gap: 1rem;
  min-height: 280px;
  padding: 1.15rem;
  border-radius: 8px;
  border: 1px solid var(--card-border);
  background: var(--card-gradient);
  box-shadow:
    0 26px 60px rgba(15, 23, 42, 0.09),
    inset 0 1px 0 rgba(255, 255, 255, 0.65);
  text-align: left;
  cursor: pointer;
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease,
    border-color 0.18s ease,
    opacity 0.18s ease;
  animation: fade-lift 180ms ease-out both;
}

.exam-card:nth-child(2) {
  animation-delay: 40ms;
}

.exam-card::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: var(--card-glow);
  opacity: 0.95;
}

.exam-card > * {
  position: relative;
  z-index: 1;
}

.exam-card:hover {
  transform: translateY(-4px);
  border-color: color-mix(in srgb, var(--card-accent) 56%, #ffffff 44%);
  box-shadow:
    0 30px 68px rgba(15, 23, 42, 0.12),
    0 0 0 1px var(--card-ring);
}

.exam-card:focus-visible {
  outline: none;
  border-color: var(--card-accent);
  box-shadow:
    0 0 0 3px color-mix(in srgb, var(--card-accent) 18%, #ffffff 82%),
    0 26px 60px rgba(15, 23, 42, 0.12);
}

.exam-card.is-active {
  transform: scale(0.985);
  border-color: var(--card-accent);
  box-shadow:
    0 24px 62px rgba(15, 23, 42, 0.12),
    0 0 0 1px var(--card-ring);
}

.exam-card.is-dimmed {
  opacity: 0.56;
}

.exam-card-icon {
  position: relative;
  display: grid;
  place-items: center;
  min-height: 7.4rem;
  overflow: hidden;
}

.exam-card-icon::before {
  content: '';
  position: absolute;
  inset: 0.2rem 0.3rem auto;
  height: 6.25rem;
  border-radius: 24px;
  background:
    radial-gradient(circle at 50% 26%, rgba(255, 255, 255, 0.7) 0%, rgba(255, 255, 255, 0.14) 54%, transparent 76%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.24) 0%, rgba(255, 255, 255, 0) 100%);
  opacity: 0.9;
}

.exam-card-icon-halo {
  position: absolute;
  border-radius: 999px;
  filter: blur(20px);
  opacity: 0.7;
}

.exam-card-icon-halo-primary {
  width: 6.2rem;
  height: 6.2rem;
  top: 0.2rem;
  left: 50%;
  transform: translateX(-64%);
  background: color-mix(in srgb, var(--card-accent) 24%, #ffffff 76%);
}

.exam-card-icon-halo-secondary {
  width: 4.4rem;
  height: 4.4rem;
  top: 1.1rem;
  left: 50%;
  transform: translateX(-2%);
  background: color-mix(in srgb, var(--card-accent) 14%, #ffffff 86%);
}

.card-illustration {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 9.2rem;
  height: auto;
  filter: drop-shadow(0 10px 20px rgba(15, 23, 42, 0.08));
}

.exam-card-head {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  margin-bottom: 0.52rem;
}

.exam-code {
  display: inline-flex;
  align-items: center;
  min-height: 1.7rem;
  border-radius: 999px;
  padding: 0.22rem 0.62rem;
  font-size: 0.72rem;
  font-weight: 800;
}

.exam-code {
  color: var(--card-accent-strong);
  background: color-mix(in srgb, var(--card-accent) 11%, #ffffff 89%);
}

.exam-card-content {
  display: grid;
  align-content: start;
}

.exam-card-content h2,
.exam-card-subtitle {
  margin: 0;
}

.exam-card-content h2 {
  color: #0f172a;
  font-size: 1.42rem;
  font-weight: 900;
  line-height: 1.15;
}

.exam-card-subtitle {
  margin-top: 0.38rem;
  color: #526277;
  font-size: 0.94rem;
  line-height: 1.65;
}

.exam-section-pills {
  display: flex;
  flex-wrap: wrap;
  column-gap: 0.42rem;
  row-gap: 0.52rem;
  margin-top: 0.9rem;
}

.section-pill,
.meta-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.34rem;
  border-radius: 999px;
  min-height: 1.7rem;
  font-size: 0.76rem;
  font-weight: 700;
}

.section-pill {
  padding: 0.2rem 0.56rem;
  border: 1px solid color-mix(in srgb, var(--card-accent) 18%, #e2e8f0 82%);
  background: rgba(255, 255, 255, 0.7);
  color: #334155;
}

.exam-card-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
  padding-top: 0.85rem;
  border-top: 1px solid rgba(226, 232, 240, 0.82);
}

.meta-chip {
  padding: 0.24rem 0.6rem;
  color: #475569;
  background: rgba(255, 255, 255, 0.62);
  border: 1px solid rgba(148, 163, 184, 0.16);
}

.meta-chip svg {
  width: 0.95rem;
  height: 0.95rem;
  stroke: var(--card-accent);
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
  stroke-width: 1.8;
}

@keyframes fade-lift {
  from {
    opacity: 0;
    transform: translateY(12px);
  }

  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (max-width: 900px) {
  .welcome-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .welcome-auth {
    width: 100%;
    justify-content: flex-end;
    flex-wrap: wrap;
  }

  .welcome-main {
    align-content: start;
    padding-top: clamp(2.5rem, 11vh, 4.25rem);
    gap: 1.5rem;
  }

  .welcome-grid-cards {
    grid-template-columns: minmax(0, 1fr);
    max-width: 25rem;
  }
}

@media (max-width: 640px) {
  .welcome-view {
    padding: 1rem 0.9rem 1.5rem;
  }

  .welcome-brand {
    width: 100%;
  }

  .welcome-auth {
    justify-content: flex-start;
  }

  .auth-button {
    min-width: calc(50% - 0.3rem);
    justify-content: center;
  }

  .auth-profile {
    max-width: 100%;
  }

  .auth-profile span {
    max-width: 9rem;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .welcome-main {
    min-height: auto;
  }

  .welcome-copy h1 {
    font-size: 2rem;
  }

  .exam-card {
    min-height: 0;
  }
}
</style>
