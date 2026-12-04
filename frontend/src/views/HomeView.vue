<script setup lang="ts">
import { RouterLink } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()

const entrances = [
  { label: '课程管理', to: '/courses', className: 'cover-courses' },
  { label: '今日任务', to: '/today', className: 'cover-today' },
  { label: '复习计划', to: '/plan', className: 'cover-plan' },
  { label: 'AI笔记', to: '/notes', className: 'cover-notes' },
  { label: '复习日历', to: '/calendar', className: 'cover-calendar' },
  { label: '成绩分析', to: '/grades', className: 'cover-grades' },
]
</script>

<template>
  <main class="cover-page">
    <div class="cover-background" aria-hidden="true"></div>

    <span class="cover-stone stone-one" aria-hidden="true"></span>
    <span class="cover-stone stone-two" aria-hidden="true"></span>
    <span class="cover-stone stone-three" aria-hidden="true"></span>
    <span class="cover-stone stone-four" aria-hidden="true"></span>
    <span class="cover-stone stone-five" aria-hidden="true"></span>
    <span class="cover-stone stone-six" aria-hidden="true"></span>

    <RouterLink
      v-for="entrance in entrances"
      :key="entrance.to"
      :to="entrance.to"
      class="cover-entrance"
      :class="entrance.className"
    >
      <span>{{ entrance.label }}</span>
    </RouterLink>

    <section class="cover-title" aria-labelledby="cover-title">
      <h1 id="cover-title">
        <span>EASY</span>
        <span>FINAL</span>
      </h1>
    </section>

    <RouterLink v-if="auth.user" class="cover-login" to="/profile" aria-label="管理个人资料">{{ auth.user.username }}</RouterLink>
    <RouterLink v-else class="cover-login" to="/login">登录</RouterLink>
  </main>
</template>

