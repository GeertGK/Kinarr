<template>
  <div class="library-view">
    <!-- Header -->
    <header class="library-header">
      <div class="header-tabs">
        <button
          class="tab-btn"
          :class="{ active: activeTab === 'all' }"
          @click="activeTab = 'all'"
        >
          All
          <span class="tab-count">{{ libraryStore.items.length }}</span>
        </button>
        <button
          class="tab-btn"
          :class="{ active: activeTab === 'movies' }"
          @click="activeTab = 'movies'"
        >
          <v-icon start size="18">mdi-movie</v-icon>
          Movies
          <span class="tab-count">{{ movieCount }}</span>
        </button>
        <button
          class="tab-btn"
          :class="{ active: activeTab === 'tv_shows' }"
          @click="activeTab = 'tv_shows'"
        >
          <v-icon start size="18">mdi-television</v-icon>
          TV Shows
          <span class="tab-count">{{ tvShowCount }}</span>
        </button>
      </div>

      <div class="header-actions">
        <button
          v-if="filteredItems.length > 0"
          class="btn-select-mode"
          :class="{ active: selectMode }"
          @click="toggleSelectMode"
        >
          <v-icon start size="18">{{ selectMode ? 'mdi-close' : 'mdi-checkbox-multiple-marked' }}</v-icon>
          {{ selectMode ? 'Cancel' : 'Select' }}
        </button>
        <button class="btn-neon" @click="openCreateDialog">
          <v-icon start>mdi-plus</v-icon>
          Add New
        </button>
      </div>
    </header>

    <!-- Bulk Actions Bar -->
    <Transition name="slide-down">
      <div v-if="selectedIds.length > 0" class="bulk-actions glass">
        <div class="bulk-left">
          <v-checkbox
            v-model="selectAll"
            :indeterminate="selectedIds.length > 0 && selectedIds.length < filteredItems.length"
            hide-details
            density="compact"
            @change="toggleSelectAll"
          />
          <span class="bulk-count">{{ selectedIds.length }} selected</span>
        </div>
        <div class="bulk-buttons">
          <button class="bulk-btn danger" @click="confirmBulkDelete">
            <v-icon size="18">mdi-delete</v-icon>
            Delete Selected
          </button>
          <button class="bulk-btn ghost" @click="clearSelection">
            Clear
          </button>
        </div>
      </div>
    </Transition>

    <!-- Content Grid -->
    <div v-if="filteredItems.length > 0" class="library-grid" :class="{ 'select-mode': selectMode }">
      <div
        v-for="item in filteredItems"
        :key="item.id"
        class="poster-wrapper"
        :class="{ selected: selectedIds.includes(item.id) }"
      >
        <div v-if="selectMode" class="select-overlay" @click="toggleSelect(item.id)">
          <v-checkbox
            :model-value="selectedIds.includes(item.id)"
            hide-details
            density="compact"
            @click.stop="toggleSelect(item.id)"
          />
        </div>
        <PosterCard
          :item="item"
          @click="selectMode ? toggleSelect(item.id) : $router.push(`/library/${item.id}`)"
        />
      </div>
    </div>

    <!-- Empty State -->
    <div v-else class="empty-state">
      <div class="empty-content">
        <v-icon size="80" color="primary" class="mb-4">
          {{ activeTab === 'movies' ? 'mdi-movie' : activeTab === 'tv_shows' ? 'mdi-television' : 'mdi-movie-open' }}
        </v-icon>
        <h2>No {{ activeTab === 'movies' ? 'Movies' : activeTab === 'tv_shows' ? 'TV Shows' : 'Items' }} Yet</h2>
        <p>Add your first {{ activeTab === 'movies' ? 'movie' : activeTab === 'tv_shows' ? 'TV show' : 'item' }} to get started.</p>
        <button class="btn-neon mt-4" @click="openCreateDialogWithType(activeTab === 'movies' ? 'movie' : 'tv_show')">
          <v-icon start>mdi-plus</v-icon>
          Add {{ activeTab === 'movies' ? 'Movie' : activeTab === 'tv_shows' ? 'TV Show' : 'Item' }}
        </button>
      </div>
    </div>

    <!-- Create/Edit Dialog -->
    <v-dialog v-model="dialog" max-width="700" class="create-dialog">
      <v-card class="glass">
        <v-card-title class="dialog-title">
          <v-icon start>{{ editingItem ? 'mdi-pencil' : 'mdi-plus-circle' }}</v-icon>
          {{ editingItem ? $t('library.edit') : $t('library.create') }}
        </v-card-title>
        <v-card-text>
          <v-form ref="form" v-model="formValid">
            <v-row>
              <v-col cols="12" md="8">
                <v-text-field
                  v-model="formData.name"
                  :label="$t('library.name')"
                  :rules="[v => !!v || 'Name is required']"
                  required
                  prepend-inner-icon="mdi-format-title"
                />
              </v-col>
              <v-col cols="12" md="4">
                <v-text-field
                  v-model.number="formData.year"
                  :label="$t('library.year')"
                  type="number"
                  :rules="[v => !v || (v >= 1900 && v <= 2100) || 'Invalid year']"
                  prepend-inner-icon="mdi-calendar"
                />
              </v-col>
            </v-row>

            <v-select
              v-model="formData.item_type"
              :label="$t('library.type')"
              :items="itemTypes"
              :disabled="!!editingItem"
              prepend-inner-icon="mdi-shape"
            />

            <v-textarea
              v-model="formData.description"
              :label="$t('library.description')"
              rows="2"
              prepend-inner-icon="mdi-text"
            />

            <v-divider class="my-4" />

            <div class="section-label">
              <v-icon start size="18">mdi-regex</v-icon>
              {{ $t('library.regexPatterns') }}
            </div>
            <p class="text-body-2 text-grey mb-3">{{ $t('library.regexHelp') }}</p>

            <v-combobox
              v-model="formData.regex_patterns"
              :label="$t('library.patterns')"
              multiple
              chips
              closable-chips
              hint="Press enter to add each pattern"
              persistent-hint
              prepend-inner-icon="mdi-code-tags"
            />

            <v-divider class="my-4" />

            <div class="section-label">
              <v-icon start size="18">mdi-cog</v-icon>
              {{ $t('library.processingSettings') }}
            </div>

            <v-row class="mt-2">
              <v-col cols="12" md="6">
                <v-switch
                  v-model="formData.auto_process"
                  :label="$t('library.autoProcess')"
                  color="primary"
                  hide-details
                />
              </v-col>
              <v-col cols="12" md="6">
                <v-slider
                  v-model="formData.confidence_threshold"
                  :label="$t('library.confidenceThreshold')"
                  min="0"
                  max="1"
                  step="0.05"
                  thumb-label
                  color="primary"
                />
              </v-col>
            </v-row>

            <v-divider class="my-4" />

            <div class="section-label">
              <v-icon start size="18">mdi-file-export</v-icon>
              {{ $t('library.outputSettings') }}
            </div>

            <v-row class="mt-2">
              <v-col cols="12" md="6">
                <v-switch
                  v-model="formData.generate_screenshots"
                  :label="$t('library.generateScreenshots')"
                  color="primary"
                  hide-details
                />
              </v-col>
              <v-col cols="12" md="6">
                <v-switch
                  v-model="formData.generate_nfo"
                  :label="$t('library.generateNfo')"
                  color="primary"
                  hide-details
                />
              </v-col>
            </v-row>
          </v-form>
        </v-card-text>
        <v-card-actions class="dialog-actions">
          <v-spacer />
          <v-btn variant="text" @click="dialog = false">{{ $t('common.cancel') }}</v-btn>
          <button class="btn-neon" :disabled="!formValid" @click="saveItem">
            {{ $t('common.save') }}
          </button>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Delete Confirmation -->
    <v-dialog v-model="deleteDialog" max-width="400">
      <v-card class="glass">
        <v-card-title class="d-flex align-center">
          <v-icon start color="error">mdi-alert-circle</v-icon>
          {{ $t('library.delete') }}
        </v-card-title>
        <v-card-text>
          {{ $t('library.confirmDelete', { name: deletingItem?.name }) }}
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="deleteDialog = false">{{ $t('common.cancel') }}</v-btn>
          <v-btn color="error" @click="deleteItem">{{ $t('common.delete') }}</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Bulk Delete Confirmation -->
    <v-dialog v-model="bulkDeleteDialog" max-width="500">
      <v-card class="glass">
        <v-card-title class="d-flex align-center">
          <v-icon start color="error">mdi-alert-circle</v-icon>
          Delete {{ selectedIds.length }} Items
        </v-card-title>
        <v-card-text>
          <p class="mb-4">Are you sure you want to delete {{ selectedIds.length }} selected items?</p>
          <v-checkbox
            v-model="bulkDeleteFilesOption"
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
            v-if="bulkDeleteFilesOption"
            type="warning"
            density="compact"
            class="mt-3"
          >
            This will permanently delete all folders and files for the selected items!
          </v-alert>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="bulkDeleteDialog = false">{{ $t('common.cancel') }}</v-btn>
          <v-btn color="error" :loading="bulkDeleting" @click="executeBulkDelete">
            Delete {{ selectedIds.length }} Items
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useLibraryStore, type LibraryItem, type LibraryItemCreate } from '@/stores/library'
import { useToastStore } from '@/stores/toast'
import PosterCard from '@/components/PosterCard.vue'

