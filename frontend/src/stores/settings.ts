import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from './api'

export interface GeminiModel {
  name: string
  display_name: string
  description: string
  input_token_limit: number
  output_token_limit: number
}

export interface GeminiStatus {
  has_api_key: boolean
  connected: boolean
  enabled: boolean
  model: string
  has_context_prompt: boolean
}

export interface AIStats {
  total_requests: number
  total_tokens: number
  total_cost: number
  success_rate: number
  by_model: { model: string; requests: number; cost: number }[]
  recent_requests: {
    id: number
    model: string
    request_type: string
    filename: string | null
    tokens: number
    cost: number
    success: boolean
    created_at: string
  }[]
  period_days: number
}

export interface Settings {
  default_source_dir: string
  default_dest_dir: string
  file_stability_seconds: number
  supported_extensions: string[]
  screenshot_count: number
  screenshot_positions: number[]
  screenshot_format: string
  screenshot_quality: number
  confidence_high: number
  confidence_medium: number
  smtp_enabled: boolean
  smtp_host: string
  smtp_from: string
  smtp_to: string
  webhook_discord_enabled: boolean
  webhook_slack_enabled: boolean
  webhook_generic_enabled: boolean
  auth_enabled: boolean
  // Gemini AI
  gemini_enabled: boolean
  gemini_model: string
  gemini_context_prompt: string
  gemini_api_key?: string  // Only sent on update, not returned
}

export const useSettingsStore = defineStore('settings', () => {
  const data = ref<Settings | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function fetch() {
    loading.value = true
    error.value = null
    try {
      const response = await api.get('/settings')
      data.value = response.data
    } catch (e: any) {
      error.value = e.message
    } finally {
      loading.value = false
    }
  }

  async function update(updates: Partial<Settings>): Promise<boolean> {
    try {
      const response = await api.put('/settings', updates)
      data.value = response.data
      return true
    } catch (e: any) {
      error.value = e.message
      return false
    }
  }

  async function testGeminiConnection(): Promise<boolean> {
    try {
      const response = await api.post('/settings/test-gemini')
      return response.data.success
    } catch (e: any) {
      error.value = e.message
      return false
    }
  }

  async function fetchGeminiModels(): Promise<GeminiModel[]> {
    try {
      const response = await api.get('/settings/gemini-models')
      return response.data.models || []
    } catch (e: any) {
      error.value = e.message
      return []
    }
  }

  async function fetchGeminiStatus(): Promise<GeminiStatus | null> {
    try {
      const response = await api.get('/settings/gemini-status')
      return response.data
    } catch (e: any) {
      error.value = e.message
      return null
    }
  }

  async function fetchAIStats(days: number = 30): Promise<AIStats | null> {
    try {
      const response = await api.get('/settings/ai-stats', { params: { days } })
      return response.data
    } catch (e: any) {
      error.value = e.message
      return null
    }
  }

  return {
    data,
    loading,
    error,
    fetch,
    update,
    testGeminiConnection,
    fetchGeminiModels,
    fetchGeminiStatus,
    fetchAIStats,
  }
})
