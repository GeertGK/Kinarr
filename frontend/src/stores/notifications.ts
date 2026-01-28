import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from './api'

export interface Notification {
  id: number
  level: 'info' | 'success' | 'warning' | 'error'
  category: string
  title: string
  message: string
  entity_type: string | null
  entity_id: number | null
  read: boolean
  read_at: string | null
  created_at: string
}

export const useNotificationStore = defineStore('notifications', () => {
  const items = ref<Notification[]>([])
  const total = ref(0)
  const unreadCount = ref(0)
  const loading = ref(false)
  const error = ref<string | null>(null)

  const recent = computed(() => items.value.slice(0, 5))

  async function fetch(params?: { unread_only?: boolean; limit?: number }) {
    loading.value = true
    error.value = null
    try {
      const response = await api.get('/notifications', { params })
      items.value = response.data.items
      total.value = response.data.total
      unreadCount.value = response.data.unread_count
    } catch (e: any) {
      error.value = e.message
    } finally {
      loading.value = false
    }
  }

  async function fetchUnreadCount() {
    try {
      const response = await api.get('/notifications/unread-count')
      unreadCount.value = response.data.unread_count
    } catch (e: any) {
      error.value = e.message
    }
  }

  async function markAsRead(id: number): Promise<boolean> {
    try {
      await api.post(`/notifications/${id}/read`)
      const notification = items.value.find(n => n.id === id)
      if (notification) {
        notification.read = true
        unreadCount.value = Math.max(0, unreadCount.value - 1)
      }
      return true
    } catch (e: any) {
      error.value = e.message
      return false
    }
  }

  async function markAllAsRead(): Promise<boolean> {
    try {
      await api.post('/notifications/read-all')
      items.value.forEach(n => { n.read = true })
      unreadCount.value = 0
      return true
    } catch (e: any) {
      error.value = e.message
      return false
    }
  }

  async function remove(id: number): Promise<boolean> {
    try {
      await api.delete(`/notifications/${id}`)
      const notification = items.value.find(n => n.id === id)
      if (notification && !notification.read) {
        unreadCount.value = Math.max(0, unreadCount.value - 1)
      }
      items.value = items.value.filter(n => n.id !== id)
      return true
    } catch (e: any) {
      error.value = e.message
      return false
    }
  }

  return {
    items,
    total,
    unreadCount,
    recent,
    loading,
    error,
    fetch,
    fetchUnreadCount,
    markAsRead,
    markAllAsRead,
    remove,
  }
})
