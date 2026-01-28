<template>
  <div class="files-view">
    <!-- Header -->
    <header class="page-header">
      <h1 class="page-title">
        <v-icon class="mr-3" size="32">mdi-file-video</v-icon>
        {{ $t('files.title') }}
      </h1>
    </header>

    <!-- Status Filter -->
    <div class="status-filter-bar">
      <button
        class="status-btn"
        :class="{ active: statusFilter === 'all' }"
        @click="statusFilter = 'all'"
      >
        <v-icon size="16">mdi-file-multiple</v-icon>
        {{ $t('files.allFiles') }}
      </button>
      <button
        class="status-btn"
        :class="{ active: statusFilter === 'processed' }"
        @click="statusFilter = 'processed'"
      >
        <v-icon size="16">mdi-check-circle</v-icon>
        {{ $t('files.processed') }}
      </button>
      <button
        class="status-btn warning"
        :class="{ active: statusFilter === 'conflicts' }"
        @click="statusFilter = 'conflicts'"
      >
        <v-icon size="16">mdi-alert</v-icon>
        {{ $t('files.conflicts') }}
        <span v-if="conflictCount > 0" class="conflict-badge">{{ conflictCount }}</span>
      </button>
    </div>

    <!-- Filters -->
    <div class="filters-bar glass">
      <div class="filter-group">
        <v-text-field
          v-model="search"
          prepend-inner-icon="mdi-magnify"
          :label="$t('files.search')"
          variant="outlined"
          density="compact"
          hide-details
          clearable
          class="filter-input"
        />
      </div>
      <div class="filter-group">
        <v-select
          v-model="filterLibraryItem"
          :label="$t('files.libraryItem')"
          :items="libraryItemOptions"
          variant="outlined"
          density="compact"
          hide-details
          clearable
          class="filter-input"
        />
      </div>
      <div class="filter-group">
        <v-select
          v-model="sortBy"
          :label="$t('files.sortBy')"
          :items="sortOptions"
          variant="outlined"
          density="compact"
          hide-details
          class="filter-input"
        />
      </div>
    </div>

    <!-- Files Table -->
    <div class="files-card glass" v-if="filteredFiles.length > 0">
      <div class="files-table">
        <div class="table-header">
          <div class="th filename">{{ $t('files.filename') }}</div>
          <div class="th library-item">{{ $t('files.libraryItem') }}</div>
          <div class="th size">{{ $t('files.size') }}</div>
          <div class="th duration">{{ $t('files.duration') }}</div>
          <div class="th confidence">{{ $t('files.confidence') }}</div>
          <div class="th date">{{ $t('files.processedAt') }}</div>
          <div class="th actions"></div>
        </div>

        <div class="table-body">
          <div
            v-for="file in paginatedFiles"
            :key="file.id"
            class="table-row"
            :class="{ 'conflict-row': hasConflictName(file) }"
            @click="viewFile(file)"
          >
            <div class="td filename">
              <div class="file-icon" :class="{ 'conflict-icon': hasConflictName(file) }">
                <v-icon size="20">{{ hasConflictName(file) ? 'mdi-alert' : 'mdi-file-video' }}</v-icon>
              </div>
              <div class="file-info">
                <span class="file-name" :class="{ 'conflict-name': hasConflictName(file) }">{{ file.new_filename }}</span>
                <span class="file-original">{{ file.original_filename }}</span>
              </div>
            </div>
            <div class="td library-item">
              <span v-if="file.library_item_name" class="library-item-name" :class="file.library_item_type">
                <v-icon size="14" class="mr-1">{{ file.library_item_type === 'movie' ? 'mdi-movie' : 'mdi-television' }}</v-icon>
                {{ file.library_item_name }}
              </span>
              <span v-else class="no-data">-</span>
            </div>
            <div class="td size">
              <span class="size-value">{{ formatSize(file.file_size) }}</span>
            </div>
            <div class="td duration">
              <span class="duration-value">{{ formatDuration(file.duration_seconds) }}</span>
            </div>
            <div class="td confidence">
              <div class="confidence-bar" v-if="file.match_confidence">
                <div
                  class="confidence-fill"
                  :class="getConfidenceClass(file.match_confidence)"
                  :style="{ width: (file.match_confidence * 100) + '%' }"
                ></div>
                <span class="confidence-text">{{ (file.match_confidence * 100).toFixed(0) }}%</span>
              </div>
              <span v-else class="no-data">-</span>
            </div>
            <div class="td date">
              <span class="date-value">{{ formatDate(file.processed_at) }}</span>
            </div>
            <div class="td actions">
              <button class="action-btn" @click.stop="viewFile(file)" :title="$t('files.view')">
                <v-icon size="18">mdi-eye</v-icon>
              </button>
              <!-- Reset to Pending for files not actually processed (still in unsorted) -->
              <button
                v-if="isNotActuallyProcessed(file)"
                class="action-btn reset"
                @click.stop="resetToPending(file)"
                :title="$t('files.resetToPending')"
              >
                <v-icon size="18">mdi-refresh</v-icon>
              </button>
              <!-- Undo for files that were actually processed -->
              <button
                v-else
                class="action-btn undo"
                @click.stop="undoProcessing(file)"
                :title="$t('files.undoProcessing')"
              >
                <v-icon size="18">mdi-undo</v-icon>
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- Pagination -->
      <div class="pagination" v-if="totalPages > 1">
        <button
          class="page-btn"
          :disabled="currentPage === 1"
          @click="currentPage--"
        >
          <v-icon size="18">mdi-chevron-left</v-icon>
        </button>
        <span class="page-info">
          Page {{ currentPage }} of {{ totalPages }}
        </span>
        <button
          class="page-btn"
          :disabled="currentPage === totalPages"
          @click="currentPage++"
        >
          <v-icon size="18">mdi-chevron-right</v-icon>
        </button>
      </div>
    </div>

    <!-- Empty State -->
    <div v-else class="empty-state glass">
      <div class="empty-icon">
        <v-icon size="80">mdi-file-video</v-icon>
      </div>
      <h2 class="empty-title">No Files Found</h2>
      <p class="empty-text">{{ $t('files.noFiles') }}</p>
    </div>

    <!-- File Detail Dialog -->
    <v-dialog v-model="detailDialog" max-width="800" class="neon-dialog">
      <div class="dialog-card glass" v-if="selectedFile">
        <div class="dialog-header">
          <v-icon class="mr-2">mdi-file-video</v-icon>
          {{ selectedFile.new_filename }}
        </div>
        <div class="dialog-content">
          <div class="detail-grid">
            <div class="detail-item">
              <span class="detail-label">Original File</span>
              <span class="detail-value mono">{{ selectedFile.original_filename }}</span>
            </div>
            <div class="detail-item">
              <span class="detail-label">Library Item</span>
              <span class="detail-value">{{ selectedFile.library_item_name || '-' }}</span>
            </div>
            <div class="detail-item">
              <span class="detail-label">Size</span>
              <span class="detail-value">{{ formatSize(selectedFile.file_size) }}</span>
            </div>
            <div class="detail-item">
              <span class="detail-label">Duration</span>
              <span class="detail-value">{{ formatDuration(selectedFile.duration_seconds) }}</span>
            </div>
            <div class="detail-item full-width">
              <span class="detail-label">Destination</span>
              <span class="detail-value mono">{{ selectedFile.destination_path }}</span>
            </div>
          </div>

          <!-- Screenshots -->
          <div v-if="selectedFile.screenshot_paths && selectedFile.screenshot_paths.length > 0" class="screenshots-section">
            <h3 class="section-title">
              <v-icon size="18" class="mr-2">mdi-image-multiple</v-icon>
              Screenshots
            </h3>
            <div class="screenshots-grid">
              <div
                v-for="(screenshot, i) in selectedFile.screenshot_paths"
                :key="i"
                class="screenshot-item"
              >
                <img :src="screenshot" :alt="`Screenshot ${i + 1}`" />
              </div>
            </div>
          </div>
        </div>
        <div class="dialog-actions">
          <button class="btn-text" @click="detailDialog = false">{{ $t('common.close') }}</button>
        </div>
      </div>
    </v-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useFileStore, type ProcessedFile } from '@/stores/files'
