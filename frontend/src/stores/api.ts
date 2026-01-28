import axios from 'axios'
import router from '@/router'

const TOKEN_KEY = 'sortarr_token'

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor - add auth token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem(TOKEN_KEY)
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor - handle 401 errors
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      // Clear token and redirect to login
      localStorage.removeItem(TOKEN_KEY)
      // Only redirect if not already on login/setup page
      const currentPath = router.currentRoute.value.path
      if (currentPath !== '/login' && currentPath !== '/setup') {
        router.push('/login')
      }
    }
    return Promise.reject(error)
  }
)

export default api
