<script setup>
import { RouterView } from 'vue-router'
import AppAuthOverlayHost from './components/AppAuthOverlayHost.vue'
</script>

<template>
  <div class="app-root">
    <RouterView />
    <AppAuthOverlayHost />
  </div>
</template>

<style scoped>
.app-root {
  min-height: 100vh;
  min-height: 100dvh;
}
</style>
