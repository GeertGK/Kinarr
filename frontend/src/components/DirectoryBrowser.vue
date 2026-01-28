<template>
  <v-dialog v-model="dialogOpen" max-width="600" class="neon-dialog">
    <div class="dialog-card glass">
      <div class="dialog-header">
        <v-icon class="mr-2">mdi-folder-search</v-icon>
        Browse Directory
      </div>

      <div class="dialog-content">
        <!-- Current Path -->
        <div class="current-path">
          <v-icon size="18" class="mr-2">mdi-folder-open</v-icon>
          <span class="path-text">{{ currentPath }}</span>
        </div>

        <!-- Loading State -->
        <div v-if="loading" class="loading-state">
          <v-progress-circular indeterminate color="primary" size="32" />
          <span>Loading directories...</span>
        </div>

        <!-- Error State -->
        <v-alert v-else-if="error" type="error" variant="tonal" class="mb-4">
          {{ error }}
        </v-alert>

        <!-- Directory List -->
        <div v-else class="directory-list">
          <!-- Go Up -->
          <div
            v-if="canGoUp"
            class="directory-item parent"
            @click="navigateUp"
          >
            <v-icon size="20" class="mr-3">mdi-arrow-up</v-icon>
            <span class="dir-name">..</span>
          </div>

          <!-- Empty State -->
          <div v-if="entries.length === 0" class="empty-state">
            <v-icon size="40" color="grey">mdi-folder-off</v-icon>
            <span>No subdirectories found</span>
          </div>

          <!-- Directories -->
          <div
            v-for="entry in entries"
            :key="entry.path"
            class="directory-item"
            :class="{ selected: selectedPath === entry.path }"
            @click="selectDirectory(entry)"
            @dblclick="navigateInto(entry)"
          >
            <v-icon size="20" class="mr-3" color="primary">mdi-folder</v-icon>
            <span class="dir-name">{{ entry.name }}</span>
            <v-icon size="16" class="nav-icon">mdi-chevron-right</v-icon>
          </div>
        </div>
      </div>

      <div class="dialog-actions">
        <button class="btn-text" @click="close">Cancel</button>
        <button
          class="btn-neon"
          :disabled="!selectedPath"
          @click="confirmSelection"
        >
          <v-icon start size="18">mdi-check</v-icon>
          Select
        </button>
      </div>
    </div>
  </v-dialog>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import api from '@/stores/api'

interface DirectoryEntry {
  name: string
  path: string
  is_dir: boolean
}

interface Props {
  modelValue: boolean
  initialPath?: string
  restrictToSource?: boolean
}

interface Emits {
  (e: 'update:modelValue', value: boolean): void
  (e: 'select', path: string): void
}

const props = withDefaults(defineProps<Props>(), {
  initialPath: '/',
  restrictToSource: false,
})

const emit = defineEmits<Emits>()

const dialogOpen = ref(props.modelValue)
const currentPath = ref(props.initialPath)
const selectedPath = ref<string | null>(null)
const entries = ref<DirectoryEntry[]>([])
const canGoUp = ref(false)
const parentPath = ref<string | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)

// Sync dialog state with modelValue
watch(() => props.modelValue, (value) => {
  dialogOpen.value = value
  if (value) {
    // Reset state and load initial path
    currentPath.value = props.initialPath || '/'
    selectedPath.value = null
    loadDirectory(currentPath.value)
  }
})

watch(dialogOpen, (value) => {
  emit('update:modelValue', value)
})

async function loadDirectory(path: string) {
  loading.value = true
  error.value = null

  try {
    const response = await api.get('/browse', {
      params: {
        path,
        restrict_to_source: props.restrictToSource,
      },
    })

    currentPath.value = response.data.path
    entries.value = response.data.entries
    canGoUp.value = response.data.can_go_up
    parentPath.value = response.data.parent
    // Auto-select current path
    selectedPath.value = currentPath.value
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Failed to load directory'
    entries.value = []
    canGoUp.value = false
  } finally {
    loading.value = false
  }
}

function selectDirectory(entry: DirectoryEntry) {
  selectedPath.value = entry.path
}

function navigateInto(entry: DirectoryEntry) {
  loadDirectory(entry.path)
}

function navigateUp() {
  if (parentPath.value) {
    loadDirectory(parentPath.value)
  }
}

function confirmSelection() {
  if (selectedPath.value) {
    emit('select', selectedPath.value)
    close()
  }
}

function close() {
  dialogOpen.value = false
}
</script>

<style scoped>
.dialog-card {
  border-radius: 16px;
  overflow: hidden;
}

.dialog-header {
  display: flex;
  align-items: center;
  padding: 20px 24px;
  font-size: 1.125rem;
  font-weight: 600;
  color: #e0e0f0;
  border-bottom: 1px solid rgba(0, 240, 255, 0.1);
}

.dialog-content {
  padding: 24px;
  max-height: 400px;
  overflow-y: auto;
}

.current-path {
  display: flex;
  align-items: center;
  padding: 12px 16px;
  background: rgba(0, 0, 0, 0.3);
  border-radius: 8px;
  margin-bottom: 16px;
  font-size: 0.875rem;
  color: #00f0ff;
}

.path-text {
  font-family: monospace;
  word-break: break-all;
}

.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
  gap: 16px;
  color: rgba(224, 224, 240, 0.6);
}

.directory-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.directory-item {
  display: flex;
  align-items: center;
  padding: 12px 16px;
  border-radius: 8px;
  background: rgba(0, 0, 0, 0.2);
  border: 1px solid transparent;
  cursor: pointer;
  transition: all 0.2s ease;
}

.directory-item:hover {
  background: rgba(0, 240, 255, 0.08);
  border-color: rgba(0, 240, 255, 0.2);
}

.directory-item.selected {
  background: rgba(0, 240, 255, 0.12);
  border-color: rgba(0, 240, 255, 0.4);
}

.directory-item.parent {
  color: rgba(224, 224, 240, 0.6);
}

.directory-item.parent:hover {
  color: #e0e0f0;
}

.dir-name {
  flex: 1;
  color: #e0e0f0;
  font-size: 0.9375rem;
}

.nav-icon {
  opacity: 0;
  color: rgba(224, 224, 240, 0.4);
  transition: opacity 0.2s ease;
}

.directory-item:hover .nav-icon {
  opacity: 1;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
  gap: 12px;
  color: rgba(224, 224, 240, 0.5);
}

.dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid rgba(0, 240, 255, 0.1);
}

.btn-text {
  padding: 10px 20px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: rgba(224, 224, 240, 0.6);
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-text:hover {
  color: #e0e0f0;
  background: rgba(255, 255, 255, 0.05);
}

.btn-neon {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 10px 20px;
  border-radius: 8px;
  border: none;
  background: linear-gradient(135deg, #00f0ff 0%, #00a8ff 100%);
  color: #0a0a14;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-neon:hover:not(:disabled) {
  box-shadow: 0 0 20px rgba(0, 240, 255, 0.4);
  transform: translateY(-1px);
}

.btn-neon:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
</style>
