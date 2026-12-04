<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { RouterView } from 'vue-router'

import { useAuthStore } from '@/stores/auth'
import { startLocalDayClock } from '@/utils/dates'

const auth = useAuthStore()
let stopClock: (() => void) | undefined

onMounted(() => {
  stopClock = startLocalDayClock()
  void auth.initialize()
})
onUnmounted(() => stopClock?.())
</script>

<template>
  <RouterView />
</template>

