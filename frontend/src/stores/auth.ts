import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from './api'

export interface User {
  id: number
  username: string
  display_name: string | null
  is_admin: boolean
  is_active: boolean
  created_at: string
  last_login_at: string | null
}

export interface SetupStatus {
  needs_setup: boolean
  auth_enabled: boolean
  setup_completed: boolean
}

const TOKEN_KEY = 'sortarr_token'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(localStorage.getItem(TOKEN_KEY))
  const user = ref<User | null>(null)
  const setupStatus = ref<SetupStatus | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  // Computed getters
  const isAuthenticated = computed(() => !!token.value)
  const needsSetup = computed(() => setupStatus.value?.needs_setup ?? false)
  const authEnabled = computed(() => setupStatus.value?.auth_enabled ?? false)

  // Set token and persist to localStorage
  function setToken(newToken: string | null) {
    token.value = newToken
    if (newToken) {
      localStorage.setItem(TOKEN_KEY, newToken)
    } else {
      localStorage.removeItem(TOKEN_KEY)
    }
  }

  // Check setup status
  async function checkSetupStatus(): Promise<SetupStatus> {
    try {
      const response = await api.get('/auth/status')
      setupStatus.value = response.data
      return response.data
    } catch (e: any) {
      console.error('Failed to check setup status:', e)
      // Default to needing setup if status check fails (forces setup wizard)
      setupStatus.value = { needs_setup: true, auth_enabled: false, setup_completed: false }
      return setupStatus.value
    }
  }

  // Login
  async function login(username: string, password: string): Promise<boolean> {
    loading.value = true
    error.value = null

    try {
      const response = await api.post('/auth/login', { username, password })
      setToken(response.data.access_token)
      await fetchCurrentUser()
      return true
    } catch (e: any) {
      error.value = e.response?.data?.detail || 'Login failed'
      return false
    } finally {
      loading.value = false
    }
  }

  // Setup first user
  async function setup(username: string, password: string, displayName?: string): Promise<boolean> {
    loading.value = true
    error.value = null

    try {
      const response = await api.post('/auth/setup', {
        username,
        password,
        display_name: displayName || null,
      })
      setToken(response.data.access_token)
      await fetchCurrentUser()
      // Refresh setup status
      await checkSetupStatus()
      return true
    } catch (e: any) {
      error.value = e.response?.data?.detail || 'Setup failed'
      return false
    } finally {
      loading.value = false
    }
  }

  // Logout
  function logout() {
    setToken(null)
    user.value = null
  }

  // Fetch current user
  async function fetchCurrentUser(): Promise<User | null> {
    if (!token.value) {
      user.value = null
      return null
    }

    try {
      const response = await api.get('/auth/me')
      user.value = response.data
      return response.data
    } catch (e: any) {
      // Token might be invalid
      if (e.response?.status === 401) {
        logout()
      }
      return null
    }
  }

  // Initialize auth state
  async function initialize() {
    await checkSetupStatus()
    if (token.value) {
      await fetchCurrentUser()
    }
  }

  return {
    token,
    user,
    setupStatus,
    loading,
    error,
    isAuthenticated,
    needsSetup,
    authEnabled,
    setToken,
    checkSetupStatus,
    login,
    setup,
    logout,
    fetchCurrentUser,
    initialize,
  }
})
