<script setup>
import { computed, onMounted } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import { useAdminAuthStore } from '../stores/admin/useAdminAuthStore'
import { resolveAdminNavMode } from '../router/adminGuards'
import { ADMIN_AUTHORING_PATH, ADMIN_GUIDES_PATH } from '../router/adminRoutePaths'

const route = useRoute()
const router = useRouter()
const adminAuth = useAdminAuthStore()

const activeMode = computed(() => resolveAdminNavMode(route))
const adminUser = adminAuth.adminUser
const booting = adminAuth.booting

function switchView(mode) {
  const targetPath = mode === 'guides' ? ADMIN_GUIDES_PATH : ADMIN_AUTHORING_PATH
  if (targetPath === route.path) return
  router.push({
    path: targetPath,
    query: {
      ...route.query
    }
  })
}

onMounted(() => {
  adminAuth.restoreSession()
})

function resolveAdminRouteKey(currentRoute) {
  const routeName = String(currentRoute?.name || 'admin-page')
  const params = JSON.stringify(currentRoute?.params || {})
  return `${routeName}:${params}`
}
</script>

<template>
  <Transition name="admin-shell-swap" mode="out-in">
    <div v-if="booting" key="booting" class="shell loading-shell">
      <section class="login-card">
        <p class="kicker">管理入口</p>
        <h1>正在恢复管理台</h1>
        <p class="muted">正在为你恢复上次的登录状态。</p>
      </section>
    </div>

    <div v-else key="workspace" class="workspace-shell" :class="{ 'authoring-shell': activeMode === 'authoring' }">
      <header class="workspace-topbar">
        <div>
          <p class="kicker">管理工作台</p>
          <h1>后台管理台</h1>
        </div>

        <nav class="workspace-nav">
          <button type="button" :class="{ active: activeMode === 'authoring' }" @click="switchView('authoring')">录题工作台</button>
          <button type="button" :class="{ active: activeMode === 'guides' }" @click="switchView('guides')">讲解工作台</button>
        </nav>

        <div class="toolbar">
          <span class="pill">当前身份 {{ adminUser?.role === 'admin' ? '管理员' : (adminUser?.role || '管理员') }}</span>
          <button type="button" class="ghost-btn" @click="adminAuth.logout">退出登录</button>
        </div>
      </header>

      <main class="workspace-content" :class="{ 'authoring-content': activeMode === 'authoring' }">
        <RouterView v-slot="{ Component, route: childRoute }">
          <Transition name="admin-route" mode="out-in">
            <component :is="Component" :key="resolveAdminRouteKey(childRoute)" />
          </Transition>
        </RouterView>
      </main>
    </div>
  </Transition>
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

.login-card {
  width: min(520px, 100%);
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.9);
  box-shadow: 0 24px 56px rgba(15, 23, 42, 0.1);
  padding: 30px;
}

.workspace-shell {
  min-height: 100vh;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  padding: 24px;
  background:
    radial-gradient(circle at top left, rgba(59, 130, 246, 0.12), transparent 22%),
    radial-gradient(circle at bottom right, rgba(16, 185, 129, 0.12), transparent 22%),
    linear-gradient(180deg, #f8fbff 0%, #eef4fb 100%);
}

.workspace-shell.authoring-shell {
  height: 100vh;
  min-height: 100vh;
  overflow: hidden;
}

.workspace-topbar {
  width: min(1920px, 100%);
  margin: 0 auto 16px;
  display: grid;
  gap: 14px;
}

.workspace-content {
  width: min(1920px, 100%);
  min-height: 0;
  margin: 0 auto;
}

.workspace-content.authoring-content {
  display: grid;
  overflow: hidden;
}

.workspace-content.authoring-content > * {
  min-height: 0;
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

.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: flex-end;
}

.pill {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 800;
  background: #eff6ff;
  color: #1d4ed8;
}

.ghost-btn {
  cursor: pointer;
  transition: all 0.18s ease;
  border-radius: 999px;
  padding: 10px 16px;
  font-size: 13px;
  font-weight: 800;
  border: 1px solid #dbe3ee;
  background: #fff;
  color: #334155;
}

.kicker {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #2563eb;
}

.muted {
  color: #64748b;
}

@media (max-width: 860px) {
  .workspace-shell {
    padding: 16px;
  }

  .workspace-nav {
    width: 100%;
    justify-content: space-between;
  }

  .workspace-nav button {
    flex: 1;
  }
}

@media (max-width: 1280px) {
  .workspace-shell.authoring-shell {
    height: auto;
    overflow: visible;
  }

  .workspace-content.authoring-content {
    overflow: visible;
  }
}
</style>
