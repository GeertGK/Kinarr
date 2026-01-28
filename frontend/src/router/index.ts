import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'dashboard',
      component: () => import('@/views/DashboardView.vue'),
    },
    {
      path: '/library',
      name: 'library',
      component: () => import('@/views/LibraryView.vue'),
    },
    {
      path: '/library/:id',
      name: 'library-item',
      component: () => import('@/views/LibraryItemView.vue'),
    },
    {
      path: '/monitors',
      name: 'monitors',
      component: () => import('@/views/MonitorsView.vue'),
    },
    {
      path: '/files',
      name: 'files',
      component: () => import('@/views/FilesView.vue'),
    },
    {
      path: '/pending',
      name: 'pending',
      component: () => import('@/views/PendingFilesView.vue'),
    },
    {
      path: '/settings',
      name: 'settings',
      component: () => import('@/views/SettingsView.vue'),
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { requiresAuth: false, isAuthPage: true },
    },
    {
      path: '/setup',
      name: 'setup',
      component: () => import('@/views/SetupView.vue'),
      meta: { requiresAuth: false, isAuthPage: true },
    },
  ],
})

// Navigation guard for authentication
router.beforeEach(async (to, from, next) => {
  const authStore = useAuthStore()

  // Always check setup status fresh on navigation to auth pages or first load
  if (!authStore.setupStatus || to.meta.isAuthPage) {
    await authStore.checkSetupStatus()
  }

  const { needsSetup, authEnabled, isAuthenticated } = authStore

  // FIRST: Check if setup wizard needs to run (before any auth checks)
  if (needsSetup) {
    // Redirect to setup if not already there
    if (to.name !== 'setup') {
      return next('/setup')
    }
    return next()
  }

  // Setup is complete - now apply auth rules based on auth_enabled setting

  // If auth is disabled, allow all routes except redirect auth pages to home
  if (!authEnabled) {
    if (to.meta.isAuthPage) {
      return next('/')
    }
    return next()
  }

  // Auth is enabled - check authentication
  if (!isAuthenticated) {
    // Not authenticated - redirect to login unless already there
    if (to.name !== 'login') {
      return next('/login')
    }
    return next()
  }

  // Authenticated - redirect auth pages to home
  if (to.meta.isAuthPage) {
    return next('/')
  }

  return next()
})

export default router