import { useLibraryStore } from '@/stores/library'
import { useToastStore } from '@/stores/toast'
import api from '@/stores/api'

const { t } = useI18n()
const store = useFileStore()
const libraryStore = useLibraryStore()
const toastStore = useToastStore()

const search = ref('')
const filterLibraryItem = ref<number | null>(null)
const sortBy = ref('processed_at')
const statusFilter = ref<'all' | 'processed' | 'conflicts'>('processed')
const detailDialog = ref(false)
const selectedFile = ref<ProcessedFile | null>(null)
const currentPage = ref(1)
const itemsPerPage = 20

const sortOptions = [
  { title: t('files.processedAt'), value: 'processed_at' },
  { title: t('files.filename'), value: 'filename' },
  { title: t('files.size'), value: 'file_size' },
]

const libraryItemOptions = computed(() =>
  libraryStore.items.map(item => ({ title: item.name, value: item.id }))
)

// Conflict detection: files with (1), (2), etc. in filename
function hasConflictName(file: ProcessedFile): boolean {
  const name = file.new_filename || file.original_filename
  return /\(\d+\)\.[^.]+$/.test(name)
}

// Detect files that have a record but were never actually processed
// (still in unsorted folder, processed_at is epoch/null)
function isNotActuallyProcessed(file: ProcessedFile): boolean {
  if (!file.destination_path) return true
  if (!file.processed_at) return true
  const processedDate = new Date(file.processed_at)
  if (processedDate.getFullYear() <= 1970) return true
  return false
}

