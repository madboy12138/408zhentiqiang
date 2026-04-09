<script setup>
import { ADMIN_AUTHORING_PATH } from '../router/adminRoutePaths'
</script>

<template>
  <section class="panel not-found-card">
    <p class="kicker">Admin Route</p>
    <h2>管理端地址不存在</h2>
    <p class="muted">
      你访问的管理端地址不存在，或已经从当前后台契约中移除。请返回正式入口继续操作。
    </p>
    <RouterLink :to="ADMIN_AUTHORING_PATH" class="primary-link">返回录题工作台</RouterLink>
  </section>
</template>

<style scoped>
.panel {
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.9);
  box-shadow: 0 24px 56px rgba(15, 23, 42, 0.08);
  backdrop-filter: blur(10px);
}

.not-found-card {
  width: min(1720px, 100%);
  margin: 0 auto;
  padding: 40px 32px;
}

.kicker {
  margin: 0 0 8px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #2563eb;
}

h2 {
  margin: 0;
  font-size: clamp(28px, 4vw, 40px);
  color: #0f172a;
}

.muted {
  max-width: 640px;
  margin: 14px 0 0;
  color: #64748b;
  line-height: 1.8;
}

.primary-link {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-top: 24px;
  border: 1px solid #2563eb;
  border-radius: 999px;
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  padding: 12px 18px;
  font-size: 14px;
  font-weight: 800;
  text-decoration: none;
  box-shadow: 0 12px 24px rgba(37, 99, 235, 0.22);
}

@media (max-width: 860px) {
  .not-found-card {
    padding: 28px 20px;
  }
}
</style>
