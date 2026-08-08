import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '@/api'

export interface UserInfo {
  id: number
  phone: string | null
  email: string | null
  nickname: string
  avatar_url: string
  is_admin: boolean
  created_at: string
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('token') || '')
  const user = ref<UserInfo | null>(null)

  const isLoggedIn = computed(() => !!token.value)
  const isAdmin = computed(() => user.value?.is_admin ?? false)

  async function login(account: string, password: string) {
    const { data } = await api.post('/auth/login', { account, password })
    token.value = data.access_token
    user.value = {
      id: data.user_id,
      phone: null,
      email: null,
      nickname: data.nickname,
      avatar_url: '',
      is_admin: data.is_admin,
      created_at: '',
    }
    localStorage.setItem('token', data.access_token)
  }

  async function register(phone: string | null, email: string | null, password: string, nickname: string) {
    const { data } = await api.post('/auth/register', { phone, email, password, nickname })
    token.value = data.access_token
    user.value = {
      id: data.user_id,
      phone,
      email,
      nickname: data.nickname,
      avatar_url: '',
      is_admin: data.is_admin,
      created_at: '',
    }
    localStorage.setItem('token', data.access_token)
  }

  async function fetchUser() {
    if (!token.value) return
    try {
      const { data } = await api.get('/auth/me')
      user.value = data
    } catch {
      logout()
    }
  }

  function logout() {
    token.value = ''
    user.value = null
    localStorage.removeItem('token')
  }

  return { token, user, isLoggedIn, isAdmin, login, register, fetchUser, logout }
})
