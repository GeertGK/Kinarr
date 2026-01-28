<template>
  <div v-if="item" class="item-view">
    <!-- Hero Section with Backdrop -->
    <section class="hero-section">
      <div
        class="hero-backdrop"
        :style="{ backgroundImage: item.backdrop_path ? `url(/api/library/${item.id}/images/backdrop?t=${cacheKey})` : 'linear-gradient(135deg, #1a1a2e 0%, #0a0a14 100%)' }"
      >
        <div class="hero-gradient"></div>

        <!-- Hero Content -->
        <div class="hero-content">
          <div class="hero-poster" v-if="item.cover_path">
            <img :src="`/api/library/${item.id}/images/cover?t=${cacheKey}`" :alt="item.name" />
          </div>

          <div class="hero-info">
            <span class="type-badge" :class="item.item_type === 'movie' ? 'badge-movie' : 'badge-tv'">
              {{ item.item_type === 'movie' ? 'Movie' : 'TV Show' }}
            </span>

            <h1 class="hero-title">{{ item.name }}</h1>

            <div class="hero-meta">
              <span v-if="item.year">{{ item.year }}</span>
              <span v-if="item.item_type === 'tv_show' && seasons.length">
                {{ seasons.length }} Season{{ seasons.length > 1 ? 's' : '' }}
              </span>
              <span>{{ item.file_count }} Files</span>
              <span v-if="item.pending_count > 0" class="pending-indicator">
                <v-icon size="14">mdi-clock-alert</v-icon>
                {{ item.pending_count }} Pending
              </span>
            </div>

            <p v-if="item.description" class="hero-description">{{ item.description }}</p>

            <div class="hero-actions">
              <button class="btn-neon" @click="handleScan">
                <v-icon start>mdi-magnify-scan</v-icon>
                Scan Files
              </button>
              <button class="btn-neon-outline" @click="handleProcess" v-if="item.pending_count > 0">
                <v-icon start>mdi-cog-play</v-icon>
                Process All
              </button>
              <button class="btn-neon-outline" @click="editMode = true">
                <v-icon start>mdi-pencil</v-icon>
                Edit
              </button>
              <button class="btn-danger-outline" @click="confirmDelete">
                <v-icon start>mdi-delete</v-icon>
                Delete
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Content Tabs -->
    <div class="content-section">
      <div class="tabs-container">
        <button
          v-for="tab in tabs"
          :key="tab.value"
          class="tab-btn"
          :class="{ active: activeTab === tab.value }"
          @click="activeTab = tab.value"
        >
          <v-icon start size="18">{{ tab.icon }}</v-icon>
          {{ tab.label }}
        </button>
      </div>

      <!-- Overview Tab -->
      <div v-if="activeTab === 'overview'" class="tab-content">
        <div class="overview-grid">
          <!-- Patterns Card -->
          <div class="info-card glass">
            <h3 class="card-title">
              <v-icon start>mdi-regex</v-icon>
              Regex Patterns
            </h3>
            <div v-if="item.regex_patterns?.length" class="patterns-list">
              <code v-for="(pattern, idx) in item.regex_patterns" :key="idx" class="pattern-item">
                {{ pattern }}
              </code>
            </div>
            <p v-else class="text-grey">No patterns configured</p>
          </div>

          <!-- Settings Card -->
          <div class="info-card glass">
            <h3 class="card-title">
              <v-icon start>mdi-cog</v-icon>
              Settings
            </h3>
            <div class="settings-grid">
              <div class="setting-item">
                <span class="setting-label">Auto Process</span>
                <v-chip :color="item.auto_process ? 'success' : 'grey'" size="small">
                  {{ item.auto_process ? 'Enabled' : 'Disabled' }}
                </v-chip>
              </div>
              <div class="setting-item">
                <span class="setting-label">Confidence</span>
                <span class="setting-value">{{ (item.confidence_threshold * 100).toFixed(0) }}%</span>
              </div>
              <div class="setting-item">
                <span class="setting-label">Screenshots</span>
                <v-chip :color="item.generate_screenshots ? 'success' : 'grey'" size="small">
                  {{ item.generate_screenshots ? 'Yes' : 'No' }}
                </v-chip>
              </div>
              <div class="setting-item">
                <span class="setting-label">NFO Files</span>
                <v-chip :color="item.generate_nfo ? 'success' : 'grey'" size="small">
                  {{ item.generate_nfo ? 'Yes' : 'No' }}
                </v-chip>
              </div>
            </div>
          </div>

          <!-- Path Card -->
          <div class="info-card glass full-width">
            <h3 class="card-title">
              <v-icon start>mdi-folder</v-icon>
              Destination Path
            </h3>
            <code class="path-display">{{ item.destination_path }}</code>
          </div>
        </div>
      </div>

      <!-- Seasons Tab (TV Shows only) -->
      <div v-if="activeTab === 'seasons' && item.item_type === 'tv_show'" class="tab-content">
        <div v-for="season in seasons" :key="season.id" class="season-section">
          <div class="season-header">
            <div class="season-info" @click="toggleSeason(season.id)">
              <div class="season-poster" v-if="season.cover_path">
                <img :src="`/api/library/${item.id}/seasons/${season.season_number}/images/cover?t=${cacheKey}`" :alt="`Season ${season.season_number}`" />
              </div>
              <div v-else class="season-poster-placeholder">
                <v-icon size="32">mdi-folder-multiple</v-icon>
              </div>
              <div>
                <h3 class="season-title">Season {{ season.season_number }}</h3>
                <p class="season-name" v-if="season.name">{{ season.name }}</p>
                <p class="season-meta">{{ season.file_count }} Episodes</p>
              </div>
            </div>
            <div class="season-actions">
              <button class="icon-btn" @click.stop="openSeasonEditDialog(season)" title="Edit Season">
                <v-icon size="18">mdi-pencil</v-icon>
              </button>
              <button class="icon-btn" @click.stop="openSeasonImagesDialog(season)" title="Edit Images">
                <v-icon size="18">mdi-image-edit</v-icon>
              </button>
              <v-icon @click="toggleSeason(season.id)">{{ expandedSeasons.includes(season.id) ? 'mdi-chevron-up' : 'mdi-chevron-down' }}</v-icon>
            </div>
          </div>

          <div v-if="expandedSeasons.includes(season.id)" class="season-episodes">
            <div
              v-for="file in seasonFiles[season.id] || []"
              :key="file.id"
              class="episode-card glass"
            >
              <div class="episode-thumbnail">
                <img
                  v-if="file.screenshot_paths?.length > 0"
                  :src="getFileScreenshotUrl(file.id)"
                  alt="Episode thumbnail"
                  @error="handleThumbnailError"
                />
                <div v-else class="thumbnail-placeholder">
                  <v-icon size="24">mdi-image-off</v-icon>
                </div>
                <span class="episode-number" v-if="file.episode_number">
                  E{{ String(file.episode_number).padStart(2, '0') }}
                </span>
              </div>
              <div class="episode-info">
                <h4 class="episode-title">{{ file.title || file.original_filename }}</h4>
                <p class="episode-meta">
                  {{ formatFileSize(file.file_size) }}
                  <span v-if="file.duration_seconds"> &bull; {{ formatDuration(file.duration_seconds) }}</span>
                </p>
              </div>
              <span class="badge-status" :class="`badge-${file.status}`">{{ file.status }}</span>
            </div>
          </div>
        </div>

        <div v-if="seasons.length === 0" class="empty-message">
          <v-icon size="48" color="grey">mdi-folder-multiple</v-icon>
          <p>No seasons yet. Scan for files to create seasons automatically.</p>
        </div>
      </div>

      <!-- Files Tab -->
      <div v-if="activeTab === 'files'" class="tab-content">
        <!-- File Filter -->
        <div v-if="files.length > 0" class="files-filter">
          <button
            class="filter-btn"
            :class="{ active: fileFilter === 'all' }"
            @click="fileFilter = 'all'"
          >
            All ({{ files.length }})
          </button>
          <button
            class="filter-btn"
            :class="{ active: fileFilter === 'conflicts' }"
            @click="fileFilter = 'conflicts'"
          >
            <v-icon size="14" start>mdi-alert</v-icon>
            Conflicts ({{ conflictFiles.length }})
          </button>
          <button
            class="filter-btn"
            :class="{ active: fileFilter === 'not-processed' }"
            @click="fileFilter = 'not-processed'"
          >
            <v-icon size="14" start>mdi-clock</v-icon>
            Not Processed ({{ notProcessedFiles.length }})
          </button>
        </div>

        <div v-if="filteredFiles.length > 0" class="files-grid">
          <div
            v-for="file in filteredFiles"
            :key="file.id"
            class="file-card glass"
            :class="{
              'file-missing': file.file_exists === false,
              'file-not-processed': isNotActuallyProcessed(file),
              'file-conflict': hasConflictName(file)
            }"
          >
            <!-- Not actually processed warning (still in unsorted folder) -->
            <div v-if="isNotActuallyProcessed(file)" class="file-not-processed-overlay">
              <div class="not-processed-content">
                <v-icon size="28" color="info">mdi-file-clock</v-icon>
                <span class="not-processed-text">Not yet sorted</span>
                <div class="not-processed-actions">
                  <button class="btn-reset-pending" @click.stop="resetToPending(file)">
                    <v-icon size="14">mdi-refresh</v-icon>
                    Back to Pending
                  </button>
                  <button class="btn-remove-file small" @click.stop="removeFileRecord(file)">
                    <v-icon size="14">mdi-delete</v-icon>
                  </button>
                </div>
              </div>
            </div>
            <!-- Missing file warning (was processed but file gone) -->
            <div v-else-if="file.file_exists === false" class="file-missing-overlay">
              <div class="missing-content">
                <v-icon size="32" color="warning">mdi-file-alert</v-icon>
                <span class="missing-text">File not found on disk</span>
                <button class="btn-remove-file" @click.stop="removeFileRecord(file)">
                  <v-icon size="14">mdi-delete</v-icon>
                  Remove from list
                </button>
              </div>
            </div>
            <div class="file-thumbnail">
              <img
                v-if="file.screenshot_paths?.length > 0"
                :src="getFileScreenshotUrl(file.id)"
                alt="File thumbnail"
                @error="handleThumbnailError"
              />
              <div v-else class="thumbnail-placeholder">
                <v-icon size="24">mdi-image-off</v-icon>
              </div>
            </div>
            <div class="file-info">
              <h4 class="file-title" :class="{ 'conflict-name': hasConflictName(file) }">
                {{ file.new_filename || file.original_filename }}
                <v-icon v-if="hasConflictName(file)" size="14" color="warning" class="ml-1">mdi-alert</v-icon>
              </h4>
              <p class="file-meta">
                {{ formatFileSize(file.file_size) }}
                <span v-if="file.duration_seconds"> &bull; {{ formatDuration(file.duration_seconds) }}</span>
              </p>
            </div>
            <div class="file-actions-row">
              <button
                v-if="file.status === 'processed' && file.file_exists !== false"
                class="icon-btn warning"
                @click.stop="undoProcessing(file)"
                title="Undo: move back to unsorted"
              >
                <v-icon size="16">mdi-undo</v-icon>
              </button>
              <span class="badge-status" :class="`badge-${file.status}`">{{ file.status }}</span>
            </div>
          </div>
        </div>

        <div v-else-if="files.length === 0" class="empty-message">
          <v-icon size="48" color="grey">mdi-file-video</v-icon>
          <p>No files yet. Click "Scan Files" to find matching files.</p>
        </div>
        <div v-else class="empty-message">
          <v-icon size="48" color="grey">mdi-filter-off</v-icon>
          <p>No files match the current filter.</p>
        </div>
      </div>

      <!-- Images Tab -->
      <div v-if="activeTab === 'images'" class="tab-content">
        <div class="images-grid">
          <!-- Cover Image -->
          <div class="image-upload-card glass">
            <h4 class="image-label">Cover / Poster</h4>
            <div
              class="image-preview"
              :class="{ 'has-image': images.cover?.exists }"
              @click="triggerUpload('cover')"
              @dragover.prevent
              @drop.prevent="handleDrop($event, 'cover')"
            >
              <img v-if="images.cover?.exists" :src="images.cover.url + '?t=' + cacheKey" alt="Cover" />
              <div v-else class="upload-placeholder">
                <v-icon size="48">mdi-image-plus</v-icon>
                <span>Drop or click to upload</span>
              </div>
            </div>
            <div class="image-actions" v-if="images.cover?.exists">
              <v-btn size="small" variant="text" color="error" @click="deleteImage('cover')">
                <v-icon start>mdi-delete</v-icon> Remove
              </v-btn>
            </div>
          </div>

          <!-- Backdrop Image -->
          <div class="image-upload-card glass">
            <h4 class="image-label">Backdrop</h4>
            <div
              class="image-preview backdrop-preview"
              :class="{ 'has-image': images.backdrop?.exists }"
              @click="triggerUpload('backdrop')"
              @dragover.prevent
              @drop.prevent="handleDrop($event, 'backdrop')"
            >
              <img v-if="images.backdrop?.exists" :src="images.backdrop.url + '?t=' + cacheKey" alt="Backdrop" />
              <div v-else class="upload-placeholder">
                <v-icon size="48">mdi-image-plus</v-icon>
                <span>Drop or click to upload</span>
              </div>
            </div>
            <div class="image-actions" v-if="images.backdrop?.exists">
              <v-btn size="small" variant="text" color="error" @click="deleteImage('backdrop')">
                <v-icon start>mdi-delete</v-icon> Remove
              </v-btn>
            </div>
          </div>
        </div>

        <input ref="fileInput" type="file" accept="image/*" style="display: none" @change="handleFileSelect" />
      </div>

      <!-- NFO Tab -->
      <div v-if="activeTab === 'nfo'" class="tab-content">
        <div class="nfo-section glass">
          <div class="nfo-header">
            <h3 class="card-title">
              <v-icon start>mdi-file-xml</v-icon>
              NFO Content
            </h3>
            <div class="nfo-actions">
              <v-btn variant="text" @click="generateNfo">
                <v-icon start>mdi-auto-fix</v-icon>
                Generate
              </v-btn>
              <button class="btn-neon" @click="saveNfo">
                <v-icon start>mdi-content-save</v-icon>
                Save
              </button>
            </div>
          </div>
          <v-textarea
            v-model="nfoContent"
            class="nfo-editor"
            rows="20"
            variant="outlined"
            hide-details
          />
        </div>
      </div>
    </div>

    <!-- Edit Dialog -->
    <v-dialog v-model="editMode" max-width="700">
      <v-card class="glass">
        <v-card-title class="dialog-title">
          <v-icon start>mdi-pencil</v-icon>
          Edit {{ item.name }}
        </v-card-title>
        <v-card-text>
          <v-form v-model="formValid">
            <v-text-field v-model="editForm.name" label="Name" required />
            <v-text-field v-model.number="editForm.year" label="Year" type="number" />
            <v-textarea v-model="editForm.description" label="Description" rows="2" />
            <v-combobox
              v-model="editForm.regex_patterns"
              label="Regex Patterns"
              multiple
              chips
              closable-chips
            />
            <v-switch v-model="editForm.auto_process" label="Auto Process" color="primary" />
            <v-slider
              v-model="editForm.confidence_threshold"
              label="Confidence Threshold"
              min="0" max="1" step="0.05"
              thumb-label
            />
          </v-form>
        </v-card-text>
        <v-card-actions class="dialog-actions">
          <v-btn color="error" variant="text" @click="confirmDelete">Delete</v-btn>
          <v-spacer />
          <v-btn variant="text" @click="editMode = false">Cancel</v-btn>
          <button class="btn-neon" @click="saveEdit">Save</button>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Delete Confirmation -->
    <v-dialog v-model="deleteDialog" max-width="450">
      <v-card class="glass">
        <v-card-title>
          <v-icon start color="error">mdi-alert</v-icon>
          Delete {{ item.name }}?
        </v-card-title>
        <v-card-text>
          <p class="mb-4">This will remove the item from your library database.</p>

          <v-checkbox
            v-model="deleteFilesOption"
            color="error"
            hide-details
            density="compact"
          >
            <template #label>
              <span class="delete-files-label">
                <v-icon start size="18" color="error">mdi-folder-remove</v-icon>
                Also delete files from disk
              </span>
            </template>
          </v-checkbox>

          <v-alert
            v-if="deleteFilesOption"
            type="warning"
            variant="tonal"
            density="compact"
            class="mt-3"
          >
            <strong>Warning:</strong> This will permanently delete all files in:<br>
            <code>{{ item.destination_path }}</code>
          </v-alert>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="deleteDialog = false">Cancel</v-btn>
          <v-btn color="error" @click="handleDelete">
            {{ deleteFilesOption ? 'Delete All' : 'Delete' }}
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Season Edit Dialog -->
    <v-dialog v-model="seasonEditDialog" max-width="500">
      <v-card class="glass" v-if="editingSeasonData">
        <v-card-title class="dialog-title">
          <v-icon start>mdi-pencil</v-icon>
          Edit Season {{ editingSeasonData.season_number }}
        </v-card-title>
        <v-card-text>
          <v-text-field
            v-model.number="editingSeasonData.season_number"
            label="Season Number"
            type="number"
            min="1"
            variant="outlined"
            class="mb-4"
          />
          <v-text-field
            v-model="editingSeasonData.name"
            label="Season Name"
            placeholder="e.g. The Beginning, Final Season"
            variant="outlined"
            class="mb-4"
          />
          <v-text-field
            v-model="editingSeasonData.folder_name"
            label="Folder Name (optional)"
            placeholder="Leave empty for default"
            hint="Custom folder name, defaults to 'Season XX'"
            persistent-hint
            variant="outlined"
          />
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="seasonEditDialog = false">Cancel</v-btn>
          <v-btn color="primary" @click="saveSeasonEdit">Save</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Season Images Dialog -->
    <v-dialog v-model="seasonImagesDialog" max-width="700">
      <v-card class="glass" v-if="editingSeason">
        <v-card-title class="dialog-title">
          <v-icon start>mdi-image-multiple</v-icon>
          Season {{ editingSeason.season_number }} Images
          <span v-if="editingSeason.name" class="season-dialog-name">{{ editingSeason.name }}</span>
        </v-card-title>
        <v-card-text>
          <div class="season-images-grid">
            <!-- Cover Image -->
            <div class="image-upload-card">
              <h4 class="image-label">Cover / Poster</h4>
              <div
                class="image-preview"
                :class="{ 'has-image': seasonImages.cover?.exists }"
                @click="triggerSeasonUpload('cover')"
                @dragover.prevent
                @drop.prevent="handleSeasonDrop($event, 'cover')"
              >
                <img v-if="seasonImages.cover?.exists" :src="seasonImages.cover.url + '?t=' + cacheKey" alt="Cover" />
                <div v-else class="upload-placeholder">
                  <v-icon size="48">mdi-image-plus</v-icon>
                  <span>Drop or click to upload</span>
                </div>
              </div>
              <div class="image-actions" v-if="seasonImages.cover?.exists">
                <v-btn size="small" variant="text" color="error" @click="deleteSeasonImage('cover')">
                  <v-icon start>mdi-delete</v-icon> Remove
                </v-btn>
              </div>
            </div>

            <!-- Backdrop Image -->
            <div class="image-upload-card">
              <h4 class="image-label">Backdrop</h4>
              <div
                class="image-preview backdrop-preview"
                :class="{ 'has-image': seasonImages.backdrop?.exists }"
                @click="triggerSeasonUpload('backdrop')"
                @dragover.prevent
                @drop.prevent="handleSeasonDrop($event, 'backdrop')"
              >
                <img v-if="seasonImages.backdrop?.exists" :src="seasonImages.backdrop.url + '?t=' + cacheKey" alt="Backdrop" />
                <div v-else class="upload-placeholder">
                  <v-icon size="48">mdi-image-plus</v-icon>
                  <span>Drop or click to upload</span>
                </div>
              </div>
              <div class="image-actions" v-if="seasonImages.backdrop?.exists">
                <v-btn size="small" variant="text" color="error" @click="deleteSeasonImage('backdrop')">
                  <v-icon start>mdi-delete</v-icon> Remove
                </v-btn>
              </div>
            </div>
          </div>

          <input ref="seasonFileInput" type="file" accept="image/*" style="display: none" @change="handleSeasonFileSelect" />
        </v-card-text>
        <v-card-actions class="dialog-actions">
          <v-spacer />
          <v-btn variant="text" @click="seasonImagesDialog = false">Close</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>

  <!-- Loading State -->
  <div v-else class="loading-state">
    <v-progress-circular indeterminate color="primary" size="64" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useLibraryStore, type LibraryItem, type Season, type MediaFile } from '@/stores/library'