const conflictCount = computed(() => store.items.filter(f => hasConflictName(f)).length)

const filteredFiles = computed(() => {
  let files = store.items

  // Filter by status
  if (statusFilter.value === 'conflicts') {
    files = files.filter(f => hasConflictName(f))
  }

  // Filter by search
  if (search.value) {
    const term = search.value.toLowerCase()
    files = files.filter(f =>
      f.new_filename.toLowerCase().includes(term) ||
      f.original_filename.toLowerCase().includes(term)
    )
  }

  return files
})

async function undoProcessing(file: ProcessedFile) {
  try {
    await api.post(`/files/${file.id}/undo-processing`)
    store.items = store.items.filter(f => f.id !== file.id)
    toastStore.success(t('files.undone'), t('files.fileMovedBack'))
  } catch (e: any) {
    toastStore.error(t('common.error'), e.response?.data?.detail || t('files.undoFailed'))
  }
}

async function resetToPending(file: ProcessedFile) {
  try {
    await api.post(`/files/${file.id}/reset-to-pending`)
    store.items = store.items.filter(f => f.id !== file.id)
    toastStore.success(t('files.resetSuccess'), t('files.fileBackToPending'))
  } catch (e: any) {
    toastStore.error(t('common.error'), e.response?.data?.detail || t('files.resetFailed'))
  }
}

const totalPages = computed(() =>
  Math.ceil(filteredFiles.value.length / itemsPerPage)
)

const paginatedFiles = computed(() => {
  const start = (currentPage.value - 1) * itemsPerPage
  return filteredFiles.value.slice(start, start + itemsPerPage)
})

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`
  return `${(bytes / 1024 ** 3).toFixed(2)} GB`
}

function formatDuration(seconds: number | null): string {
  if (!seconds) return '--:--'
  const hours = Math.floor(seconds / 3600)
  const mins = Math.floor((seconds % 3600) / 60)
  const secs = seconds % 60
  if (hours > 0) {
    return `${hours}:${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
  }
  return `${mins}:${secs.toString().padStart(2, '0')}`
}

function formatDate(dateStr: string): string {
  const date = new Date(dateStr)
  return date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

function getConfidenceClass(confidence: number): string {
  if (confidence >= 0.9) return 'high'
  if (confidence >= 0.6) return 'medium'
  return 'low'
}

function viewFile(file: ProcessedFile) {
  selectedFile.value = file
  detailDialog.value = true
}

watch([filterLibraryItem, sortBy, statusFilter], () => {
  currentPage.value = 1
  const statusParam = statusFilter.value === 'all' ? undefined : 'processed'
  store.fetch({
    library_item_id: filterLibraryItem.value || undefined,
    status_filter: statusParam,
    sort_by: sortBy.value,
    limit: 0, // Fetch all files
  })
})

watch(search, () => {
  currentPage.value = 1
})

onMounted(() => {
  store.fetch({ status_filter: 'processed', limit: 0 })
  libraryStore.fetch()
})
</script>

<style scoped>
.files-view {
  padding: 32px;
}

/* Header */
.page-header {
  margin-bottom: 24px;
}

.page-title {
  font-size: 1.75rem;
  font-weight: 700;
  color: #e0e0f0;
  display: flex;
  align-items: center;
}

/* Status Filter Bar */
.status-filter-bar {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}

.status-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 20px;
  border-radius: 10px;
  border: 1px solid rgba(0, 240, 255, 0.2);
  background: rgba(0, 0, 0, 0.2);
  color: rgba(224, 224, 240, 0.6);
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.2s ease;
}

