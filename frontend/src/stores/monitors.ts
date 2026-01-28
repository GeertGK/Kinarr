import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from './api'

export interface MonitoredFolder {
  id: number
  path: string
  enabled: boolean
  recursive: boolean
  delete_after_processing: boolean
  created_at: string
  last_scan_at: string | null
}

export interface MonitorCreate {
  path: string
  enabled?: boolean
  recursive?: boolean
  delete_after_processing?: boolean
}

export const useMonitorStore = defineStore('monitors', () => {
  const items = ref<MonitoredFolder[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function fetch() {
    loading.value = true
    error.value = null
    try {
      const response = await api.get('/monitors')
      items.value = response.data
    } catch (e: any) {
      error.value = e.message
    } finally {
      loading.value = false
    }
  }

  async function create(data: MonitorCreate): Promise<MonitoredFolder | null> {
    try {
      const response = await api.post('/monitors', data)
      items.value.push(response.data)
      return response.data
    } catch (e: any) {
      error.value = e.message
      return null
    }
  }

  async function update(id: number, data: Partial<MonitorCreate>): Promise<MonitoredFolder | null> {
    try {
      const response = await api.put(`/monitors/${id}`, data)
      const index = items.value.findIndex(m => m.id === id)
      if (index !== -1) {
        items.value[index] = response.data
      }
      return response.data
    } catch (e: any) {
      error.value = e.message
      return null
    }
  }

  async function remove(id: number): Promise<boolean> {
    try {
      await api.delete(`/monitors/${id}`)
      items.value = items.value.filter(m => m.id !== id)
      return true
    } catch (e: any) {
      error.value = e.message
      return false
    }
  }

  async function scan(id: number): Promise<boolean> {
    try {
      await api.post(`/monitors/${id}/scan`)
      return true
    } catch (e: any) {
      error.value = e.message
      return false
    }
  }

  return {
    items,
    loading,
    error,
    fetch,
    create,
    update,
    remove,
    scan,
  }
})
