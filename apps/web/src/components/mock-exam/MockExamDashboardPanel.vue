<script setup>
import ExamWorkspaceIllustration from '../workspace/ExamWorkspaceIllustration.vue'

defineProps({
  currentExamTitle: String,
  currentExamSubtitle: String,
  currentExamWorkspaceCard: Object,
  heroMeta: Object,
  dashboardStats: Array,
  heroTagList: Array,
  heroBannerVisible: Boolean,
  heroBannerActionMode: String,
  heroBannerStateLabel: String,
  heroBannerText: String,
  creating: Boolean,
  selectedYearCard: Object,
  heroBannerActionLabel: String,
  actionErrorText: String,
  statsLoading: Boolean,
  analyticsReady: Boolean,
  statsErrorText: String,
  heroFooterStats: Array,
  routeQueryExam: String
})

defineEmits(['show-history', 'hero-action'])
</script>

<template>
  <section class="dashboard-panel">
    <section class="hero-panel learn-hero-panel">
      <div class="hero-main">
        <div class="hero-content">
          <div class="hero-card-head">
            <div class="hero-copy">
              <p class="hero-kicker">{{ currentExamTitle }}</p>
              <h2>{{ heroMeta?.title }}</h2>
              <p>{{ heroMeta?.summary }}</p>
            </div>

            <div v-if="heroBannerVisible" class="hero-actions">
              <button
                type="button"
                class="learn-btn learn-btn-primary hero-primary-cta btn-large"
                :class="{ 'is-review-cta': heroBannerActionMode === 'review' }"
                :disabled="creating || !selectedYearCard"
                @click="$emit('hero-action')"
              >
                <span>{{ creating ? '创建中...' : heroBannerActionLabel }}</span>
                <svg viewBox="0 0 20 20" aria-hidden="true">
                  <path d="M4.75 10h10.5" />
                  <path d="m10.75 5 4.5 5-4.5 5" />
                </svg>
              </button>
              <button 
                v-if="heroMeta?.secondaryActionLabel"
                type="button" 
                class="learn-btn learn-btn-secondary btn-large" 
                @click="$emit('show-history')"
              >
                {{ heroMeta.secondaryActionLabel }}
              </button>
            </div>
          </div>

          <div class="hero-stats-row">
            <div class="hero-primary-stat">
              <span>{{ dashboardStats?.[0]?.label || '本年均分' }}</span>
              <strong>{{ dashboardStats?.[0]?.value || '--' }}</strong>
              <p>{{ dashboardStats?.[0]?.detail || '暂无' }}</p>
            </div>

            <div v-if="heroTagList?.length" class="hero-tags">
              <span v-for="item in heroTagList" :key="item.label" class="status-tag" :class="item.tone">
                {{ item.label }}
              </span>
            </div>
          </div>
        </div>

        <div class="hero-visual" aria-hidden="true">
          <span class="hero-visual-halo"></span>
          <ExamWorkspaceIllustration
            :icon-key="currentExamWorkspaceCard?.iconKey || 'cpu-core'"
            :id-prefix="`mock-hero-${routeQueryExam || 'default'}`"
            class="hero-visual-art"
          />
        </div>
      </div>

      <div v-if="heroFooterStats?.length" class="hero-footer-stats">
        <article
          v-for="item in heroFooterStats"
          :key="item.key"
          class="hero-footer-stat stat-card learn-glass-panel"
          :class="[`metric-${item.key}`]"
        >
          <div class="hero-footer-icon" :class="`icon-${item.icon}`" aria-hidden="true">
            <svg v-if="item.icon === 'trend'" viewBox="0 0 20 20">
              <path d="M4 13.5 8 9.5l2.8 2.8L16 7" />
              <path d="M12.5 7H16v3.5" />
            </svg>
            <svg v-else-if="item.icon === 'feedback'" viewBox="0 0 20 20">
              <path d="M4.5 5.5h11" />
              <path d="M4.5 10h8" />
              <path d="M4.5 14.5h6" />
            </svg>
            <svg v-else-if="item.icon === 'clock'" viewBox="0 0 20 20">
              <circle cx="10" cy="10" r="6.5" />
              <path d="M10 6.5v3.9l2.5 1.8" />
            </svg>
            <svg v-else viewBox="0 0 20 20">
              <circle cx="10" cy="10" r="6.5" />
              <path d="m10 6.5 1.2 2.4 2.6.4-1.9 1.9.5 2.7-2.4-1.3-2.4 1.3.5-2.7-1.9-1.9 2.6-.4z" />
            </svg>
          </div>
          <div class="hero-footer-copy">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
            <p>{{ item.detail }}</p>
          </div>
        </article>
      </div>

      <p v-if="actionErrorText" class="error-text">{{ actionErrorText }}</p>
    </section>
    <div v-if="statsLoading && !analyticsReady" class="state dashboard-state learn-glass-panel">数据加载中...</div>
    <div v-else-if="statsErrorText && !analyticsReady" class="state error dashboard-state learn-glass-panel">
      <strong>数据暂不可用</strong>
      <p>{{ statsErrorText }}</p>
    </div>
  </section>