const { t } = useI18n()
const libraryStore = useLibraryStore()
const toastStore = useToastStore()

const activeTab = ref<string>('all')
const dialog = ref(false)
const deleteDialog = ref(false)
const formValid = ref(false)
const editingItem = ref<LibraryItem | null>(null)
const deletingItem = ref<LibraryItem | null>(null)

// Selection/bulk delete
const selectMode = ref(false)
const selectedIds = ref<number[]>([])
const bulkDeleteDialog = ref(false)
const bulkDeleteFilesOption = ref(false)
const bulkDeleting = ref(false)

const formData = ref<LibraryItemCreate>({
  name: '',
  item_type: 'movie',
  regex_patterns: [],
  year: undefined,
  description: '',
  auto_process: true,
  confidence_threshold: 0.6,
  generate_screenshots: true,
  generate_nfo: true,
})

const itemTypes = computed(() => [
  { title: t('library.typeMovie'), value: 'movie' },
  { title: t('library.typeTvShow'), value: 'tv_show' },
])

const movies = computed(() => libraryStore.items.filter(i => i.item_type === 'movie'))
const tvShows = computed(() => libraryStore.items.filter(i => i.item_type === 'tv_show'))
const movieCount = computed(() => movies.value.length)
const tvShowCount = computed(() => tvShows.value.length)

