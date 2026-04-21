<script setup>
import { computed } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import AppAuthOverlayHost from './components/AppAuthOverlayHost.vue'

const route = useRoute()
const appRouteKey = computed(() => {
  if (route.name === 'welcome' || route.name === 'exam-select') {
    return 'exam-selection'
  }

  if (route.name === 'agent') {
    return 'agent-home'
  }

  return 'learning-shell'
})
</script>

<template>
  <div class="app-root">
    <RouterView v-slot="{ Component }">
      <Transition name="app-route" mode="out-in">
        <component :is="Component" :key="appRouteKey" />
      </Transition>
    </RouterView>
    <AppAuthOverlayHost />
  </div>
</template>

<style scoped>
.app-root {
  min-height: 100vh;
  min-height: 100dvh;
}
</style>
