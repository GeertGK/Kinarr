<template>
  <v-app class="app-root">
    <!-- Auth Pages (no sidebar) -->
    <template v-if="isAuthPage">
      <router-view />
    </template>

    <!-- Main Layout with Sidebar -->
    <template v-else>
    <!-- Slim Icon Sidebar -->
    <aside class="sidebar" :class="{ 'sidebar-expanded': sidebarExpanded }">
      <!-- Logo -->
      <div class="sidebar-logo" @click="$router.push('/')">
        <SortarrLogo :collapsed="!sidebarExpanded" />
      </div>

      <!-- Navigation Items -->
      <nav class="sidebar-nav">
        <div
          v-for="item in navItems"
          :key="item.path"
          class="nav-item"
          :class="{ active: isActive(item.path) }"
          @click="$router.push(item.path)"
          v-tooltip="!sidebarExpanded ? $t(item.titleKey) : undefined"
        >
          <v-icon :size="24">{{ item.icon }}</v-icon>
          <span v-if="sidebarExpanded" class="nav-label">{{ $t(item.titleKey) }}</span>
          <v-badge
            v-if="item.badge === 'pending' && pendingCount > 0"
            :content="pendingCount"
            color="warning"
            :inline="sidebarExpanded"
            :floating="!sidebarExpanded"
            :offset-x="sidebarExpanded ? 0 : -5"
            :offset-y="sidebarExpanded ? 0 : -5"
          />
        </div>
      </nav>

      <div class="sidebar-spacer"></div>

      <!-- Bottom Actions -->
      <div class="sidebar-bottom">
        <div class="nav-item" @click="toggleSidebar" v-tooltip="sidebarExpanded ? 'Collapse' : 'Expand'">
          <v-icon :size="24">{{ sidebarExpanded ? 'mdi-chevron-left' : 'mdi-chevron-right' }}</v-icon>
          <span v-if="sidebarExpanded" class="nav-label">Collapse</span>
        </div>

        <div
          class="nav-item"
          :class="{ active: $route.path === '/settings' }"
          @click="$router.push('/settings')"
          v-tooltip="!sidebarExpanded ? $t('nav.settings') : undefined"
        >
          <v-icon :size="24">mdi-cog</v-icon>
          <span v-if="sidebarExpanded" class="nav-label">{{ $t('nav.settings') }}</span>
        </div>

        <!-- Logout button (only show if auth enabled and authenticated) -->
        <div
          v-if="authStore.authEnabled && authStore.isAuthenticated"
          class="nav-item logout"
          @click="handleLogout"
          v-tooltip="!sidebarExpanded ? 'Logout' : undefined"
        >
          <v-icon :size="24">mdi-logout</v-icon>
          <span v-if="sidebarExpanded" class="nav-label">Logout</span>
        </div>
      </div>
    </aside>

    <!-- Main Content Area -->
    <main class="main-content" :class="{ 'main-expanded': !sidebarExpanded }">
      <!-- Top Bar -->
      <header class="top-bar glass-dark">
        <div class="top-bar-left">
          <h1 class="page-title">{{ currentTitle }}</h1>
        </div>

        <div class="top-bar-right">
          <!-- Search (placeholder) -->
          <div class="search-box">
            <v-icon size="20" color="grey">mdi-magnify</v-icon>
            <input type="text" :placeholder="$t('common.search')" class="search-input" />
          </div>

          <!-- Scan Button -->
          <v-btn
            icon
            variant="text"
            @click="startGlobalScan"
            :loading="scanStore.activeScan !== null"
            class="top-bar-btn"
          >
            <v-icon>mdi-folder-search</v-icon>
            <v-tooltip activator="parent" location="bottom">{{ $t('monitors.scanAll') }}</v-tooltip>
          </v-btn>

          <!-- Notifications -->
          <v-menu :close-on-content-click="false">
            <template #activator="{ props }">
              <v-btn icon variant="text" v-bind="props" class="top-bar-btn">
                <v-badge
                  :content="notificationStore.unreadCount"
                  :model-value="notificationStore.unreadCount > 0"
                  color="secondary"
                  floating
                >
                  <v-icon>mdi-bell</v-icon>
                </v-badge>
              </v-btn>
            </template>
            <v-card class="notification-menu glass" min-width="360">
              <v-card-title class="d-flex justify-space-between align-center">
                <span>{{ $t('notifications.title') }}</span>
                <v-btn
                  v-if="notificationStore.unreadCount > 0"
                  variant="text"
                  size="small"
                  color="primary"
                  @click="notificationStore.markAllAsRead"
                >
                  {{ $t('notifications.markAllRead') }}
                </v-btn>
              </v-card-title>
              <v-divider />
              <v-list v-if="notificationStore.recent.length > 0" class="notification-list">
                <v-list-item
                  v-for="notification in notificationStore.recent"
                  :key="notification.id"
                  :class="{ 'notification-unread': !notification.read }"
                >
                  <template #prepend>
                    <div class="notification-icon" :class="`notification-${notification.level}`">
                      <v-icon size="18">{{ getNotificationIcon(notification.level) }}</v-icon>
                    </div>
                  </template>
                  <v-list-item-title class="notification-title">{{ notification.title }}</v-list-item-title>
                  <v-list-item-subtitle>{{ notification.message }}</v-list-item-subtitle>
                </v-list-item>
              </v-list>
              <v-card-text v-else class="text-center text-grey py-8">
                <v-icon size="48" color="grey-darken-1">mdi-bell-check</v-icon>
                <p class="mt-2">{{ $t('notifications.empty') }}</p>
              </v-card-text>
            </v-card>
          </v-menu>

          <!-- Language Selector -->
          <v-menu>
            <template #activator="{ props }">
              <v-btn icon variant="text" v-bind="props" class="top-bar-btn">
                <v-icon>mdi-translate</v-icon>
              </v-btn>
            </template>
            <v-list class="glass" density="compact">
              <v-list-item
                v-for="loc in availableLocales"
                :key="loc.code"
                @click="setLocale(loc.code)"
                :active="locale === loc.code"
              >
                <v-list-item-title>{{ loc.name }}</v-list-item-title>
              </v-list-item>
            </v-list>
          </v-menu>
        </div>
      </header>

      <!-- Router View -->
      <div class="content-area">
        <router-view v-slot="{ Component }">
          <transition name="page" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </div>
    </main>
    </template>

    <!-- Toast notifications -->
    <ToastContainer />
  </v-app>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useNotificationStore } from '@/stores/notifications'
