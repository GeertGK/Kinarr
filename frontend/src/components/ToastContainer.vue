<template>
  <div class="toast-container">
    <TransitionGroup name="toast">
      <div
        v-for="toast in toasts"
        :key="toast.id"
        class="toast-card"
        :class="'toast-' + toast.type"
      >
        <div class="toast-content">
          <!-- Icon or loader -->
          <div class="toast-icon">
            <svg v-if="toast.type === 'loading'" class="spinner" viewBox="0 0 24 24">
              <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="3" fill="none" stroke-dasharray="31.4 31.4" />
            </svg>
            <span v-else-if="toast.type === 'success'">&#10003;</span>
            <span v-else-if="toast.type === 'error'">&#10005;</span>
            <span v-else-if="toast.type === 'warning'">&#9888;</span>
            <span v-else>&#8505;</span>
          </div>

          <!-- Content -->
          <div class="toast-text">
            <div class="toast-title">{{ toast.title }}</div>
            <div v-if="toast.message" class="toast-message">{{ toast.message }}</div>
            <!-- Progress bar -->
            <div v-if="toast.progress !== undefined" class="toast-progress">
              <div class="toast-progress-bar" :style="{ width: toast.progress + '%' }"></div>
            </div>
          </div>

          <!-- Close button -->
          <button
            v-if="toast.dismissible"
            class="toast-close"
            @click="toastStore.remove(toast.id)"
          >
            &#10005;
          </button>
        </div>
      </div>
    </TransitionGroup>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useToastStore, type Toast } from '@/stores/toast'

const toastStore = useToastStore()
const toasts = computed(() => toastStore.toasts)
</script>

<style scoped>
.toast-container {
  position: fixed;
  top: 80px;
  right: 20px;
  z-index: 10000;
  max-width: 380px;
  width: calc(100% - 40px);
  pointer-events: none;
}

.toast-card {
  pointer-events: auto;
  border-radius: 12px;
  overflow: hidden;
  margin-bottom: 12px;
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow:
    0 8px 32px rgba(0, 0, 0, 0.4),
    0 0 0 1px rgba(0, 0, 0, 0.1);
}

.toast-content {
  display: flex;
  align-items: flex-start;
  padding: 14px 16px;
  gap: 12px;
}

.toast-icon {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 600;
}

.toast-text {
  flex-grow: 1;
  min-width: 0;
}

.toast-title {
  font-weight: 600;
  font-size: 14px;
  color: #fff;
}

.toast-message {
  font-size: 12px;
  opacity: 0.8;
  margin-top: 2px;
  color: rgba(255, 255, 255, 0.8);
}

.toast-progress {
  margin-top: 10px;
  height: 4px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 2px;
  overflow: hidden;
}

.toast-progress-bar {
  height: 100%;
  background: rgba(255, 255, 255, 0.8);
  border-radius: 2px;
  transition: width 0.3s ease;
}

.toast-close {
  flex-shrink: 0;
  background: rgba(255, 255, 255, 0.1);
  border: none;
  border-radius: 6px;
  color: rgba(255, 255, 255, 0.6);
  cursor: pointer;
  font-size: 12px;
  padding: 4px 8px;
  transition: all 0.2s ease;
}

.toast-close:hover {
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
}

/* Toast Types */
.toast-loading {
  background: linear-gradient(135deg, rgba(0, 150, 200, 0.9) 0%, rgba(0, 120, 180, 0.9) 100%);
}

.toast-loading .toast-icon {
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
}

.toast-success {
  background: linear-gradient(135deg, rgba(0, 180, 100, 0.9) 0%, rgba(0, 140, 80, 0.9) 100%);
}

.toast-success .toast-icon {
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
}

.toast-error {
  background: linear-gradient(135deg, rgba(220, 60, 80, 0.9) 0%, rgba(180, 40, 60, 0.9) 100%);
}

.toast-error .toast-icon {
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
}

.toast-warning {
  background: linear-gradient(135deg, rgba(230, 150, 0, 0.9) 0%, rgba(200, 120, 0, 0.9) 100%);
}

.toast-warning .toast-icon {
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
}

.toast-info {
  background: linear-gradient(135deg, rgba(0, 180, 220, 0.9) 0%, rgba(0, 140, 180, 0.9) 100%);
}

.toast-info .toast-icon {
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
}

/* Spinner animation */
.spinner {
  width: 20px;
  height: 20px;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

/* Transitions */
.toast-enter-active,
.toast-leave-active {
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.toast-enter-from {
  opacity: 0;
  transform: translateX(100px);
}

.toast-leave-to {
  opacity: 0;
  transform: translateX(100px);
}

.toast-move {
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

/* Responsive */
@media (max-width: 600px) {
  .toast-container {
    left: 12px;
    right: 12px;
    width: auto;
    max-width: none;
  }
}
</style>