</template>

<style scoped>
.dashboard-panel {
  display: grid;
  gap: 16px;
}

.hero-panel {
  position: relative;
  overflow: hidden;
  padding: 32px;
  border-radius: 20px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.5));
  backdrop-filter: blur(8px);
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.6));
}

.hero-main {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(260px, 340px);
  gap: 24px;
  align-items: center;
}

.hero-content {
  display: grid;
  gap: 20px;
  min-width: 0;
}

.hero-card-head {
  display: grid;
  gap: 20px;
}

.hero-copy {
  display: grid;
  gap: 12px;
}

.hero-kicker {
  margin: 0;
  color: var(--card-accent-strong, #3b82f6);
  font-size: 0.9rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.hero-copy h2 {
  margin: 0;
  color: var(--text-main, #0f172a);
  font-size: clamp(2.2rem, 4vw, 3.6rem);
  line-height: 1.1;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.hero-copy p {
  margin: 0;
  color: var(--text-muted, #64748b);
  line-height: 1.6;
}

.hero-stats-row {
  display: flex;
  align-items: flex-end;
  gap: 32px;
  margin-top: 12px;
}

.hero-primary-stat {
  display: grid;
  gap: 8px;
}

.hero-primary-stat span,
.hero-footer-copy span {
  color: var(--text-muted, #64748b);
  font-size: 0.8rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.hero-primary-stat strong {
  color: var(--card-accent-strong, var(--text-main, #0f172a));
  font-size: clamp(3.2rem, 7vw, 4.8rem);
  line-height: 1;
  font-weight: 900;
  letter-spacing: -0.02em;
}
.hero-primary-stat p {
  margin: 0;
  color: var(--text-muted, #64748b);
  line-height: 1.6;
}

.hero-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  padding-bottom: 6px;
}

.status-tag {
  display: inline-flex;
  align-items: center;
  min-height: 26px;
  padding: 0 12px;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 800;
  background: rgba(59, 130, 246, 0.1);
  color: #1d4ed8;
}
.status-tag.review { background: rgba(251, 146, 60, 0.1); color: #c2410c; }
.status-tag.processing { background: rgba(59, 130, 246, 0.1); color: #1d4ed8; }
.status-tag.active { background: rgba(59, 130, 246, 0.1); color: #1d4ed8; }
.status-tag.orange { background: rgba(251, 146, 60, 0.1); color: #c2410c; }
.status-tag.emerald { background: rgba(52, 211, 153, 0.1); color: #047857; }

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-top: 8px;
}

.hero-actions .learn-btn {
  min-height: 52px;
  padding: 0 32px;
  border-radius: 14px;
  font-size: 1.05rem;
  font-weight: 800;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.hero-primary-cta {
  background: linear-gradient(135deg, var(--card-accent, #3b82f6) 0%, var(--card-accent-strong, #1d4ed8) 100%);
  color: #fff;
  box-shadow: 0 8px 24px rgba(59, 130, 246, 0.3);
}

.hero-primary-cta:not(:disabled):hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 28px rgba(59, 130, 246, 0.4);
}

.hero-primary-cta.is-review-cta {
  background: linear-gradient(135deg, #f97316 0%, #ea580c 100%);
  box-shadow: 0 8px 24px rgba(249, 115, 22, 0.3);
}

.hero-primary-cta.is-review-cta:not(:disabled):hover {
  box-shadow: 0 12px 28px rgba(249, 115, 22, 0.4);
}

.learn-btn-secondary.btn-large {
  background: rgba(248, 250, 252, 0.8);
  color: var(--text-main, #0f172a);
  border: 1px solid rgba(226, 232, 240, 0.8);
}
.learn-btn-secondary.btn-large:hover {
  background: #ffffff;
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
}

.hero-visual {
  position: relative;
  display: grid;
  place-items: center;
  min-height: 260px;
  animation: float 6s ease-in-out infinite;
}

@keyframes float {
  0% { transform: translateY(0); }
  50% { transform: translateY(-10px); }
  100% { transform: translateY(0); }
}

.hero-visual-halo {
  position: absolute;
  inset: 10%;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(59, 130, 246, 0.15) 0%, transparent 70%);
  filter: blur(20px);
}

.hero-visual-art {
  position: relative;
  z-index: 1;
  width: min(100%, 240px);
  height: auto;
  filter: drop-shadow(0 24px 36px rgba(15, 23, 42, 0.1));
}

.hero-footer-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  padding-top: 10px;
  border-top: 1px solid rgba(226, 232, 240, 0.6);
  margin-top: 24px;
}

.stat-card.hero-footer-stat {
  min-height: 0;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 14px;
  align-items: start;
  padding: 20px;
  border-radius: 16px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.7));
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.8));
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.stat-card.hero-footer-stat:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 24px rgba(15, 23, 42, 0.05);
}

.hero-footer-icon {
  width: 42px;
  height: 42px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 12px;
  background: rgba(248, 250, 252, 0.9);
  color: var(--card-accent, #3b82f6);
  box-shadow: inset 0 2px 4px rgba(255,255,255,0.5);
}

.hero-footer-icon svg {
  width: 20px;
  height: 20px;
  stroke: currentColor;
  stroke-width: 2;
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.hero-footer-copy {
  display: grid;
  gap: 6px;
}

.hero-footer-copy strong {
  color: var(--text-main, #0f172a);
  font-size: 1.4rem;
  line-height: 1.1;
  font-weight: 800;
}
.hero-footer-copy p {
  margin: 0;
  color: var(--text-muted, #64748b);
}

.dashboard-state {
  min-height: 160px;
  display: grid;
  place-items: center;
  text-align: center;
  padding: 24px;
  border-radius: 16px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.5));
  backdrop-filter: blur(8px);
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.6));
}
.dashboard-state.error {
  color: #dc2626;
}

.error-text {
  color: #dc2626;
  margin: 0;
  font-size: 0.9rem;
  font-weight: 700;
}

.hero-primary-cta {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
}
.hero-primary-cta svg {
  width: 18px;
  height: 18px;
  stroke: currentColor;
  stroke-width: 2.5;
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
}

@media (max-width: 1100px) {
  .hero-footer-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 920px) {
  .hero-main {
    grid-template-columns: 1fr;
  }
  .hero-visual {
    min-height: 200px;
    order: -1;
  }
  .hero-actions {
    width: 100%;
  }
  .hero-actions > * {
    flex: 1;
    min-width: 140px;
    justify-content: center;
  }
  .hero-stats-row {
    flex-direction: column;
    align-items: flex-start;
    gap: 16px;
  }
}
@media (max-width: 720px) {
  .hero-panel {
    padding: 24px;
  }
  .hero-footer-stats {
    grid-template-columns: 1fr;
  }
}
@media (max-width: 560px) {
  .hero-copy h2 {
    font-size: 2.2rem;
  }
}
</style>
