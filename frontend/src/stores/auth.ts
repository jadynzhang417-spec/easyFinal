import { defineStore } from 'pinia'
import { ref } from 'vue'

import {
  getCurrentUser,
  loginUser,
  logoutUser,
  registerUser,
  updateUsername,
  type UserProfile,
} from '@/api/auth'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<UserProfile | null>(null)
  const initialized = ref(false)

  async function initialize() {
    try {
      user.value = await getCurrentUser()
    } catch {
      user.value = null
    } finally {
      initialized.value = true
    }
  }

  async function login(email: string, password: string) {
    user.value = await loginUser(email, password)
  }

  async function register(username: string, email: string, password: string) {
    user.value = await registerUser(username, email, password)
  }

  async function logout() {
    await logoutUser()
    user.value = null
  }

  async function rename(username: string) {
    const updated = await updateUsername(username)
    if (user.value?.id === updated.id) user.value = updated
  }

  return { user, initialized, initialize, login, register, logout, rename }
})