import { useToastStore } from '@/stores/toast'
import api from '@/stores/api'

const route = useRoute()
const router = useRouter()
const libraryStore = useLibraryStore()
const toastStore = useToastStore()

const item = ref<LibraryItem | null>(null)
const seasons = ref<Season[]>([])
const files = ref<MediaFile[]>([])
const seasonFiles = ref<Record<number, MediaFile[]>>({})
const images = ref<Record<string, { exists: boolean; path: string | null; url: string | null }>>({})
const nfoContent = ref('')
const cacheKey = ref(Date.now())

const activeTab = ref('overview')
const expandedSeasons = ref<number[]>([])
const editMode = ref(false)
const deleteDialog = ref(false)
const deleteFilesOption = ref(false)
const formValid = ref(false)
const uploadingImageType = ref<string | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)

// Season images
const seasonImagesDialog = ref(false)
const editingSeason = ref<Season | null>(null)
const seasonImages = ref<Record<string, { exists: boolean; path: string | null; url: string | null }>>({})
const seasonFileInput = ref<HTMLInputElement | null>(null)
const uploadingSeasonImageType = ref<string | null>(null)

// Season editing
const seasonEditDialog = ref(false)
const editingSeasonData = ref<{ season_number: number; name: string; folder_name: string } | null>(null)
const originalSeasonNumber = ref<number | null>(null)

