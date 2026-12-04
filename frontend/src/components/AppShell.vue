<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import AcademicSelector from '@/components/AcademicSelector.vue'
import { useAuthStore } from '@/stores/auth'
import { localToday } from '@/utils/dates'

const auth = useAuthStore()
defineProps<{ academic?: boolean | 'semester' }>()

const todayLabel = computed(() =>
  new Intl.DateTimeFormat('zh-CN', {
    month: 'long',
    day: 'numeric',
    weekday: 'short',
  }).format(localToday.value),
)

const navigation = [
  { label: '首页', to: '/' },
  { label: '今日任务', to: '/today' },
  { label: '课程', to: '/courses' },
  { label: '复习计划', to: '/plan' },
  { label: '复习日历', to: '/calendar' },
  { label: 'AI笔记', to: '/notes' },
  { label: '成绩', to: '/grades' },
]

</script>

<template>
  <div class="app-shell">
    <header class="app-header">
      <RouterLink class="wordmark" to="/" aria-label="返回 EASY FINAL 首页">
        EASY FINAL
      </RouterLink>

      <nav class="main-nav" aria-label="主要导航">
        <RouterLink v-for="item in navigation" :key="item.to" :to="item.to">
          {{ item.label }}
        </RouterLink>
      </nav>

      <div class="header-meta">
        <AcademicSelector v-if="academic" :semester-only="academic === 'semester'" />
        <span class="header-date">{{ todayLabel }}</span>
        <RouterLink v-if="auth.user" class="header-user" to="/profile" aria-label="管理个人资料">
          {{ auth.user.username }}
        </RouterLink>
        <RouterLink v-else to="/login">登录</RouterLink>
      </div>
    </header>

    <main class="app-content">
      <slot />
    </main>
  </div>
</template>

