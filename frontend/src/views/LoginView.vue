<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { getApiError } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

const mode = ref<'login' | 'register'>('login')
const username = ref('')
const email = ref('')
const password = ref('')
const errorMessage = ref('')
const loading = ref(false)
const router = useRouter()
const auth = useAuthStore()

function previousPage() {
  const path = router.options.history.state.back
  if (typeof path !== 'string' || !path.startsWith('/') || path.startsWith('//')) return
  const location = router.resolve(path)
  if (location.matched.length && location.name !== 'login') return location.fullPath
}

function goBack() {
  if (previousPage()) router.back()
  else void router.replace('/')
}

async function submit() {
  errorMessage.value = ''
  loading.value = true
  try {
    if (mode.value === 'register') {
      await auth.register(username.value, email.value, password.value)
    } else {
      await auth.login(email.value, password.value)
    }
    const previous = previousPage()
    if (previous && previous !== '/') router.back()
    else await router.replace('/today')
  } catch (error) {
    errorMessage.value = getApiError(error)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <RouterLink class="wordmark" to="/">EASY FINAL</RouterLink>
    <section class="auth-panel">
      <button class="button auth-back" type="button" :disabled="loading" @click="goBack">返回上一页</button>
      <div class="auth-tabs"><button type="button" :class="{ active: mode === 'login' }" @click="mode = 'login'">登录</button><button type="button" :class="{ active: mode === 'register' }" @click="mode = 'register'">注册</button></div>
      <h1>{{ mode === 'login' ? '欢迎回来' : '创建账号' }}</h1>
      <p>{{ mode === 'login' ? '继续完成你的复习计划。' : '从录入第一门考试开始。' }}</p>
      <form @submit.prevent="submit">
        <label v-if="mode === 'register'">用户名<input v-model="username" required autocomplete="name" /></label>
        <label>邮箱<input v-model="email" type="email" required autocomplete="email" /></label>
        <label>密码<input v-model="password" type="password" required minlength="8" :autocomplete="mode === 'login' ? 'current-password' : 'new-password'" /></label>
        <button class="button button-dark" type="submit" :disabled="loading">{{ loading ? '请稍候' : mode === 'login' ? '登录' : '注册' }}</button>
      </form>
      <p v-if="errorMessage" class="form-error">{{ errorMessage }}</p>
    </section>
  </main>
</template>

