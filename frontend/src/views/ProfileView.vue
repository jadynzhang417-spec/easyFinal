<script setup lang="ts">
import { ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { getApiError } from '@/api/client'
import AppDialog from '@/components/AppDialog.vue'
import AppShell from '@/components/AppShell.vue'
import PageHeading from '@/components/PageHeading.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const username = ref('')
const updating = ref(false)
const confirmLogout = ref(false)
const loggingOut = ref(false)
const profileError = ref('')
const logoutError = ref('')
const saved = ref(false)

watch(() => auth.user?.username, (name) => { username.value = name ?? '' }, { immediate: true })

async function saveProfile() {
  if (updating.value || loggingOut.value) return
  const trimmed = username.value.trim()
  if (trimmed.length < 2 || trimmed === auth.user?.username) return
  updating.value = true
  saved.value = false
  profileError.value = ''
  try {
    await auth.rename(trimmed)
    saved.value = true
  } catch (error) {
    profileError.value = getApiError(error)
  } finally {
    updating.value = false
  }
}

async function signOut() {
  if (loggingOut.value) return
  loggingOut.value = true
  logoutError.value = ''
  try {
    await auth.logout()
    confirmLogout.value = false
    await router.replace('/')
  } catch (error) {
    logoutError.value = getApiError(error)
  } finally {
    loggingOut.value = false
  }
}
</script>

<template>
  <AppShell>
    <PageHeading title="个人资料" description="查看账号信息，修改用户名。" />
    <section v-if="auth.user" class="panel profile-panel">
      <form @submit.prevent="saveProfile" @input="saved = false">
        <label>用户名<input v-model="username" minlength="2" maxlength="40" required /></label>
        <label>登录邮箱<input :value="auth.user.email" type="email" readonly /></label>
        <button class="button button-dark" type="submit" :disabled="updating || username.trim().length < 2 || username.trim() === auth.user.username">{{ updating ? '正在保存' : '保存修改' }}</button>
      </form>
      <p v-if="saved" class="form-message" role="status">个人资料已保存。</p>
      <p v-if="profileError" class="form-error" role="alert">{{ profileError }}</p>
      <div class="profile-session">
        <button class="button" type="button" :disabled="updating" @click="logoutError = ''; confirmLogout = true">退出登录</button>
      </div>
    </section>
    <RouterLink v-else-if="auth.initialized" class="button button-primary" to="/login">登录</RouterLink>

    <AppDialog v-model="confirmLogout" title="确认退出登录？" :busy="loggingOut">
      <p>退出后将返回首页。</p>
      <p v-if="logoutError" class="form-error" role="alert">{{ logoutError }}</p>
      <div class="dialog-actions">
        <button class="button" type="button" :disabled="loggingOut" autofocus @click="confirmLogout = false">取消</button>
        <button class="button button-dark" type="button" :disabled="loggingOut" @click="signOut">{{ loggingOut ? '正在退出' : '确认退出' }}</button>
      </div>
    </AppDialog>
  </AppShell>
</template>