.status-btn:hover {
  background: rgba(0, 240, 255, 0.08);
  color: #e0e0f0;
}

.status-btn.active {
  background: rgba(0, 240, 255, 0.15);
  border-color: rgba(0, 240, 255, 0.4);
  color: #00f0ff;
}

.status-btn.warning.active {
  background: rgba(255, 184, 0, 0.15);
  border-color: rgba(255, 184, 0, 0.4);
  color: #ffb800;
}

.conflict-badge {
  background: rgba(255, 184, 0, 0.3);
  color: #ffb800;
  padding: 2px 8px;
  border-radius: 10px;
  font-size: 0.75rem;
  font-weight: 600;
}

/* Filters Bar */
.filters-bar {
  display: flex;
  gap: 16px;
  padding: 16px 20px;
  border-radius: 12px;
  margin-bottom: 24px;
  flex-wrap: wrap;
}

.filter-group {
  flex: 1;
  min-width: 200px;
}

.filter-input {
  max-width: 300px;
}

/* Files Card */
.files-card {
  border-radius: 16px;
  overflow: hidden;
}

/* Files Table */
.files-table {
  width: 100%;
}

.table-header {
  display: grid;
  grid-template-columns: 2fr 1fr 100px 100px 120px 150px 50px;
  gap: 16px;
  padding: 16px 20px;
  background: rgba(0, 0, 0, 0.2);
  border-bottom: 1px solid rgba(0, 240, 255, 0.1);
}