// File filtering
const fileFilter = ref<'all' | 'conflicts' | 'not-processed'>('all')

const editForm = ref({
  name: '',
  year: null as number | null,
  description: '',
  regex_patterns: [] as string[],
  auto_process: true,
  confidence_threshold: 0.6,
})

const tabs = computed(() => {
  const baseTabs = [
    { value: 'overview', label: 'Overview', icon: 'mdi-information' },
  ]
  if (item.value?.item_type === 'tv_show') {
    baseTabs.push({ value: 'seasons', label: 'Seasons', icon: 'mdi-folder-multiple' })
  }
  baseTabs.push(
    { value: 'files', label: 'Files', icon: 'mdi-file-video' },
    { value: 'images', label: 'Images', icon: 'mdi-image' },
    { value: 'nfo', label: 'NFO', icon: 'mdi-file-xml' },
  )
  return baseTabs
})

const itemId = computed(() => Number(route.params.id))

// File filtering computed
const conflictFiles = computed(() =>
  files.value.filter(f => hasConflictName(f))
)

const notProcessedFiles = computed(() =>
  files.value.filter(f => isNotActuallyProcessed(f))
)

const filteredFiles = computed(() => {
  if (fileFilter.value === 'conflicts') return conflictFiles.value
  if (fileFilter.value === 'not-processed') return notProcessedFiles.value
  return files.value
})