const filteredItems = computed(() => {
  if (activeTab.value === 'movies') return movies.value
  if (activeTab.value === 'tv_shows') return tvShows.value
  return libraryStore.items
})

const selectAll = computed({
  get: () => selectedIds.value.length === filteredItems.value.length && filteredItems.value.length > 0,
  set: (val: boolean) => {
    if (val) {
      selectedIds.value = filteredItems.value.map(item => item.id)
    } else {
      selectedIds.value = []
    }
  }
})

function openCreateDialog() {
  editingItem.value = null
  formData.value = {
    name: '',
    item_type: activeTab.value === 'tv_shows' ? 'tv_show' : 'movie',
    regex_patterns: [],
    year: undefined,
    description: '',
    auto_process: true,
    confidence_threshold: 0.6,
    generate_screenshots: true,
    generate_nfo: true,
  }
  dialog.value = true
}

function openCreateDialogWithType(type: 'movie' | 'tv_show') {
  openCreateDialog()
  formData.value.item_type = type
}

function openEditDialog(item: LibraryItem) {
  editingItem.value = item
  formData.value = {
    name: item.name,
    item_type: item.item_type,
    regex_patterns: item.regex_patterns || [],
    year: item.year || undefined,
    description: item.description || '',
    auto_process: item.auto_process,
    confidence_threshold: item.confidence_threshold,
    generate_screenshots: item.generate_screenshots,
    generate_nfo: item.generate_nfo,
  }
  dialog.value = true
}

