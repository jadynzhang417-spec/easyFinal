import { apiClient } from './client'

export interface UserProfile {
  id: string
  username: string
  email: string
  created_at: string
}

interface AuthResponse {
  user: UserProfile
  message: string
}

export async function getCurrentUser() {
  const response = await apiClient.get<UserProfile>('/auth/me')
  return response.data
}

export async function updateUsername(username: string) {
  const { data } = await apiClient.patch<UserProfile>('/auth/me', { username })
  return data
}

export async function loginUser(email: string, password: string) {
  const response = await apiClient.post<AuthResponse>('/auth/login', { email, password })
  return response.data.user
}

export async function registerUser(username: string, email: string, password: string) {
  const response = await apiClient.post<AuthResponse>('/auth/register', {
    username,
    email,
    password,
  })
  return response.data.user
}

export async function logoutUser() {
  await apiClient.post('/auth/logout')
}

