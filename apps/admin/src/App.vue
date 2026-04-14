<script setup>
import { computed } from 'vue'
import { RouterView, useRoute } from 'vue-router'

const route = useRoute()
const appRouteKey = computed(() => {
  if (route.name === 'admin-login') {
    return 'admin-login'
  }

  return 'admin-shell'
})
</script>

<template>
  <RouterView v-slot="{ Component }">
    <Transition name="admin-route" mode="out-in">
      <component :is="Component" :key="appRouteKey" />
    </Transition>
  </RouterView>
</template>
