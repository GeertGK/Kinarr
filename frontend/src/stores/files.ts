import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from './api'

export interface ProcessedFile {
  id: number
  original_path: string
  original_filename: string
  destination_path: string
  new_filename: string
  file_size: number
  file_extension: string
  duration_seconds: number | null
  library_item_id: number | null
  library_item_name: string | null
  library_item_type: 'tv_show' | 'movie' | null
  season_id: number | null
  season_number: number | null
  title: string | null
  episode_number: number | null
  year: number | null
  screenshot_paths: string[]
  nfo_path: string | null
  match_confidence: number | null
  matched_by: string | null
  processed_at: string
}

export interface FileStats {
  total_files: number
  total_size: number
  recent_count: number
  by_library_item: Array<{ name: string; count: number }>
}

export const useFileStore = defineStore('files', () => {
  const items = ref<ProcessedFile[]>([])
  const total = ref(0)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const stats = ref<FileStats | null>(null)

  async function fetch(params?: {
    library_item_id?: number
    status_filter?: string
    skip?: number
    limit?: number
    sort_by?: string
    sort_order?: 'asc' | 'desc'
  }) {
    loading.value = true
    error.value = null
    try {
      const response = await api.get('/files', { params })
      items.value = response.data.items
      total.value = response.data.total
    } catch (e: any) {
      error.value = e.message
    } finally {
      loading.value = false
    }
  }

  async function fetchStats() {
    try {
      const response = await api.get('/files/stats/summary')
      stats.value = response.data
    } catch (e: any) {
      error.value = e.message
    }
  }

  async function getById(id: number): Promise<ProcessedFile | null> {
    try {
      const response = await api.get(`/files/${id}`)
      return response.data
    } catch (e: any) {
      error.value = e.message
      return null
    }
  }

  async function remove(id: number): Promise<boolean> {
    try {
      await api.delete(`/files/${id}`)
      items.value = items.value.filter(f => f.id !== id)
      return true
    } catch (e: any) {
      error.value = e.message
      return false
    }
  }

  return {
    items,
    total,
    loading,
    error,
    stats,
    fetch,
    fetchStats,
    getById,
    remove,
  }
})