async function saveItem() {
  if (editingItem.value) {
    await libraryStore.update(editingItem.value.id, formData.value)
  } else {
    await libraryStore.create(formData.value)
  }
  dialog.value = false
}

function confirmDelete(item: LibraryItem) {
  deletingItem.value = item
  deleteDialog.value = true
}

async function deleteItem() {
  if (deletingItem.value) {
    await libraryStore.remove(deletingItem.value.id)
  }
  deleteDialog.value = false
}

// Selection functions
function toggleSelectMode() {
  selectMode.value = !selectMode.value
  if (!selectMode.value) {
    selectedIds.value = []
  }
}

function toggleSelect(id: number) {
  const index = selectedIds.value.indexOf(id)
  if (index === -1) {
    selectedIds.value.push(id)
  } else {
    selectedIds.value.splice(index, 1)
  }
}

function toggleSelectAll() {
  if (selectAll.value) {
    selectedIds.value = []
  } else {
    selectedIds.value = filteredItems.value.map(item => item.id)
  }
}

function clearSelection() {
  selectedIds.value = []
  selectMode.value = false
}

function confirmBulkDelete() {
  bulkDeleteFilesOption.value = false
  bulkDeleteDialog.value = true
}

async function executeBulkDelete() {
  bulkDeleting.value = true
  try {
    const result = await libraryStore.bulkRemove(selectedIds.value, bulkDeleteFilesOption.value)
    if (result.deleted > 0) {
      toastStore.success(`Deleted ${result.deleted} items`)
    }
    if (result.errors.length > 0) {
      toastStore.error(`${result.errors.length} items could not be deleted`)
    }
    bulkDeleteDialog.value = false
    clearSelection()
  } catch (e: any) {
    toastStore.error(e.message || 'Failed to delete items')
  } finally {
    bulkDeleting.value = false
  }
}

onMounted(() => {
  libraryStore.fetch()
})
</script>

<style scoped>
.library-view {
  padding: 32px;
}

/* ===== Header ===== */
.library-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 32px;
}

.header-tabs {
  display: flex;
  gap: 8px;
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
}

.tab-btn:hover {
  background: rgba(0, 240, 255, 0.08);
  border-color: rgba(0, 240, 255, 0.3);
  color: #00f0ff;
}

.tab-btn.active {
  background: linear-gradient(135deg, rgba(0, 240, 255, 0.15) 0%, rgba(255, 0, 255, 0.1) 100%);
  border-color: rgba(0, 240, 255, 0.4);
  color: #00f0ff;
}

.tab-count {
  padding: 2px 8px;
  border-radius: 10px;
  background: rgba(0, 240, 255, 0.2);
  font-size: 0.75rem;
  font-weight: 600;
}

/* ===== Library Grid ===== */
.library-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 24px;
}

/* ===== Empty State ===== */
.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 50vh;
}

.empty-content {
  text-align: center;
  max-width: 400px;
}

.empty-content h2 {
  font-size: 1.5rem;
  color: #e0e0f0;
  margin-bottom: 8px;
}

.empty-content p {
  color: rgba(224, 224, 240, 0.6);
}

