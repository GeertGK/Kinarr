import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from './api'

export interface SeasonSummary {
  id: number
  season_number: number
  name: string | null
  folder_name: string | null
  file_count: number
}

export interface LibraryItem {
  id: number
  name: string
  item_type: 'movie' | 'tv_show'
  regex_patterns: string[]
  destination_path: string
  year: number | null
  description: string | null
  folder_name: string | null
  cover_path: string | null
  backdrop_path: string | null
  auto_process: boolean
  confidence_threshold: number
  generate_screenshots: boolean
  generate_nfo: boolean
  created_at: string
  updated_at: string
  file_count: number
  pending_count: number
  seasons: SeasonSummary[]
}

export interface LibraryItemCreate {
  name: string
  item_type: 'movie' | 'tv_show'
  regex_patterns?: string[]
  year?: number
  description?: string
  folder_name?: string
  auto_process?: boolean
  confidence_threshold?: number
  generate_screenshots?: boolean
  generate_nfo?: boolean
}

export interface Season {
  id: number
  season_number: number
  library_item_id: number
  name: string | null
  folder_name: string | null
  cover_path: string | null
  backdrop_path: string | null
  created_at: string
  file_count: number
}

export interface SeasonCreate {
  season_number: number
  name?: string
  folder_name?: string
}

export interface MediaFile {
  id: number
  library_item_id: number | null
  library_item_name: string | null
  season_id: number | null
  season_number: number | null
  source_path: string
  original_filename: string
  destination_path: string | null
  new_filename: string | null
  file_exists: boolean
  episode_number: number | null
  part_number: number | null
  title: string | null
  year: number | null
  file_size: number
  file_extension: string
  duration_seconds: number | null
  screenshot_paths: string[]
  nfo_path: string | null
  status: 'pending' | 'matched' | 'processed' | 'rejected'
  confidence: number
  matched_by: string | null
  match_reason: string | null
  suggested_match: any | null
  alternatives: any[]
  created_at: string
  processed_at: string | null
}