import { useScanStore } from '@/stores/scan'
import { useAuthStore } from '@/stores/auth'
import ToastContainer from '@/components/ToastContainer.vue'
import SortarrLogo from '@/components/SortarrLogo.vue'
import api from '@/stores/api'

const { t, locale } = useI18n()
const route = useRoute()
const router = useRouter()
const notificationStore = useNotificationStore()
const scanStore = useScanStore()
const authStore = useAuthStore()

const sidebarExpanded = ref(false)
const pendingCount = ref(0)

const navItems = [
  { path: '/', icon: 'mdi-home', titleKey: 'nav.dashboard' },
  { path: '/library', icon: 'mdi-movie-open', titleKey: 'nav.library' },
  { path: '/monitors', icon: 'mdi-folder-eye', titleKey: 'nav.monitors' },
  { path: '/files', icon: 'mdi-file-video', titleKey: 'nav.files' },
  { path: '/pending', icon: 'mdi-clock-alert', titleKey: 'nav.pending', badge: 'pending' },
]

const availableLocales = [
  { code: 'en', name: 'English' },
  { code: 'nl', name: 'Nederlands' },
]

const currentTitle = computed(() => {
  const item = navItems.find(i => i.path === route.path)
  if (item) return t(item.titleKey)
  if (route.path === '/settings') return t('nav.settings')
  if (route.path.startsWith('/library/')) return t('nav.library')
  return 'Sortarr'
})

const isAuthPage = computed(() => {
  return route.path === '/login' || route.path === '/setup'
})

function isActive(path: string): boolean {
  if (path === '/') return route.path === '/'
  return route.path.startsWith(path)
}

function toggleSidebar() {
  sidebarExpanded.value = !sidebarExpanded.value
}

function setLocale(code: string) {
  locale.value = code
  localStorage.setItem('locale', code)
}

function handleLogout() {
  authStore.logout()
  router.push('/login')
}

async function startGlobalScan() {
  await scanStore.startScan()
}

async function fetchPendingCount() {
  try {
    const response = await api.get('/files/pending/count')
    pendingCount.value = response.data.pending_count
  } catch (e) {
    console.error('Failed to fetch pending count', e)
  }
}

function getNotificationIcon(level: string) {
  const icons: Record<string, string> = {
    info: 'mdi-information',
    success: 'mdi-check-circle',
    warning: 'mdi-alert',
    error: 'mdi-alert-circle',
  }
  return icons[level] || 'mdi-bell'
}

onMounted(async () => {
  const savedLocale = localStorage.getItem('locale')
  if (savedLocale) {
    locale.value = savedLocale
  }

  // Initialize auth
  await authStore.initialize()

  notificationStore.fetch()
  fetchPendingCount()
  setInterval(fetchPendingCount, 30000)
})
</script>

<style scoped>
.app-root {
  background: #0a0a14;
  min-height: 100vh;
}