/* ===== Dialog ===== */
.dialog-title {
  font-size: 1.25rem;
  font-weight: 600;
  padding: 20px 24px !important;
  border-bottom: 1px solid rgba(0, 240, 255, 0.1);
}

.section-label {
  display: flex;
  align-items: center;
  font-size: 0.875rem;
  font-weight: 600;
  color: #e0e0f0;
  margin-bottom: 8px;
}

.dialog-actions {
  padding: 16px 24px !important;
  border-top: 1px solid rgba(0, 240, 255, 0.1);
}

/* ===== Responsive ===== */
@media (max-width: 960px) {
  .library-view {
    padding: 16px;
  }

  .library-header {
    flex-direction: column;
    gap: 16px;
    align-items: flex-start;
  }

  .header-tabs {
    width: 100%;
    overflow-x: auto;
    padding-bottom: 8px;
  }

  .tab-btn {
    white-space: nowrap;
  }
}

@media (max-width: 600px) {
  .library-grid {
    grid-template-columns: repeat(2, 1fr);
    gap: 16px;
  }
}

/* ===== Header Actions ===== */
.header-actions {
  display: flex;
  gap: 12px;
}

.btn-select-mode {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 20px;
  border-radius: 8px;
  border: 1px solid rgba(0, 240, 255, 0.3);
  background: transparent;
  color: rgba(224, 224, 240, 0.8);
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-select-mode:hover {
  background: rgba(0, 240, 255, 0.1);
  border-color: rgba(0, 240, 255, 0.5);
  color: #00f0ff;
}

.btn-select-mode.active {
  background: rgba(255, 71, 87, 0.1);
  border-color: rgba(255, 71, 87, 0.5);
  color: #ff4757;
}

/* ===== Bulk Actions Bar ===== */
.bulk-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 20px;
  margin-bottom: 24px;
  border-radius: 12px;
}

.bulk-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.bulk-count {
  font-weight: 500;
  color: #e0e0f0;
}

.bulk-buttons {
  display: flex;
  gap: 12px;
}

.bulk-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  border-radius: 8px;
  border: none;
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.bulk-btn.danger {
  background: rgba(255, 71, 87, 0.2);
  color: #ff4757;
  border: 1px solid rgba(255, 71, 87, 0.3);
}

.bulk-btn.danger:hover {
  background: rgba(255, 71, 87, 0.3);
  border-color: rgba(255, 71, 87, 0.5);
}

.bulk-btn.ghost {
  background: transparent;
  color: rgba(224, 224, 240, 0.7);
  border: 1px solid rgba(224, 224, 240, 0.2);
}

.bulk-btn.ghost:hover {
  background: rgba(224, 224, 240, 0.1);
  border-color: rgba(224, 224, 240, 0.3);
}

/* Slide down transition */
.slide-down-enter-active,
.slide-down-leave-active {
  transition: all 0.3s ease;
}

.slide-down-enter-from,
.slide-down-leave-to {
  opacity: 0;
  transform: translateY(-10px);
}

/* ===== Poster Wrapper in Select Mode ===== */
.poster-wrapper {
  position: relative;
}

.library-grid.select-mode .poster-wrapper {
  cursor: pointer;
}

.select-overlay {
  position: absolute;
  top: 8px;
  left: 8px;
  z-index: 10;
  background: rgba(10, 10, 20, 0.7);
  border-radius: 8px;
  padding: 4px;
}

.poster-wrapper.selected {
  outline: 3px solid #00f0ff;
  outline-offset: 2px;
  border-radius: 14px;
}

.poster-wrapper.selected::after {
  content: '';
  position: absolute;
  inset: 0;
  background: rgba(0, 240, 255, 0.1);
  border-radius: 12px;
  pointer-events: none;
}

/* ===== Delete Files Label ===== */
.delete-files-label {
  display: flex;
  align-items: center;
  color: rgba(224, 224, 240, 0.8);
}
</style>