function hasConflictName(file: MediaFile): boolean {
  const name = file.new_filename || file.original_filename
  // Match patterns like (1), (2), etc. at the end of filename before extension
  return /\(\d+\)\.[^.]+$/.test(name)
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`
  return `${(bytes / 1024 ** 3).toFixed(2)} GB`
}

function formatDuration(seconds: number): string {
  const hrs = Math.floor(seconds / 3600)
  const mins = Math.floor((seconds % 3600) / 60)
  if (hrs > 0) return `${hrs}h ${mins}m`
  return `${mins}m`
}

function getFileScreenshotUrl(fileId: number): string {
  return `/api/files/${fileId}/screenshot?t=${cacheKey.value}`
}

function handleThumbnailError(event: Event) {
  const target = event.target as HTMLImageElement
  target.style.display = 'none'
}

function toggleSeason(seasonId: number) {
  const idx = expandedSeasons.value.indexOf(seasonId)
  if (idx === -1) {
    expandedSeasons.value.push(seasonId)
    loadSeasonFiles(seasonId)
  } else {
    expandedSeasons.value.splice(idx, 1)
  }
}

async function loadSeasonFiles(seasonId: number) {
  const season = seasons.value.find(s => s.id === seasonId)
  if (season && !seasonFiles.value[seasonId]) {
    seasonFiles.value[seasonId] = await libraryStore.getFiles(itemId.value, undefined, seasonId)
  }
}

async function loadData() {
  item.value = await libraryStore.getById(itemId.value)
  if (!item.value) {
    router.push('/library')
    return
  }

  if (item.value.item_type === 'tv_show') {
    seasons.value = await libraryStore.getSeasons(itemId.value)
    if (seasons.value.length > 0) {
      expandedSeasons.value = [seasons.value[0].id]
      await loadSeasonFiles(seasons.value[0].id)
    }
  }

  files.value = await libraryStore.getFiles(itemId.value)
  images.value = await libraryStore.getImages(itemId.value)

  const nfoData = await libraryStore.getNfo(itemId.value)
  nfoContent.value = nfoData.content

  editForm.value = {
    name: item.value.name,
    year: item.value.year,
    description: item.value.description || '',
    regex_patterns: item.value.regex_patterns || [],
    auto_process: item.value.auto_process,
    confidence_threshold: item.value.confidence_threshold,
  }
}

async function handleScan() {
  const toast = toastStore.loading('Scanning...', 'Looking for matching files')
  const result = await libraryStore.scan(itemId.value)
  toastStore.update(toast, {
    type: 'success',
    title: 'Scan Complete',
    message: `Found ${result?.matched_files || 0} matching files`,
  })
  await loadData()
}

async function handleProcess() {
  const toast = toastStore.loading('Processing...', 'Moving matched files')
  const result = await libraryStore.process(itemId.value)
  toastStore.update(toast, {
    type: 'success',
    title: 'Processing Complete',
    message: `Processed ${result?.processed || 0} files`,
  })
  await loadData()
}

async function saveEdit() {
  await libraryStore.update(itemId.value, editForm.value)
  toastStore.success('Saved', 'Changes saved successfully')
  editMode.value = false
  await loadData()
}

function confirmDelete() {
  editMode.value = false
  deleteFilesOption.value = false  // Reset option
  deleteDialog.value = true
}

async function handleDelete() {
  const deletingFiles = deleteFilesOption.value
  await libraryStore.remove(itemId.value, deletingFiles)

  if (deletingFiles) {
    toastStore.success('Deleted', 'Item and files deleted successfully')
  } else {
    toastStore.success('Deleted', 'Item removed from library')
  }
  router.push('/library')
}

async function removeFileRecord(file: MediaFile) {
  try {
    await api.delete(`/files/${file.id}`)
    // Remove from local state
    files.value = files.value.filter(f => f.id !== file.id)
    // Also remove from season files
    for (const seasonId of Object.keys(seasonFiles.value)) {
      seasonFiles.value[Number(seasonId)] = seasonFiles.value[Number(seasonId)].filter(f => f.id !== file.id)
    }
    toastStore.success('Removed', 'File record removed from library')
  } catch (e: any) {
    toastStore.error('Error', e.response?.data?.detail || 'Failed to remove file record')
  }
}

function isNotActuallyProcessed(file: MediaFile): boolean {
  // File is "not actually processed" if:
  // - It has no destination_path (never moved)
  // - OR processed_at is null or epoch (1970)
  if (!file.destination_path) return true
  if (!file.processed_at) return true

  // Check for epoch date (1970-01-01)
  const processedDate = new Date(file.processed_at)
  if (processedDate.getFullYear() <= 1970) return true

  return false
}

async function resetToPending(file: MediaFile) {
  try {
    await api.post(`/files/${file.id}/reset-to-pending`)
    // Remove from local state
    files.value = files.value.filter(f => f.id !== file.id)
    // Also remove from season files
    for (const seasonId of Object.keys(seasonFiles.value)) {
      seasonFiles.value[Number(seasonId)] = seasonFiles.value[Number(seasonId)].filter(f => f.id !== file.id)
    }
    toastStore.success('Reset', 'File moved back to pending for re-processing')
  } catch (e: any) {
    toastStore.error('Error', e.response?.data?.detail || 'Failed to reset file')
  }
}

async function undoProcessing(file: MediaFile) {
  try {
    await api.post(`/files/${file.id}/undo-processing`)
    // Remove from local state
    files.value = files.value.filter(f => f.id !== file.id)
    // Also remove from season files
    for (const seasonId of Object.keys(seasonFiles.value)) {
      seasonFiles.value[Number(seasonId)] = seasonFiles.value[Number(seasonId)].filter(f => f.id !== file.id)
    }
    toastStore.success('Undone', 'File moved back to unsorted folder')
  } catch (e: any) {
    toastStore.error('Error', e.response?.data?.detail || 'Failed to undo processing')
  }
}

// Season editing
function openSeasonEditDialog(season: Season) {
  originalSeasonNumber.value = season.season_number
  editingSeasonData.value = {
    season_number: season.season_number,
    name: season.name || '',
    folder_name: season.folder_name || '',
  }
  seasonEditDialog.value = true
}

async function saveSeasonEdit() {
  if (!editingSeasonData.value || originalSeasonNumber.value === null) return

  try {
    await libraryStore.updateSeason(itemId.value, originalSeasonNumber.value, editingSeasonData.value)
    toastStore.success('Saved', 'Season updated successfully')
    seasonEditDialog.value = false
    await loadData()
  } catch (e: any) {
    toastStore.error('Error', e.response?.data?.detail || 'Failed to update season')
  }
}

// Image handling
function triggerUpload(imageType: string) {
  uploadingImageType.value = imageType
  fileInput.value?.click()
}

async function handleFileSelect(event: Event) {
  const input = event.target as HTMLInputElement
  if (input.files?.[0] && uploadingImageType.value) {
    await uploadImage(uploadingImageType.value, input.files[0])
  }
  input.value = ''
}

async function handleDrop(event: DragEvent, imageType: string) {
  const file = event.dataTransfer?.files[0]
  if (file && file.type.startsWith('image/')) {
    await uploadImage(imageType, file)
  }
}

async function uploadImage(imageType: string, file: File) {
  const toast = toastStore.loading('Uploading...', 'Uploading image')
  const success = await libraryStore.uploadImage(itemId.value, imageType, file)
  if (success) {
    toastStore.update(toast, { type: 'success', title: 'Uploaded', message: 'Image uploaded successfully' })
    cacheKey.value = Date.now()
    images.value = await libraryStore.getImages(itemId.value)
  } else {
    toastStore.update(toast, { type: 'error', title: 'Error', message: 'Failed to upload image' })
  }
}

async function deleteImage(imageType: string) {
  const success = await libraryStore.deleteImage(itemId.value, imageType)
  if (success) {
    toastStore.success('Deleted', 'Image deleted')
    images.value = await libraryStore.getImages(itemId.value)
  }
}

// Season image handling
async function openSeasonImagesDialog(season: Season) {
  editingSeason.value = season
  seasonImages.value = await libraryStore.getSeasonImages(itemId.value, season.season_number)
  seasonImagesDialog.value = true
}

function triggerSeasonUpload(imageType: string) {
  uploadingSeasonImageType.value = imageType
  seasonFileInput.value?.click()
}

async function handleSeasonFileSelect(event: Event) {
  const input = event.target as HTMLInputElement
  if (input.files?.[0] && uploadingSeasonImageType.value && editingSeason.value) {
    await uploadSeasonImage(uploadingSeasonImageType.value, input.files[0])
  }
  input.value = ''
}

async function handleSeasonDrop(event: DragEvent, imageType: string) {
  const file = event.dataTransfer?.files[0]
  if (file && file.type.startsWith('image/')) {
    await uploadSeasonImage(imageType, file)
  }
}

async function uploadSeasonImage(imageType: string, file: File) {
  if (!editingSeason.value) return

  const toast = toastStore.loading('Uploading...', 'Uploading season image')
  const success = await libraryStore.uploadSeasonImage(itemId.value, editingSeason.value.season_number, imageType, file)
  if (success) {
    toastStore.update(toast, { type: 'success', title: 'Uploaded', message: 'Season image uploaded successfully' })
    cacheKey.value = Date.now()
    seasonImages.value = await libraryStore.getSeasonImages(itemId.value, editingSeason.value.season_number)
    // Refresh seasons list to show updated poster
    seasons.value = await libraryStore.getSeasons(itemId.value)
  } else {
    toastStore.update(toast, { type: 'error', title: 'Error', message: 'Failed to upload season image' })
  }
}

async function deleteSeasonImage(imageType: string) {
  if (!editingSeason.value) return

  const success = await libraryStore.deleteSeasonImage(itemId.value, editingSeason.value.season_number, imageType)
  if (success) {
    toastStore.success('Deleted', 'Season image deleted')
    seasonImages.value = await libraryStore.getSeasonImages(itemId.value, editingSeason.value.season_number)
    seasons.value = await libraryStore.getSeasons(itemId.value)
  }
}

// NFO handling
async function generateNfo() {
  const toast = toastStore.loading('Generating...', 'Creating NFO file')
  const success = await libraryStore.generateNfo(itemId.value)
  if (success) {
    const nfoData = await libraryStore.getNfo(itemId.value)
    nfoContent.value = nfoData.content
    toastStore.update(toast, { type: 'success', title: 'Generated', message: 'NFO file generated' })
  } else {
    toastStore.update(toast, { type: 'error', title: 'Error', message: 'Failed to generate NFO' })
  }
}

async function saveNfo() {
  const success = await libraryStore.updateNfo(itemId.value, nfoContent.value)
  if (success) {
    toastStore.success('Saved', 'NFO file saved')
  } else {
    toastStore.error('Error', 'Failed to save NFO')
  }
}

watch(() => route.params.id, () => {
  if (route.params.id) loadData()
})

onMounted(() => {
  loadData()
})
</script>

<style scoped>
.item-view {
  min-height: 100vh;
}

/* ===== Hero Section ===== */
.hero-section {
  margin: -73px -32px 0;
  padding-top: 73px;
}

.hero-backdrop {
  position: relative;
  min-height: 450px;
  background-size: cover;
  background-position: center top;
}

.hero-gradient {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(180deg, rgba(10, 10, 20, 0.4) 0%, rgba(10, 10, 20, 0.7) 60%, #0a0a14 100%),
    linear-gradient(90deg, rgba(10, 10, 20, 0.8) 0%, transparent 60%);
}

.hero-content {
  position: relative;
  z-index: 1;
  display: flex;
  gap: 40px;
  padding: 60px 48px;
  align-items: flex-end;
}

.hero-poster {
  width: 200px;
  flex-shrink: 0;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);
}

.hero-poster img {
  width: 100%;
  display: block;
}

.hero-info {
  flex: 1;
  padding-bottom: 20px;
}

.type-badge {
  display: inline-block;
  padding: 4px 12px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  margin-bottom: 16px;
}

.badge-movie {
  background: linear-gradient(135deg, rgba(156, 39, 176, 0.9) 0%, rgba(123, 31, 162, 0.9) 100%);
  color: white;
}

.badge-tv {
  background: linear-gradient(135deg, rgba(0, 188, 212, 0.9) 0%, rgba(0, 151, 167, 0.9) 100%);
  color: white;
}

.hero-title {
  font-size: 2.5rem;
  font-weight: 700;
  color: #fff;
  margin: 0 0 12px;
}

.hero-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  color: rgba(255, 255, 255, 0.7);
  font-size: 0.9rem;
  margin-bottom: 16px;
}

.pending-indicator {
  display: flex;
  align-items: center;
  gap: 4px;
  color: #ffb800;
}

.hero-description {
  color: rgba(255, 255, 255, 0.8);
  font-size: 1rem;
  line-height: 1.6;
  margin-bottom: 24px;
  max-width: 600px;
}

.hero-actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

/* ===== Content Section ===== */
.content-section {
  padding: 32px;
}

.tabs-container {
  display: flex;
  gap: 8px;
  margin-bottom: 24px;
  overflow-x: auto;
  padding-bottom: 8px;
}

.tab-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 20px;
  border-radius: 24px;
  border: 1px solid rgba(0, 240, 255, 0.2);
  background: transparent;
  color: rgba(224, 224, 240, 0.7);
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
  white-space: nowrap;
}

.tab-btn:hover {
  background: rgba(0, 240, 255, 0.08);
  color: #00f0ff;
}

.tab-btn.active {
  background: linear-gradient(135deg, rgba(0, 240, 255, 0.15) 0%, rgba(255, 0, 255, 0.1) 100%);
  border-color: rgba(0, 240, 255, 0.4);
  color: #00f0ff;
}

.tab-content {
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

/* ===== Overview Tab ===== */
.overview-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 20px;
}

.info-card {
  padding: 24px;
  border-radius: 16px;
}

.info-card.full-width {
  grid-column: 1 / -1;
}

.card-title {
  display: flex;
  align-items: center;
  font-size: 1rem;
  font-weight: 600;
  color: #e0e0f0;
  margin-bottom: 16px;
}

.patterns-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.pattern-item {
  padding: 8px 12px;
  background: rgba(0, 240, 255, 0.1);
  border-radius: 8px;
  font-size: 0.8rem;
  color: #00f0ff;
  word-break: break-all;
}

.settings-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
}

.setting-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.setting-label {
  color: rgba(224, 224, 240, 0.6);
  font-size: 0.875rem;
}

.setting-value {
  color: #00f0ff;
  font-weight: 600;
}

.path-display {
  display: block;
  padding: 12px 16px;
  background: rgba(0, 0, 0, 0.3);
  border-radius: 8px;
  font-size: 0.875rem;
  color: #00f0ff;
  word-break: break-all;
}

/* ===== Seasons Tab ===== */
.season-section {
  margin-bottom: 16px;
}

.season-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  background: rgba(18, 18, 31, 0.7);
  border: 1px solid rgba(0, 240, 255, 0.1);
  border-radius: 12px;
  transition: all 0.2s ease;
}

.season-header:hover {
  border-color: rgba(0, 240, 255, 0.3);
  background: rgba(0, 240, 255, 0.05);
}

.season-info {
  display: flex;
  align-items: center;
  gap: 16px;
  cursor: pointer;
  flex: 1;
}

.season-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.icon-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: rgba(224, 224, 240, 0.7);
  cursor: pointer;
  transition: all 0.2s ease;
}

.icon-btn:hover {
  background: rgba(0, 240, 255, 0.1);
  color: #00f0ff;
}

.season-name {
  color: rgba(224, 224, 240, 0.7);
  font-size: 0.875rem;
  margin: 2px 0 0;
}

.season-dialog-name {
  font-size: 0.9rem;
  font-weight: normal;
  color: rgba(224, 224, 240, 0.6);
  margin-left: 8px;
}

.season-images-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 24px;
}

.season-poster {
  width: 60px;
  height: 90px;
  border-radius: 8px;
  overflow: hidden;
}

.season-poster img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.season-poster-placeholder {
  width: 60px;
  height: 90px;
  border-radius: 8px;
  background: rgba(0, 240, 255, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
  color: rgba(224, 224, 240, 0.4);
}

.season-title {
  font-size: 1.1rem;
  font-weight: 600;
  color: #e0e0f0;
  margin: 0;
}

.season-meta {
  color: rgba(224, 224, 240, 0.5);
  font-size: 0.875rem;
  margin: 4px 0 0;
}

.season-episodes {
  padding: 16px 0 0 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.episode-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 12px 16px;
  border-radius: 12px;
}

.episode-thumbnail {
  position: relative;
  width: 160px;
  height: 90px;
  border-radius: 8px;
  overflow: hidden;
  flex-shrink: 0;
  background: rgba(0, 0, 0, 0.3);
}

.episode-thumbnail img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.thumbnail-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: rgba(224, 224, 240, 0.3);
}

.episode-number {
  position: absolute;
  top: 8px;
  left: 8px;
  padding: 2px 8px;
  background: rgba(0, 0, 0, 0.8);
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
  color: #00f0ff;
}

.episode-info {
  flex: 1;
  min-width: 0;
}

.episode-title {
  font-size: 0.95rem;
  font-weight: 500;
  color: #e0e0f0;
  margin: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.episode-meta {
  color: rgba(224, 224, 240, 0.5);
  font-size: 0.8rem;
  margin: 4px 0 0;
}

/* ===== Files Tab ===== */
.files-filter {
  display: flex;
  gap: 8px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}

.filter-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  border-radius: 20px;
  border: 1px solid rgba(0, 240, 255, 0.2);
  background: transparent;
  color: rgba(224, 224, 240, 0.7);
  font-size: 0.85rem;
  cursor: pointer;
  transition: all 0.2s ease;
}

.filter-btn:hover {
  background: rgba(0, 240, 255, 0.08);
  color: #00f0ff;
}

.filter-btn.active {
  background: rgba(0, 240, 255, 0.15);
  border-color: rgba(0, 240, 255, 0.4);
  color: #00f0ff;
}

.files-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 16px;
}

.file-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 12px 16px;
  border-radius: 12px;
  position: relative;
}

.file-card.file-missing {
  opacity: 0.6;
  border: 1px dashed rgba(255, 184, 0, 0.5);
}

.file-card.file-conflict {
  border: 1px solid rgba(255, 184, 0, 0.4);
}

.file-title.conflict-name {
  color: #ffb800;
}

.file-missing-overlay {
  position: absolute;
  inset: 0;
  background: rgba(10, 10, 20, 0.85);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10;
  border-radius: 12px;
}

.missing-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  text-align: center;
}

.missing-text {
  color: #ffb800;
  font-size: 0.9rem;
  font-weight: 500;
}

.btn-remove-file {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 6px;
  border: 1px solid rgba(255, 71, 87, 0.5);
  background: rgba(255, 71, 87, 0.1);
  color: #ff4757;
  font-size: 0.8rem;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-remove-file:hover {
  background: rgba(255, 71, 87, 0.2);
  border-color: rgba(255, 71, 87, 0.7);
}

.btn-remove-file.small {
  padding: 6px 8px;
}

/* Not actually processed overlay */
.file-card.file-not-processed {
  opacity: 0.7;
  border: 1px dashed rgba(0, 188, 212, 0.5);
}

.file-not-processed-overlay {
  position: absolute;
  inset: 0;
  background: rgba(10, 10, 20, 0.9);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10;
  border-radius: 12px;
}

.not-processed-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  text-align: center;
}

.not-processed-text {
  color: #00bcd4;
  font-size: 0.9rem;
  font-weight: 500;
}

.not-processed-actions {
  display: flex;
  gap: 8px;
  margin-top: 4px;
}

.btn-reset-pending {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 6px;
  border: 1px solid rgba(0, 240, 255, 0.5);
  background: rgba(0, 240, 255, 0.1);
  color: #00f0ff;
  font-size: 0.8rem;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-reset-pending:hover {
  background: rgba(0, 240, 255, 0.2);
  border-color: rgba(0, 240, 255, 0.7);
}

.file-thumbnail {
  width: 120px;
  height: 68px;
  border-radius: 8px;
  overflow: hidden;
  flex-shrink: 0;
  background: rgba(0, 0, 0, 0.3);
}

.file-thumbnail img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.file-info {
  flex: 1;
  min-width: 0;
}

.file-title {
  font-size: 0.9rem;
  font-weight: 500;
  color: #e0e0f0;
  margin: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.file-meta {
  color: rgba(224, 224, 240, 0.5);
  font-size: 0.8rem;
  margin: 4px 0 0;
}

.badge-status {
  padding: 4px 10px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
}

.badge-processed {
  background: rgba(0, 255, 136, 0.15);
  color: #00ff88;
}

.badge-pending {
  background: rgba(255, 184, 0, 0.15);
  color: #ffb800;
}

.badge-matched {
  background: rgba(0, 240, 255, 0.15);
  color: #00f0ff;
}

.badge-rejected {
  background: rgba(255, 71, 87, 0.15);
  color: #ff4757;
}

.file-actions-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.icon-btn.warning {
  color: #ffb800;
}

.icon-btn.warning:hover {
  background: rgba(255, 184, 0, 0.15);
  color: #ffc107;
}

/* ===== Images Tab ===== */
.images-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 24px;
}

.image-upload-card {
  padding: 20px;
  border-radius: 16px;
}

.image-label {
  font-size: 1rem;
  font-weight: 600;
  color: #e0e0f0;
  margin-bottom: 12px;
}

.image-preview {
  aspect-ratio: 2/3;
  border-radius: 12px;
  overflow: hidden;
  cursor: pointer;
  border: 2px dashed rgba(0, 240, 255, 0.3);
  transition: all 0.2s ease;
}

.image-preview.backdrop-preview {
  aspect-ratio: 16/9;
}

.image-preview:hover {
  border-color: rgba(0, 240, 255, 0.6);
  background: rgba(0, 240, 255, 0.05);
}

.image-preview.has-image {
  border-style: solid;
  border-color: transparent;
}

.image-preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.upload-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: rgba(224, 224, 240, 0.4);
  font-size: 0.875rem;
}

.image-actions {
  margin-top: 12px;
  text-align: center;
}

/* ===== NFO Tab ===== */
.nfo-section {
  padding: 24px;
  border-radius: 16px;
}

.nfo-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.nfo-actions {
  display: flex;
  gap: 8px;
}

.nfo-editor :deep(textarea) {
  font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', 'Consolas', monospace !important;
  font-size: 12px !important;
  line-height: 1.5 !important;
}

/* ===== Empty / Loading States ===== */
.empty-message {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px;
  color: rgba(224, 224, 240, 0.5);
  text-align: center;
}

.loading-state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 60vh;
}

/* ===== Dialog ===== */
.dialog-title {
  font-size: 1.25rem;
  font-weight: 600;
  padding: 20px 24px !important;
  border-bottom: 1px solid rgba(0, 240, 255, 0.1);
}

.dialog-actions {
  padding: 16px 24px !important;
  border-top: 1px solid rgba(0, 240, 255, 0.1);
}

/* ===== Responsive ===== */
@media (max-width: 960px) {
  .hero-section {
    margin: -73px -16px 0;
  }

  .hero-content {
    flex-direction: column;
    align-items: flex-start;
    padding: 40px 24px;
  }

  .hero-poster {
    width: 140px;
  }

  .hero-title {
    font-size: 1.75rem;
  }

  .content-section {
    padding: 16px;
  }

  .overview-grid {
    grid-template-columns: 1fr;
  }

  .files-grid {
    grid-template-columns: 1fr;
  }
}
</style>