export const useLibraryStore = defineStore('library', () => {
  const items = ref<LibraryItem[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function fetch(itemType?: 'movie' | 'tv_show') {
    loading.value = true
    error.value = null
    try {
      const params = itemType ? { item_type: itemType } : {}
      const response = await api.get('/library', { params })
      items.value = response.data.items
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
    } finally {
      loading.value = false
    }
  }

  async function create(data: LibraryItemCreate): Promise<LibraryItem | null> {
    try {
      const response = await api.post('/library', data)
      items.value.push(response.data)
      return response.data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return null
    }
  }

  async function update(id: number, data: Partial<LibraryItemCreate>): Promise<LibraryItem | null> {
    try {
      const response = await api.put(`/library/${id}`, data)
      const index = items.value.findIndex(c => c.id === id)
      if (index !== -1) {
        items.value[index] = response.data
      }
      return response.data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return null
    }
  }

  async function remove(id: number, deleteFiles: boolean = false): Promise<boolean> {
    try {
      await api.delete(`/library/${id}`, { params: { delete_files: deleteFiles } })
      items.value = items.value.filter(c => c.id !== id)
      return true
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return false
    }
  }

  async function bulkRemove(ids: number[], deleteFiles: boolean = false): Promise<{ deleted: number; errors: any[] }> {
    try {
      const response = await api.post('/library/bulk-delete', ids, {
        params: { delete_files: deleteFiles }
      })
      // Remove deleted items from local state
      items.value = items.value.filter(c => !ids.includes(c.id))
      return {
        deleted: response.data.deleted_count,
        errors: response.data.errors || [],
      }
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return { deleted: 0, errors: [{ error: e.message }] }
    }
  }

  async function getById(id: number): Promise<LibraryItem | null> {
    try {
      const response = await api.get(`/library/${id}`)
      return response.data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return null
    }
  }

  async function getFiles(id: number, status?: string, seasonId?: number): Promise<MediaFile[]> {
    try {
      const params: any = {}
      if (status) params.status_filter = status
      if (seasonId) params.season_id = seasonId
      const response = await api.get(`/library/${id}/files`, { params })
      return response.data.items
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return []
    }
  }

  async function scan(id: number): Promise<{ matched_files: number } | null> {
    try {
      const response = await api.post(`/library/${id}/scan`)
      return response.data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return null
    }
  }

  async function process(id: number): Promise<{ processed: number; errors: any[] } | null> {
    try {
      const response = await api.post(`/library/${id}/process`)
      return response.data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return null
    }
  }

  async function getSeasons(id: number): Promise<Season[]> {
    try {
      const response = await api.get(`/library/${id}/seasons`)
      return response.data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return []
    }
  }

  async function createSeason(itemId: number, data: SeasonCreate): Promise<Season | null> {
    try {
      const response = await api.post(`/library/${itemId}/seasons`, data)
      return response.data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return null
    }
  }

  async function deleteSeason(itemId: number, seasonNumber: number): Promise<boolean> {
    try {
      await api.delete(`/library/${itemId}/seasons/${seasonNumber}`)
      return true
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return false
    }
  }

  async function updateSeason(itemId: number, seasonNumber: number, data: SeasonCreate): Promise<boolean> {
    try {
      await api.put(`/library/${itemId}/seasons/${seasonNumber}`, data)
      return true
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return false
    }
  }

  // Image management
  async function getImages(itemId: number): Promise<Record<string, { exists: boolean; path: string | null; url: string | null }>> {
    try {
      const response = await api.get(`/library/${itemId}/images`)
      return response.data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return {}
    }
  }

  async function uploadImage(itemId: number, imageType: string, file: File): Promise<boolean> {
    try {
      const formData = new FormData()
      formData.append('file', file)
      await api.post(`/library/${itemId}/images/${imageType}`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      return true
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return false
    }
  }

  async function deleteImage(itemId: number, imageType: string): Promise<boolean> {
    try {
      await api.delete(`/library/${itemId}/images/${imageType}`)
      return true
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return false
    }
  }

  async function getSeasonImages(itemId: number, seasonNumber: number): Promise<Record<string, { exists: boolean; path: string | null; url: string | null }>> {
    try {
      const response = await api.get(`/library/${itemId}/seasons/${seasonNumber}/images`)
      return response.data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return {}
    }
  }

  async function uploadSeasonImage(itemId: number, seasonNumber: number, imageType: string, file: File): Promise<boolean> {
    try {
      const formData = new FormData()
      formData.append('file', file)
      await api.post(`/library/${itemId}/seasons/${seasonNumber}/images/${imageType}`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      return true
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return false
    }
  }

  async function deleteSeasonImage(itemId: number, seasonNumber: number, imageType: string): Promise<boolean> {
    try {
      await api.delete(`/library/${itemId}/seasons/${seasonNumber}/images/${imageType}`)
      return true
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return false
    }
  }

  // NFO management
  async function getNfo(itemId: number): Promise<{ exists: boolean; path: string; content: string }> {
    try {
      const response = await api.get(`/library/${itemId}/nfo`)
      return response.data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return { exists: false, path: '', content: '' }
    }
  }

  async function updateNfo(itemId: number, content: string): Promise<boolean> {
    try {
      await api.put(`/library/${itemId}/nfo`, { content })
      return true
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return false
    }
  }

  async function generateNfo(itemId: number): Promise<boolean> {
    try {
      await api.post(`/library/${itemId}/nfo/generate`)
      return true
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return false
    }
  }

  async function getFileNfo(itemId: number, fileId: number): Promise<{ exists: boolean; path: string; content: string }> {
    try {
      const response = await api.get(`/library/${itemId}/files/${fileId}/nfo`)
      return response.data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
      return { exists: false, path: '', content: '' }
    }
  }

  async function updateFileNfo(itemId: number, fileId: number, content: string): Promise<boolean> {
    try {
      await api.put(`/library/${itemId}/files/${fileId}/nfo`, { content })
      return true
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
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
    bulkRemove,
    getById,
    getFiles,
    scan,
    process,
    getSeasons,
    createSeason,
    deleteSeason,
    updateSeason,
    // Images
    getImages,
    uploadImage,
    deleteImage,
    getSeasonImages,
    uploadSeasonImage,
    deleteSeasonImage,
    // NFO
    getNfo,
    updateNfo,
    generateNfo,
    getFileNfo,
    updateFileNfo,
  }
})
