import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from './api'
import { useToastStore } from './toast'

export interface ScanProgress {
  scan_id: string
  status: 'pending' | 'scanning' | 'classifying' | 'completed' | 'failed'
  total_files: number
  processed_files: number
  progress_percent: number
  new_matches: number
  ai_classified: number
  current_file: string
  started_at: string | null
  completed_at: string | null
  error: string | null
}

export const useScanStore = defineStore('scan', () => {
  const activeScan = ref<ScanProgress | null>(null)
  const toastId = ref<string | null>(null)
  const pollInterval = ref<ReturnType<typeof setInterval> | null>(null)

  // Get toast store at store initialization level
  let toastStore: ReturnType<typeof useToastStore> | null = null

  function getToastStore() {
    if (!toastStore) {
      toastStore = useToastStore()
    }
    return toastStore
  }

  async function startScan() {
    const toast = getToastStore()

    try {
      console.log('Starting scan...')
      const response = await api.post('/monitors/scan-all')
      console.log('Scan response:', response.data)
      const scanId = response.data.scan_id

      // Show loading toast
      toastId.value = toast.loading('Scanning folders...', 'Looking for new media files')
      console.log('Toast created:', toastId.value)

      // Start polling for progress
      startPolling(scanId)

      return scanId
    } catch (e: any) {
      console.error('Scan error:', e)
      toast.error('Scan failed', e.response?.data?.detail || 'Could not start scan')
      return null
    }
  }

  function startPolling(scanId: string) {
    // Clear any existing interval
    if (pollInterval.value) {
      clearInterval(pollInterval.value)
    }

    // Poll every 500ms
    pollInterval.value = setInterval(async () => {
      await fetchScanStatus(scanId)
    }, 500)
  }

  async function fetchScanStatus(scanId: string) {
    const toast = getToastStore()

    try {
      const response = await api.get(`/monitors/scan/${scanId}`)
      activeScan.value = response.data
      console.log('Scan status:', response.data)

      // Update toast with progress
      if (toastId.value && activeScan.value) {
        const scan = activeScan.value

        if (scan.status === 'scanning') {
          toast.update(toastId.value, {
            title: 'Scanning files...',
            message: scan.current_file || `${scan.processed_files}/${scan.total_files} files`,
            progress: scan.progress_percent,
          })
        } else if (scan.status === 'classifying') {
          toast.update(toastId.value, {
            title: 'AI Classification...',
            message: `Analyzing ${scan.ai_classified} files with AI`,
            progress: 100,
          })
        } else if (scan.status === 'completed') {
          // Stop polling
          stopPolling()

          // Update toast to success
          toast.update(toastId.value, {
            type: 'success',
            title: 'Scan completed',
            message: `Found ${scan.new_matches} new matches, ${scan.ai_classified} classified by AI`,
            persistent: false,
          })

          toastId.value = null
          activeScan.value = null
        } else if (scan.status === 'failed') {
          // Stop polling
          stopPolling()

          // Update toast to error
          toast.update(toastId.value, {
            type: 'error',
            title: 'Scan failed',
            message: scan.error || 'Unknown error',
            persistent: false,
          })

          toastId.value = null
          activeScan.value = null
        }
      }
    } catch (e) {
      console.error('Failed to fetch scan status', e)
    }
  }

  function stopPolling() {
    if (pollInterval.value) {
      clearInterval(pollInterval.value)
      pollInterval.value = null
    }
  }

  return {
    activeScan,
    startScan,
    stopPolling,
  }
})
