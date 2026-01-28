import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export interface Toast {
  id: string
  type: 'info' | 'success' | 'warning' | 'error' | 'loading'
  title: string
  message?: string
  progress?: number  // 0-100 for progress indicator
  persistent?: boolean  // Don't auto-dismiss
  dismissible?: boolean  // Show close button
  action?: {
    label: string
    handler: () => void
  }
}

export const useToastStore = defineStore('toast', () => {
  const toasts = ref<Toast[]>([])

  function add(toast: Omit<Toast, 'id'>): string {
    const id = `toast-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
    const newToast: Toast = {
      id,
      dismissible: true,
      ...toast,
    }
    toasts.value.push(newToast)
    console.log('Toast added:', newToast, 'Total toasts:', toasts.value.length)

    // Auto-dismiss non-persistent toasts after 10 seconds
    if (!toast.persistent && toast.type !== 'loading') {
      setTimeout(() => {
        remove(id)
      }, 10000)
    }

    return id
  }

  function remove(id: string) {
    const index = toasts.value.findIndex(t => t.id === id)
    if (index !== -1) {
      toasts.value.splice(index, 1)
    }
  }

  function update(id: string, updates: Partial<Omit<Toast, 'id'>>) {
    const toast = toasts.value.find(t => t.id === id)
    if (toast) {
      Object.assign(toast, updates)

      // If type changed from loading to something else, auto-dismiss after 10 seconds
      if (updates.type && updates.type !== 'loading' && !updates.persistent) {
        setTimeout(() => {
          remove(id)
        }, 10000)
      }
    }
  }

  function clear() {
    toasts.value = []
  }

  // Convenience methods
  function info(title: string, message?: string) {
    return add({ type: 'info', title, message })
  }

  function success(title: string, message?: string) {
    return add({ type: 'success', title, message })
  }

  function warning(title: string, message?: string) {
    return add({ type: 'warning', title, message })
  }

  function error(title: string, message?: string) {
    return add({ type: 'error', title, message })
  }

  function loading(title: string, message?: string) {
    return add({ type: 'loading', title, message, persistent: true, dismissible: false })
  }

  return {
    toasts,
    add,
    remove,
    update,
    clear,
    info,
    success,
    warning,
    error,
    loading,
  }
})