/* ===== Sidebar ===== */
.sidebar {
  position: fixed;
  left: 0;
  top: 0;
  bottom: 0;
  width: 72px;
  background: linear-gradient(180deg, #12121f 0%, #0d0d18 100%);
  border-right: 1px solid rgba(0, 240, 255, 0.1);
  display: flex;
  flex-direction: column;
  z-index: 100;
  transition: width 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.sidebar-expanded {
  width: 240px;
}

.sidebar-logo {
  cursor: pointer;
  border-bottom: 1px solid rgba(0, 240, 255, 0.1);
}

.sidebar-nav {
  flex: 1;
  padding: 16px 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.sidebar-expanded .sidebar-nav {
  padding: 16px 12px;
}

.nav-item {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 12px;
  border-radius: 12px;
  color: rgba(224, 224, 240, 0.6);
  transition: all 0.2s ease;
  cursor: pointer;
  position: relative;
  white-space: nowrap;
  min-height: 48px;
  width: 48px;
}

.sidebar-expanded .nav-item {
  width: auto;
  justify-content: flex-start;
}

.nav-item .v-icon {
  flex-shrink: 0;
  width: 24px;
}

.nav-item:hover {
  color: #00f0ff;
  background: rgba(0, 240, 255, 0.08);
}

.nav-item.active {
  color: #00f0ff;
  background: rgba(0, 240, 255, 0.12);
}

.nav-item.active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 24px;
  background: linear-gradient(180deg, #00f0ff 0%, #ff00ff 100%);
  border-radius: 0 2px 2px 0;
}

.nav-item.logout:hover {
  color: #ff4757;
  background: rgba(255, 71, 87, 0.08);
}

.nav-label {
  font-size: 0.875rem;
  font-weight: 500;
}

.sidebar-spacer {
  flex: 1;
}

.sidebar-bottom {
  padding: 12px;
  border-top: 1px solid rgba(0, 240, 255, 0.1);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

/* ===== Main Content ===== */
.main-content {
  margin-left: 72px;
  min-height: 100vh;
  transition: margin-left 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.main-expanded {
  margin-left: 72px;
}

.sidebar-expanded + .main-content {
  margin-left: 240px;
}

/* ===== Top Bar ===== */
.top-bar {
  position: sticky;
  top: 0;
  z-index: 50;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 32px;
  border-bottom: 1px solid rgba(0, 240, 255, 0.1);
}

.top-bar-left {
  display: flex;
  align-items: center;
  gap: 16px;
}

.page-title {
  font-size: 1.5rem;
  font-weight: 600;
  color: #e0e0f0;
  margin: 0;
}

.top-bar-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.search-box {
  display: flex;
  align-items: center;
  gap: 8px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(0, 240, 255, 0.1);
  border-radius: 24px;
  padding: 8px 16px;
  transition: all 0.2s ease;
}

.search-box:focus-within {
  border-color: rgba(0, 240, 255, 0.3);
  background: rgba(255, 255, 255, 0.08);
}

.search-input {
  background: transparent;
  border: none;
  outline: none;
  color: #e0e0f0;
  font-size: 0.875rem;
  width: 200px;
}

.search-input::placeholder {
  color: rgba(224, 224, 240, 0.4);
}

.top-bar-btn {
  color: rgba(224, 224, 240, 0.7) !important;
}

.top-bar-btn:hover {
  color: #00f0ff !important;
  background: rgba(0, 240, 255, 0.08) !important;
}

/* ===== Content Area ===== */
.content-area {
  padding: 0;
  min-height: calc(100vh - 73px);
}

/* ===== Notifications ===== */
.notification-menu {
  max-height: 480px;
  overflow: hidden;
}

.notification-list {
  max-height: 360px;
  overflow-y: auto;
}

.notification-unread {
  background: rgba(0, 240, 255, 0.05);
}

.notification-icon {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.notification-info {
  background: rgba(0, 240, 255, 0.15);
  color: #00f0ff;
}

.notification-success {
  background: rgba(0, 255, 136, 0.15);
  color: #00ff88;
}

.notification-warning {
  background: rgba(255, 184, 0, 0.15);
  color: #ffb800;
}

.notification-error {
  background: rgba(255, 71, 87, 0.15);
  color: #ff4757;
}

.notification-title {
  font-weight: 500;
  color: #e0e0f0;
}

/* ===== Page Transitions ===== */
.page-enter-active,
.page-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.page-enter-from {
  opacity: 0;
  transform: translateY(10px);
}

.page-leave-to {
  opacity: 0;
  transform: translateY(-10px);
}

/* ===== Responsive ===== */
@media (max-width: 960px) {
  .sidebar {
    width: 72px;
  }

  .sidebar-expanded {
    width: 72px;
  }

  .nav-label {
    display: none;
  }

  .main-content,
  .sidebar-expanded + .main-content {
    margin-left: 72px;
  }

  .search-box {
    display: none;
  }
}

@media (max-width: 600px) {
  .sidebar {
    width: 56px;
  }

  .main-content {
    margin-left: 56px;
  }

  .top-bar {
    padding: 12px 16px;
  }

  .page-title {
    font-size: 1.25rem;
  }
}
</style>