.th {
  font-size: 0.75rem;
  font-weight: 600;
  color: rgba(224, 224, 240, 0.6);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.table-body {
  max-height: calc(100vh - 350px);
  overflow-y: auto;
}

.table-row {
  display: grid;
  grid-template-columns: 2fr 1fr 100px 100px 120px 150px 50px;
  gap: 16px;
  padding: 14px 20px;
  border-bottom: 1px solid rgba(0, 240, 255, 0.05);
  cursor: pointer;
  transition: background 0.15s ease;
}

.table-row:hover {
  background: rgba(0, 240, 255, 0.05);
}

.table-row.conflict-row {
  background: rgba(255, 184, 0, 0.05);
  border-left: 3px solid #ffb800;
}

.table-row.conflict-row:hover {
  background: rgba(255, 184, 0, 0.1);
}

.td {
  display: flex;
  align-items: center;
  font-size: 0.875rem;
  color: rgba(224, 224, 240, 0.8);
}

.td.filename {
  display: flex;
  gap: 12px;
  min-width: 0;
}

.file-icon {
  width: 36px;
  height: 36px;
  border-radius: 8px;
  background: rgba(0, 240, 255, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #00f0ff;
  flex-shrink: 0;
}

.file-icon.conflict-icon {
  background: rgba(255, 184, 0, 0.15);
  color: #ffb800;
}

.file-name.conflict-name {
  color: #ffb800;
}

.file-info {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.file-name {
  font-weight: 500;
  color: #e0e0f0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.file-original {
  font-size: 0.75rem;
  color: rgba(224, 224, 240, 0.4);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.library-item-name {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 6px;
  font-size: 0.75rem;
  font-weight: 500;
}

.library-item-name.tv_show {
  background: rgba(0, 188, 212, 0.15);
  color: #00bcd4;
}

.library-item-name.movie {
  background: rgba(156, 39, 176, 0.15);
  color: #9c27b0;
}

.size-value,
.duration-value,
.date-value {
  font-family: monospace;
  font-size: 0.8125rem;
}

.no-data {
  color: rgba(224, 224, 240, 0.3);
}

/* Confidence Bar */
.confidence-bar {
  width: 100%;
  height: 6px;
  background: rgba(0, 0, 0, 0.3);
  border-radius: 3px;
  position: relative;
  overflow: hidden;
}

.confidence-fill {
  height: 100%;
  border-radius: 3px;
  transition: width 0.3s ease;
}

.confidence-fill.high {
  background: linear-gradient(90deg, #00ff88, #00d4aa);
}

.confidence-fill.medium {
  background: linear-gradient(90deg, #ffb800, #ff9500);
}

.confidence-fill.low {
  background: linear-gradient(90deg, #ff4757, #c0392b);
}

.confidence-text {
  position: absolute;
  right: -40px;
  top: -6px;
  font-size: 0.75rem;
  font-weight: 600;
  color: rgba(224, 224, 240, 0.7);
}

.td.confidence {
  position: relative;
  padding-right: 45px;
}

/* Actions */
.action-btn {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  border: 1px solid rgba(0, 240, 255, 0.2);
  background: transparent;
  color: rgba(224, 224, 240, 0.6);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s ease;
}

.action-btn:hover {
  background: rgba(0, 240, 255, 0.1);
  border-color: rgba(0, 240, 255, 0.4);
  color: #00f0ff;
}

.action-btn.undo {
  border-color: rgba(255, 184, 0, 0.3);
}

.action-btn.undo:hover {
  background: rgba(255, 184, 0, 0.15);
  border-color: rgba(255, 184, 0, 0.5);
  color: #ffb800;
}

.action-btn.reset {
  border-color: rgba(0, 188, 212, 0.3);
}

.action-btn.reset:hover {
  background: rgba(0, 188, 212, 0.15);
  border-color: rgba(0, 188, 212, 0.5);
  color: #00bcd4;
}

.td.actions {
  display: flex;
  gap: 8px;
}

/* Pagination */
.pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
  padding: 16px 20px;
  border-top: 1px solid rgba(0, 240, 255, 0.1);
}

.page-btn {
  width: 36px;
  height: 36px;
  border-radius: 8px;
  border: 1px solid rgba(0, 240, 255, 0.2);
  background: transparent;
  color: rgba(224, 224, 240, 0.6);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s ease;
}

.page-btn:hover:not(:disabled) {
  background: rgba(0, 240, 255, 0.1);
  border-color: rgba(0, 240, 255, 0.4);
  color: #00f0ff;
}

.page-btn:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}

.page-info {
  font-size: 0.875rem;
  color: rgba(224, 224, 240, 0.6);
}

/* Empty State */
.empty-state {
  border-radius: 16px;
  padding: 60px 40px;
  text-align: center;
}

.empty-icon {
  width: 120px;
  height: 120px;
  margin: 0 auto 24px;
  border-radius: 50%;
  background: linear-gradient(135deg, rgba(0, 240, 255, 0.1) 0%, rgba(255, 0, 255, 0.05) 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  color: rgba(0, 240, 255, 0.5);
}

.empty-title {
  font-size: 1.5rem;
  font-weight: 600;
  color: #e0e0f0;
  margin-bottom: 8px;
}

.empty-text {
  color: rgba(224, 224, 240, 0.5);
  max-width: 400px;
  margin: 0 auto;
}

/* Dialog */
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
}

.dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid rgba(0, 240, 255, 0.1);
}

/* Detail Grid */
.detail-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}

.detail-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.detail-item.full-width {
  grid-column: 1 / -1;
}

.detail-label {
  font-size: 0.75rem;
  font-weight: 600;
  color: rgba(224, 224, 240, 0.5);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.detail-value {
  font-size: 0.9375rem;
  color: #e0e0f0;
}

.detail-value.mono {
  font-family: monospace;
  font-size: 0.8125rem;
  color: #00f0ff;
  word-break: break-all;
}

/* Screenshots Section */
.screenshots-section {
  margin-top: 24px;
  padding-top: 24px;
  border-top: 1px solid rgba(0, 240, 255, 0.1);
}

.section-title {
  font-size: 0.9375rem;
  font-weight: 600;
  color: #e0e0f0;
  display: flex;
  align-items: center;
  margin-bottom: 16px;
}

.screenshots-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.screenshot-item {
  border-radius: 8px;
  overflow: hidden;
  aspect-ratio: 16/9;
  background: rgba(0, 0, 0, 0.3);
}

.screenshot-item img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

/* Buttons */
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

/* Responsive */
@media (max-width: 1200px) {
  .table-header,
  .table-row {
    grid-template-columns: 2fr 100px 100px 120px 50px;
  }

  .th.library-item,
  .td.library-item,
  .th.date,
  .td.date {
    display: none;
  }
}

@media (max-width: 768px) {
  .files-view {
    padding: 16px;
  }

  .filters-bar {
    flex-direction: column;
  }

  .filter-group {
    min-width: unset;
  }

  .filter-input {
    max-width: none;
  }

  .table-header,
  .table-row {
    grid-template-columns: 1fr 100px 50px;
  }

  .th.size,
  .td.size,
  .th.duration,
  .td.duration,
  .th.confidence,
  .td.confidence {
    display: none;
  }

  .screenshots-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .detail-grid {
    grid-template-columns: 1fr;
  }
}
</style>
