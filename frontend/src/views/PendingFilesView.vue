<template>
  <div class="pending-view">
    <!-- Header -->
    <header class="page-header">
      <div class="header-content">
        <h1 class="page-title">
          <v-icon class="mr-3" size="32">mdi-file-clock</v-icon>
          {{ $t('pending.title') }}
        </h1>
      </div>
      <div class="header-actions">
        <div class="view-toggle">
          <button
            class="toggle-btn"
            :class="{ active: viewMode === 'grouped' }"
            @click="viewMode = 'grouped'"
          >
            <v-icon size="18">mdi-file-tree</v-icon>
            {{ $t('pending.grouped') }}
          </button>
          <button
            class="toggle-btn"
            :class="{ active: viewMode === 'list' }"
            @click="viewMode = 'list'"
          >
            <v-icon size="18">mdi-format-list-bulleted</v-icon>
            {{ $t('pending.list') }}
          </button>
        </div>
        <button
          class="rescan-btn"
          @click="rescanAllPending"
          :disabled="rescanning || files.length === 0"
        >
          <v-icon size="16" :class="{ spinning: rescanning }">mdi-refresh</v-icon>
          {{ $t('pending.rescan') }}
        </button>
        <span v-if="pendingCount > 0" class="pending-badge">
          {{ pendingCount }} {{ $t('pending.pending') }}
        </span>
        <span v-if="rejectedCount > 0" class="rejected-badge">
          {{ rejectedCount }} {{ $t('pending.rejected') }}
        </span>
      </div>
    </header>

    <!-- Bulk Actions Bar -->
    <Transition name="slide-down">
      <div v-if="selectedIds.length > 0" class="bulk-actions glass">
        <span class="bulk-count">{{ selectedIds.length }} {{ $t('pending.selected') }}</span>
        <div class="bulk-buttons">
          <button class="bulk-btn" @click="openAssignDialog">
            <v-icon size="18">mdi-folder-move</v-icon>
            {{ $t('pending.assignTo') }}
          </button>
          <button class="bulk-btn success" @click="openCreateTvShowDialog">
            <v-icon size="18">mdi-television-plus</v-icon>
            {{ $t('pending.createTvShow') }}
          </button>
          <button class="bulk-btn info" @click="openCreateMovieDialog">
            <v-icon size="18">mdi-movie-plus</v-icon>
            {{ $t('pending.createMovie') }}
          </button>
          <button class="bulk-btn danger" @click="rejectSelected">
            <v-icon size="18">mdi-close</v-icon>
            {{ $t('pending.reject') }}
          </button>
          <button class="bulk-btn purple" @click="reanalyzeBatch" :disabled="batchReanalyzing">
            <v-icon size="18">mdi-robot</v-icon>
            {{ $t('pending.reanalyze') }}
          </button>
          <button class="bulk-btn ghost" @click="selectedIds = []">
            {{ $t('pending.clear') }}
          </button>
        </div>
      </div>
    </Transition>

    <!-- Grouped Tree View -->
    <template v-if="viewMode === 'grouped' && files.length > 0">
      <!-- Needs Review Alert -->
      <div v-if="ungroupedFiles.length > 0" class="alert-card warning">
        <v-icon class="alert-icon">mdi-alert</v-icon>
        <div class="alert-content">
          <strong>{{ $t('pending.needsReview') }}</strong>
          <span>{{ ungroupedFiles.length }} {{ $t('pending.filesNeedManualReview') }}</span>
        </div>
      </div>

      <!-- Grouped Shows -->
      <div v-for="group in groupedFiles" :key="group.showName" class="group-card glass">
        <div class="group-header">
          <label class="checkbox-wrapper">
            <input
              type="checkbox"
              :checked="isGroupSelected(group)"
              :indeterminate="isGroupPartiallySelected(group)"
              @change="toggleGroupSelect(group)"
            />
            <span class="checkbox-custom"></span>
          </label>
          <div class="group-icon" :class="group.type">
            <v-icon size="24">{{ group.type === 'movie' ? 'mdi-movie' : 'mdi-television' }}</v-icon>
          </div>
          <div class="group-info">
            <h3 class="group-name">{{ group.showName }}</h3>
            <div class="group-meta">
              <span v-if="group.libraryItemId" class="match-badge existing">
                <v-icon size="12">mdi-link</v-icon>
                {{ $t('pending.existingItem') }}
              </span>
              <span v-else-if="group.isAiSuggestion" class="ai-badge">
                <v-icon size="12">mdi-robot</v-icon>
                AI
              </span>
              <span class="file-count">{{ group.files.length }} {{ group.files.length === 1 ? 'file' : 'files' }}</span>
            </div>
          </div>
          <button
            v-if="group.libraryItemId"
            class="btn-neon small"
            @click="approveGroup(group)"
            :disabled="approving"
          >
            <v-icon size="16" :class="{ spinning: approving }">{{ approving ? 'mdi-loading' : 'mdi-check-all' }}</v-icon>
            {{ approving ? $t('pending.processing') : $t('pending.assignAndApprove') }}
          </button>
          <button
            v-else
            class="btn-neon small"
            @click="createFromGroup(group)"
            :disabled="creating"
          >
            <v-icon size="16">mdi-plus</v-icon>
            {{ $t('pending.createAndApprove') }}
          </button>
        </div>

        <!-- Seasons within show -->
        <div class="group-seasons">
          <div
            v-for="(season, seasonIndex) in group.seasons"
            :key="season.name || seasonIndex"
            class="season-block"
            :class="{ 'drop-target': isDropTarget(group, season) }"
            @dragover.prevent="onDragOver($event, group, season)"
            @dragleave="onDragLeave($event, group, season)"
            @drop="onDrop($event, group, season)"
          >
            <div class="season-header">
              <label class="checkbox-wrapper small">
                <input
                  type="checkbox"
                  :checked="isSeasonSelected(season)"
                  :indeterminate="isSeasonPartiallySelected(season)"
                  @change="toggleSeasonSelect(season)"
                />
                <span class="checkbox-custom"></span>
              </label>
              <v-icon size="16" class="season-icon">mdi-folder</v-icon>
              <span class="season-name">
                {{ season.name || `Season ${season.number || seasonIndex + 1}` }}
              </span>
              <input
                v-model.number="season.number"
                type="number"
                class="season-input"
                placeholder="S#"
                @click.stop
              />
              <span class="season-count">{{ season.files.length }} files</span>
            </div>

            <div class="file-list">
              <div
                v-for="(file, fileIndex) in season.files"
                :key="file.id"
                class="file-item"
                :class="{
                  'dragging': draggedFile?.id === file.id,
                  'drop-above': isDropAbove(file),
                  'drop-below': isDropBelow(file),
                  'rejected': file.status === 'rejected'
                }"
                draggable="true"
                @dragstart="onDragStart($event, file, group, season)"
                @dragend="onDragEnd"
                @dragover.prevent.stop="onFileDragOver($event, file, group, season, fileIndex)"
                @dragleave="onFileDragLeave(file)"
                @drop.prevent.stop="onFileDrop($event, file, group, season, fileIndex)"
              >
                <div class="drag-handle">
                  <v-icon size="14">mdi-drag-vertical</v-icon>
                </div>
                <label class="checkbox-wrapper small">
                  <input
                    type="checkbox"
                    :checked="selectedIds.includes(file.id)"
                    @change="toggleSelect(file.id)"
                  />
                  <span class="checkbox-custom"></span>
                </label>
                <div class="file-info">
                  <span class="file-name">{{ file.original_filename }}</span>
                  <div class="file-meta">
                    <span v-if="file.status === 'rejected'" class="status-badge rejected">
                      <v-icon size="10">mdi-close-circle</v-icon>
                      {{ $t('pending.rejectedStatus') }}
                    </span>
                    <span v-if="file.file_size === 0" class="status-badge empty">
                      <v-icon size="10">mdi-alert</v-icon>
                      {{ $t('pending.emptyFile') }}
                    </span>
                    <span class="file-size" :class="{ 'text-warning': file.file_size === 0 }">{{ formatFileSize(file.file_size) }}</span>
                    <div class="confidence-indicator">
                      <div class="confidence-bar" :style="{ width: (file.confidence * 100) + '%' }" :class="getConfidenceClass(file.confidence)"></div>
                    </div>
                    <span class="confidence-value">{{ (file.confidence * 100).toFixed(0) }}%</span>
                    <span class="episode-badge">
                      Ep {{ fileIndex + 1 }}
                    </span>
                  </div>
                </div>
                <div class="file-actions">
                  <button
                    v-if="file.status === 'processed'"
                    class="icon-btn warning"
                    @click="undoProcessing(file)"
                    :title="$t('pending.undoProcessing')"
                  >
                    <v-icon size="16">mdi-undo</v-icon>
                  </button>
                  <template v-else>
                    <button
                      v-if="file.file_size === 0"
                      class="icon-btn warning"
                      @click="rescanFile(file)"
                      :title="$t('pending.rescanFile')"
                    >
                      <v-icon size="16">mdi-refresh</v-icon>
                    </button>
                    <button class="icon-btn" @click="openEditDialog(file)" :title="$t('pending.edit')">
                      <v-icon size="16">mdi-pencil</v-icon>
                    </button>
                    <button
                      v-if="file.suggested_match?.gemini_suggestion?.reasoning"
                      class="icon-btn"
                      @click="showReasoning(file)"
                      :title="$t('pending.aiReasoning')"
                    >
                      <v-icon size="16">mdi-information</v-icon>
                    </button>
                    <button
                      v-if="file.status === 'rejected'"
                      class="icon-btn success"
                      @click="resetToPending(file)"
                      :title="$t('pending.resetToPending')"
                    >
                      <v-icon size="16">mdi-restore</v-icon>
                    </button>
                    <button v-else class="icon-btn danger" @click="quickReject(file)" :title="$t('pending.reject')">
                      <v-icon size="16">mdi-close</v-icon>
                    </button>
                  </template>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Ungrouped / Unmatched Files -->
      <div v-if="ungroupedFiles.length > 0" class="group-card glass unmatched">
        <div class="group-header">
          <label class="checkbox-wrapper">
            <input
              type="checkbox"
              :checked="isUngroupedSelected"
              :indeterminate="isUngroupedPartiallySelected"
              @change="toggleUngroupedSelect"
            />
            <span class="checkbox-custom"></span>
          </label>
          <div class="group-icon unmatched">
            <v-icon size="24">mdi-help-circle</v-icon>
          </div>
          <div class="group-info">
            <h3 class="group-name">{{ $t('pending.unmatched') }}</h3>
            <span class="needs-review-badge">{{ ungroupedFiles.length }} {{ $t('pending.needsReview') }}</span>
          </div>
        </div>

        <div class="file-list flat">
          <div v-for="file in ungroupedFiles" :key="file.id" class="file-item" :class="{ rejected: file.status === 'rejected', analyzing: reanalyzingIds.includes(file.id) }">
            <label class="checkbox-wrapper small">
              <input
                type="checkbox"
                :checked="selectedIds.includes(file.id)"
                @change="toggleSelect(file.id)"
                :disabled="reanalyzingIds.includes(file.id)"
              />
              <span class="checkbox-custom"></span>
            </label>
            <div class="file-info">
              <span class="file-name">{{ file.original_filename }}</span>
              <div class="file-meta-inline">
                <span v-if="reanalyzingIds.includes(file.id)" class="status-badge analyzing">
                  <v-icon size="10" class="spinning">mdi-loading</v-icon>
                  {{ $t('pending.analyzing') }}
                </span>
                <span v-else-if="file.status === 'rejected'" class="status-badge rejected">
                  <v-icon size="10">mdi-close-circle</v-icon>
                  {{ $t('pending.rejectedStatus') }}
                </span>
                <span v-if="file.file_size === 0" class="status-badge empty">
                  <v-icon size="10">mdi-alert</v-icon>
                  {{ $t('pending.emptyFile') }}
                </span>
                <span class="file-size" :class="{ 'text-warning': file.file_size === 0 }">{{ formatFileSize(file.file_size) }}</span>
              </div>
            </div>
            <div class="file-actions">
              <button
                v-if="file.status === 'processed'"
                class="icon-btn warning"
                @click="undoProcessing(file)"
                :title="$t('pending.undoProcessing')"
              >
                <v-icon size="16">mdi-undo</v-icon>
              </button>
              <template v-else>
                <button
                  v-if="file.file_size === 0 && !reanalyzingIds.includes(file.id)"
                  class="icon-btn warning"
                  @click="rescanFile(file)"
                  :title="$t('pending.rescanFile')"
                >
                  <v-icon size="16">mdi-refresh</v-icon>
                </button>
                <button
                  class="icon-btn purple"
                  @click="reanalyzeFile(file)"
                  :disabled="reanalyzingIds.includes(file.id)"
                  :title="reanalyzingIds.includes(file.id) ? $t('pending.analyzing') : $t('pending.reanalyze')"
                >
                  <v-icon size="16" :class="{ spinning: reanalyzingIds.includes(file.id) }">{{ reanalyzingIds.includes(file.id) ? 'mdi-loading' : 'mdi-robot' }}</v-icon>
                </button>
                <button class="icon-btn" @click="openEditDialog(file)" :disabled="reanalyzingIds.includes(file.id)" :title="$t('pending.edit')">
                  <v-icon size="16">mdi-pencil</v-icon>
                </button>
                <button
                  v-if="file.status === 'rejected'"
                  class="icon-btn success"
                  @click="resetToPending(file)"
                  :disabled="reanalyzingIds.includes(file.id)"
                  :title="$t('pending.resetToPending')"
                >
                  <v-icon size="16">mdi-restore</v-icon>
                </button>
                <button v-else class="icon-btn danger" @click="quickReject(file)" :disabled="reanalyzingIds.includes(file.id)" :title="$t('pending.reject')">
                  <v-icon size="16">mdi-close</v-icon>
                </button>
              </template>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- List View -->
    <template v-else-if="viewMode === 'list' && files.length > 0">
      <div class="list-card glass">
        <div class="list-table">
          <div class="table-header">
            <div class="th checkbox">
              <label class="checkbox-wrapper small">
                <input type="checkbox" v-model="selectAll" @change="toggleSelectAll" />
                <span class="checkbox-custom"></span>
              </label>
            </div>
            <div class="th filename">{{ $t('pending.filename') }}</div>
            <div class="th suggested">{{ $t('pending.suggested') }}</div>
            <div class="th confidence">{{ $t('pending.confidence') }}</div>
            <div class="th actions">{{ $t('pending.actions') }}</div>
          </div>
          <div class="table-body">
            <div v-for="file in files" :key="file.id" class="table-row" :class="{ rejected: file.status === 'rejected', analyzing: reanalyzingIds.includes(file.id) }">
              <div class="td checkbox">
                <label class="checkbox-wrapper small">
                  <input
                    type="checkbox"
                    :checked="selectedIds.includes(file.id)"
                    @change="toggleSelect(file.id)"
                    :disabled="reanalyzingIds.includes(file.id)"
                  />
                  <span class="checkbox-custom"></span>
                </label>
              </div>
              <div class="td filename">
                <span class="file-name">{{ file.original_filename }}</span>
                <div class="filename-meta">
                  <span v-if="reanalyzingIds.includes(file.id)" class="status-badge analyzing small">
                    <v-icon size="10" class="spinning">mdi-loading</v-icon>
                    {{ $t('pending.analyzing') }}
                  </span>
                  <span v-else-if="file.status === 'rejected'" class="status-badge rejected small">
                    <v-icon size="10">mdi-close-circle</v-icon>
                    {{ $t('pending.rejectedStatus') }}
                  </span>
                  <span class="file-size">{{ formatFileSize(file.file_size) }}</span>
                </div>
              </div>
              <div class="td suggested">
                <div v-if="reanalyzingIds.includes(file.id)" class="analyzing-text">
                  <v-icon size="14" class="spinning mr-1">mdi-loading</v-icon>
                  {{ $t('pending.analyzingAI') }}
                </div>
                <div v-else-if="file.suggested_match?.gemini_suggestion" class="suggestion-info">
                  <span class="ai-badge small">
                    <v-icon size="10">mdi-robot</v-icon>
                    AI
                  </span>
                  <strong>{{ file.suggested_match.gemini_suggestion.show_name }}</strong>
                  <span v-if="file.suggested_match.gemini_suggestion.season_name || file.suggested_match.gemini_suggestion.episode_number" class="suggestion-detail">
                    {{ file.suggested_match.gemini_suggestion.season_name }}
                    <span v-if="file.suggested_match.gemini_suggestion.episode_number">
                      - Ep {{ file.suggested_match.gemini_suggestion.episode_number }}
                    </span>
                  </span>
                </div>
                <div v-else-if="file.suggested_match?.library_item_name">
                  <strong>{{ file.suggested_match.library_item_name }}</strong>
                </div>
                <span v-else class="no-match">{{ $t('pending.noMatch') }}</span>
              </div>
              <div class="td confidence">
                <div class="confidence-bar-wrapper">
                  <div class="confidence-bar" :style="{ width: (file.confidence * 100) + '%' }" :class="getConfidenceClass(file.confidence)"></div>
                </div>
                <span class="confidence-text">{{ (file.confidence * 100).toFixed(0) }}%</span>
              </div>
              <div class="td actions">
                <button
                  v-if="file.status === 'processed'"
                  class="icon-btn warning"
                  @click="undoProcessing(file)"
                  :title="$t('pending.undoProcessing')"
                >
                  <v-icon size="16">mdi-undo</v-icon>
                </button>
                <template v-else>
                  <button class="icon-btn" @click="openEditDialog(file)" :disabled="reanalyzingIds.includes(file.id)">
                    <v-icon size="16">mdi-pencil</v-icon>
                  </button>
                  <button
                    class="icon-btn purple"
                    @click="reanalyzeFile(file)"
                    :disabled="reanalyzingIds.includes(file.id)"
                    :title="reanalyzingIds.includes(file.id) ? $t('pending.analyzing') : $t('pending.reanalyze')"
                  >
                    <v-icon size="16" :class="{ spinning: reanalyzingIds.includes(file.id) }">{{ reanalyzingIds.includes(file.id) ? 'mdi-loading' : 'mdi-robot' }}</v-icon>
                  </button>
                  <button
                    v-if="file.status === 'rejected'"
                    class="icon-btn success"
                    @click="resetToPending(file)"
                    :disabled="reanalyzingIds.includes(file.id)"
                    :title="$t('pending.resetToPending')"
                  >
                    <v-icon size="16">mdi-restore</v-icon>
                  </button>
                  <button v-else class="icon-btn danger" @click="quickReject(file)" :disabled="reanalyzingIds.includes(file.id)">
                    <v-icon size="16">mdi-close</v-icon>
                  </button>
                </template>
              </div>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- Empty State -->
    <div v-else class="empty-state glass">
      <div class="empty-icon success">
        <v-icon size="80">mdi-check-circle</v-icon>
      </div>
      <h2 class="empty-title">All Caught Up!</h2>
      <p class="empty-text">{{ $t('pending.noFiles') }}</p>
    </div>

    <!-- Edit File Dialog -->
    <v-dialog v-model="editDialog" max-width="600">
      <div class="dialog-card glass">
        <div class="dialog-header">
          <v-icon class="mr-2">mdi-pencil</v-icon>
          {{ $t('pending.editFile') }}
        </div>
        <div class="dialog-content" v-if="editingFile">
          <div class="file-preview">
            <v-icon size="20">mdi-file-video</v-icon>
            {{ editingFile.original_filename }}
          </div>

          <div class="form-group">
            <v-select
              v-model="editData.library_item_id"
              :items="libraryItems"
              item-title="name"
              item-value="id"
              :label="$t('pending.libraryItem')"
              clearable
              variant="outlined"
              class="neon-input"
            >
              <template #item="{ props, item }">
                <v-list-item v-bind="props">
                  <template #append>
                    <span class="type-chip" :class="item.raw.item_type">
                      {{ item.raw.item_type }}
                    </span>
                  </template>
                </v-list-item>
              </template>
            </v-select>
          </div>

          <!-- Season selection for TV Shows -->
          <div v-if="selectedEditLibraryItem?.item_type === 'tv_show'" class="form-group">
            <div class="season-select-row">
              <v-select
                v-model="editData.season_id"
                :items="editSeasonOptions"
                item-title="label"
                item-value="id"
                :label="$t('pending.season')"
                variant="outlined"
                class="neon-input flex-grow-1"
                @update:model-value="onSeasonSelected"
              />
            </div>

            <!-- New season fields (shown when "Create New Season" is selected) -->
            <div v-if="editData.season_id === 'new'" class="new-season-fields mt-3">
              <div class="form-row">
                <v-text-field
                  v-model.number="editData.new_season_number"
                  label="Season Number"
                  type="number"
                  min="1"
                  variant="outlined"
                  class="neon-input"
                  style="max-width: 140px;"
                />
                <v-text-field
                  v-model="editData.new_season_name"
                  label="Season Name (optional)"
                  variant="outlined"
                  class="neon-input"
                />
              </div>
            </div>
          </div>

          <!-- Episode number with validation -->
          <div v-if="selectedEditLibraryItem?.item_type === 'tv_show'" class="form-group">
            <v-text-field
              v-model.number="editData.episode_number"
              :label="$t('pending.episodeNumber')"
              type="number"
              min="1"
              variant="outlined"
              class="neon-input"
              :error="episodeExists"
              :error-messages="episodeExists ? `Episode ${editData.episode_number} already exists in this season` : ''"
              @update:model-value="checkEpisodeNumber"
            />
          </div>

          <!-- For movies or when no library item selected: show name fields for manual grouping -->
          <div v-if="!editData.library_item_id" class="form-group manual-fields">
            <p class="text-body-2 text-grey mb-3">Or set manually for grouping:</p>
            <div class="form-row">
              <v-text-field
                v-model="editData.show_name"
                :label="$t('pending.showName')"
                variant="outlined"
                class="neon-input"
              />
              <v-select
                v-model="editData.type"
                :items="[{ title: 'TV Show', value: 'tv_show' }, { title: 'Movie', value: 'movie' }]"
                :label="$t('pending.type')"
                variant="outlined"
                class="neon-input"
                style="max-width: 150px;"
              />
            </div>
            <div v-if="editData.type === 'tv_show'" class="form-row">
              <v-text-field
                v-model="editData.season_name"
                :label="$t('pending.seasonName')"
                variant="outlined"
                class="neon-input"
              />
              <v-text-field
                v-model.number="editData.episode_number"
                :label="$t('pending.episodeNumber')"
                type="number"
                variant="outlined"
                class="neon-input"
                style="max-width: 140px;"
              />
            </div>
          </div>
        </div>
        <div class="dialog-actions">
          <button class="btn-text" @click="editDialog = false" :disabled="processing">{{ $t('common.cancel') }}</button>
          <button
            v-if="!editData.library_item_id"
            class="btn-neon-outline"
            @click="saveEdit"
            :disabled="processing"
          >
            {{ $t('common.save') }}
          </button>
          <button
            v-else
            class="btn-neon"
            @click="saveAndProcess"
            :disabled="processing || episodeExists || !canProcess"
          >
            <v-icon v-if="processing" size="16" class="spinning mr-1">mdi-loading</v-icon>
            {{ processing ? 'Processing...' : 'Save & Process' }}
          </button>
        </div>
      </div>
    </v-dialog>

    <!-- Assign Dialog -->
    <v-dialog v-model="assignDialog" max-width="500">
      <div class="dialog-card glass">
        <div class="dialog-header">
          <v-icon class="mr-2">mdi-folder-move</v-icon>
          {{ $t('pending.assignToLibrary') }}
        </div>
        <div class="dialog-content">
          <v-select
            v-model="assignData.library_item_id"
            :items="libraryItems"
            item-title="name"
            item-value="id"
            :label="$t('pending.libraryItem')"
            variant="outlined"
            class="neon-input mb-4"
          >
            <template #item="{ props, item }">
              <v-list-item v-bind="props">
                <template #append>
                  <span class="type-chip" :class="item.raw.item_type">
                    {{ item.raw.item_type }}
                  </span>
                </template>
              </v-list-item>
            </template>
          </v-select>

          <v-select
            v-if="selectedLibraryItem?.item_type === 'tv_show' && selectedLibraryItem.seasons?.length > 0"
            v-model="assignData.season_id"
            :items="selectedLibraryItem.seasons"
            :item-title="s => `Season ${s.season_number}${s.name ? ' - ' + s.name : ''}`"
            item-value="id"
            :label="$t('pending.season')"
            variant="outlined"
            class="neon-input mb-4"
          />

          <div class="switch-row">
            <v-switch
              v-model="assignData.auto_episode_numbers"
              color="primary"
              hide-details
            />
            <span>{{ $t('pending.autoEpisodeNumbers') }}</span>
          </div>
        </div>
        <div class="dialog-actions">
          <button class="btn-text" @click="assignDialog = false" :disabled="assigning">{{ $t('common.cancel') }}</button>
          <button class="btn-neon" @click="assignToLibraryItem" :disabled="!assignData.library_item_id || assigning">
            <v-icon v-if="assigning" size="16" class="spinning mr-1">mdi-loading</v-icon>
            {{ assigning ? $t('pending.processing') : $t('pending.assign') }}
          </button>
        </div>
      </div>
    </v-dialog>

    <!-- Create Item Dialog -->
    <v-dialog v-model="createDialog" max-width="700">
      <div class="dialog-card glass">
        <div class="dialog-header">
          <v-icon class="mr-2">{{ createData.item_type === 'movie' ? 'mdi-movie' : 'mdi-television' }}</v-icon>
          {{ createData.item_type === 'movie' ? $t('pending.createMovie') : $t('pending.createTvShow') }}
        </div>
        <div class="dialog-content">
          <div class="form-row">
            <v-text-field
              v-model="createData.name"
              :label="$t('library.name')"
              :rules="[v => !!v || 'Required']"
              variant="outlined"
              class="neon-input"
            />
            <v-text-field
              v-model.number="createData.year"
              :label="$t('library.year')"
              type="number"
              variant="outlined"
              class="neon-input"
              style="max-width: 120px;"
            />
          </div>

          <!-- Seasons to create (TV Shows only) -->
          <div v-if="createData.item_type === 'tv_show' && createData.seasons.length > 0" class="seasons-section">
            <h4 class="section-title">
              <v-icon size="18" class="mr-2">mdi-folder-multiple</v-icon>
              Seasons to create ({{ createData.seasons.length }})
            </h4>
            <div v-for="(season, idx) in createData.seasons" :key="idx" class="season-edit-card">
              <input
                v-model.number="season.number"
                type="number"
                class="season-num-input"
                placeholder="#"
              />
              <input
                v-model="season.name"
                type="text"
                class="season-name-input"
                placeholder="Season Name (optional)"
              />
              <span class="season-file-count">{{ season.file_ids.length }} files</span>
            </div>
          </div>

          <v-text-field
            v-model="createData.regex_pattern"
            label="Regex Pattern"
            hint="Auto-generated if empty"
            persistent-hint
            variant="outlined"
            class="neon-input mt-4"
          />

          <v-combobox
            v-model="createData.tags"
            label="Tags"
            multiple
            chips
            closable-chips
            hint="Press enter to add each tag"
            persistent-hint
            variant="outlined"
            class="neon-input mt-4"
          />

          <div v-if="suggestedTags.length > 0" class="suggested-tags">
            <span class="suggested-label">AI suggested tags:</span>
            <button
              v-for="tag in suggestedTags"
              :key="tag"
              class="tag-btn"
              @click="addSuggestedTag(tag)"
            >
              <v-icon size="12">mdi-plus</v-icon>
              {{ tag }}
            </button>
          </div>
        </div>
        <div class="dialog-actions">
          <button class="btn-text" @click="createDialog = false" :disabled="creating">{{ $t('common.cancel') }}</button>
          <button class="btn-neon" @click="createNewItem" :disabled="!createData.name || creating">
            <v-icon v-if="creating" size="16" class="spinning mr-1">mdi-loading</v-icon>
            {{ creating ? $t('pending.processing') : $t('pending.createAndAssign') }}
          </button>
        </div>
      </div>
    </v-dialog>

    <!-- AI Reasoning Dialog -->
    <v-dialog v-model="reasoningDialog" max-width="600">
      <div class="dialog-card glass">
        <div class="dialog-header purple">
          <v-icon class="mr-2">mdi-robot</v-icon>
          {{ $t('pending.aiReasoning') }}
        </div>
        <div class="dialog-content" v-if="selectedFileForReasoning?.suggested_match?.gemini_suggestion">
          <div class="file-preview">
            <v-icon size="20">mdi-file-video</v-icon>
            {{ selectedFileForReasoning.original_filename }}
          </div>

          <div class="reasoning-details">
            <div class="detail-row">
              <v-icon size="18">mdi-television</v-icon>
              <span class="detail-label">{{ $t('pending.showName') }}</span>
              <span class="detail-value">{{ selectedFileForReasoning.suggested_match.gemini_suggestion.show_name }}</span>
            </div>
            <div class="detail-row" v-if="selectedFileForReasoning.suggested_match.gemini_suggestion.season_name">
              <v-icon size="18">mdi-folder</v-icon>
              <span class="detail-label">{{ $t('pending.seasonName') }}</span>
              <span class="detail-value">{{ selectedFileForReasoning.suggested_match.gemini_suggestion.season_name }}</span>
            </div>
            <div class="detail-row" v-if="selectedFileForReasoning.suggested_match.gemini_suggestion.episode_number">
              <v-icon size="18">mdi-numeric</v-icon>
              <span class="detail-label">{{ $t('pending.episodeNumber') }}</span>
              <span class="detail-value">Episode {{ selectedFileForReasoning.suggested_match.gemini_suggestion.episode_number }}</span>
            </div>
          </div>

          <div class="reasoning-text">
            <h4>{{ $t('pending.reasoning') }}:</h4>
            <p>{{ selectedFileForReasoning.suggested_match.gemini_suggestion.reasoning }}</p>
          </div>

          <div v-if="selectedFileForReasoning.suggested_match.gemini_suggestion.tags?.length" class="reasoning-tags">
            <h4>Tags:</h4>
            <div class="tags-list">
              <span
                v-for="tag in selectedFileForReasoning.suggested_match.gemini_suggestion.tags"
                :key="tag"
                class="tag"
              >{{ tag }}</span>
            </div>
          </div>
        </div>
        <div class="dialog-actions">
          <button class="btn-text" @click="reasoningDialog = false">{{ $t('common.close') }}</button>
        </div>
      </div>
    </v-dialog>

    <!-- AI Analysis Loading Overlay -->
    <Transition name="fade">
      <div v-if="batchReanalyzing" class="ai-loading-overlay">
        <div class="ai-loading-content">
          <div class="ai-loading-icon">
            <v-icon size="64" class="pulse">mdi-robot</v-icon>
          </div>
          <h2 class="ai-loading-title">AI Analysis in Progress</h2>
          <p class="ai-loading-subtitle">
            {{ analysisStatus || `Analyzing ${selectedIds.length} files...` }}
          </p>
          <div class="ai-loading-steps">
            <div class="ai-step active">
              <v-icon size="20" class="spinning">mdi-loading</v-icon>
              <span>Pass 1: Identifying related files across all {{ selectedIds.length }} files</span>
            </div>
            <div class="ai-step">
              <v-icon size="20">mdi-arrow-right</v-icon>
              <span>Pass 2: Detailed classification per group</span>
            </div>
          </div>
          <div class="ai-loading-bar">
            <div class="ai-loading-bar-inner"></div>
          </div>
          <p class="ai-loading-hint">
            The AI first groups all files together, then classifies each group in detail.
            <br>This ensures related files are correctly identified.
          </p>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useLibraryStore } from '@/stores/library'
import { useToastStore } from '@/stores/toast'
import api from '@/stores/api'

interface MediaFile {
  id: number
  original_filename: string
  file_size: number
  confidence: number
  status: 'pending' | 'rejected'
  library_item_id: number | null
  suggested_match?: {
    library_item_id?: number
    library_item_name?: string
    season_number?: number
    episode_number?: number
    gemini_suggestion?: {
      type: string
      show_name: string
      season_name?: string
      season_number?: number
      episode_number?: number
      tags?: string[]
      confidence: number
      reasoning: string
    }
  }
}

interface SeasonGroup {
  name: string
  number: number | null
  files: MediaFile[]
}

interface FileGroup {
  showName: string
  type: 'tv_show' | 'movie'
  libraryItemId: number | null
  isAiSuggestion: boolean
  seasons: SeasonGroup[]
  files: MediaFile[]
}

const { t } = useI18n()
const libraryStore = useLibraryStore()
const toastStore = useToastStore()

const files = ref<MediaFile[]>([])
const selectedIds = ref<number[]>([])
const selectAll = ref(false)
const loading = ref(false)
const viewMode = ref<'grouped' | 'list'>('grouped')

// Dialogs
const assignDialog = ref(false)
const createDialog = ref(false)
const editDialog = ref(false)
const reasoningDialog = ref(false)

const editingFile = ref<MediaFile | null>(null)
const selectedFileForReasoning = ref<MediaFile | null>(null)

const assignData = ref({
  library_item_id: null as number | null,
  season_id: null as number | null,
  auto_episode_numbers: true,
})

interface SeasonToCreate {
  number: number
  name: string
  file_ids: number[]
}

const createData = ref({
  name: '',
  item_type: 'tv_show' as 'movie' | 'tv_show',
  year: undefined as number | undefined,
  regex_pattern: '',
  tags: [] as string[],
  seasons: [] as SeasonToCreate[],
})

const editData = ref({
  library_item_id: null as number | null,
  season_id: null as number | string | null,  // can be number, null, or 'new'
  show_name: '',
  season_name: '',
  season_number: null as number | null,
  episode_number: null as number | null,
  type: 'tv_show' as 'movie' | 'tv_show',
  new_season_number: 1 as number,
  new_season_name: '' as string,
})

const processing = ref(false)
const episodeExists = ref(false)

const reanalyzingIds = ref<number[]>([])
const batchReanalyzing = ref(false)
const analysisStatus = ref('')  // Status message for AI analysis overlay
const creating = ref(false)
const approving = ref(false)
const assigning = ref(false)
const rescanning = ref(false)

// Drag & Drop state
const draggedFile = ref<MediaFile | null>(null)
const dragSourceGroup = ref<FileGroup | null>(null)
const dragSourceSeason = ref<SeasonGroup | null>(null)
const dropTargetGroup = ref<FileGroup | null>(null)
const dropTargetSeason = ref<SeasonGroup | null>(null)
const dropTargetFile = ref<MediaFile | null>(null)
const dropPosition = ref<'above' | 'below' | null>(null)

const libraryItems = computed(() => libraryStore.items)

const selectedLibraryItem = computed(() => {
  if (!assignData.value.library_item_id) return null
  return libraryItems.value.find(i => i.id === assignData.value.library_item_id)
})

const selectedEditLibraryItem = computed(() => {
  if (!editData.value.library_item_id) return null
  return libraryItems.value.find(i => i.id === editData.value.library_item_id)
})

// Season options for edit dialog: existing seasons + "Create New" option
const editSeasonOptions = computed(() => {
  const item = selectedEditLibraryItem.value
  if (!item || item.item_type !== 'tv_show') return []

  const options: { id: number | string; label: string }[] = []

  // Add existing seasons
  if (item.seasons?.length) {
    for (const s of item.seasons) {
      options.push({
        id: s.id,
        label: `Season ${s.season_number}${s.name ? ' - ' + s.name : ''}`,
      })
    }
  }

  // Add "Create New Season" option
  options.push({
    id: 'new',
    label: '+ Create New Season',
  })

  return options
})

// Can process: has library item, and for TV shows has season + episode
const canProcess = computed(() => {
  if (!editData.value.library_item_id) return false

  const item = selectedEditLibraryItem.value
  if (!item) return false

  if (item.item_type === 'tv_show') {
    // Need season (existing or new) and episode number
    if (editData.value.season_id === 'new') {
      if (!editData.value.new_season_number || editData.value.new_season_number < 1) return false
    } else if (!editData.value.season_id) {
      return false
    }
    if (!editData.value.episode_number || editData.value.episode_number < 1) return false
  }

  return true
})

// Get suggested tags from AI suggestions for selected files
const suggestedTags = computed(() => {
  const tags = new Set<string>()
  for (const id of selectedIds.value) {
    const file = files.value.find(f => f.id === id)
    if (file?.suggested_match?.gemini_suggestion?.tags) {
      for (const tag of file.suggested_match.gemini_suggestion.tags) {
        if (!createData.value.tags.includes(tag)) {
          tags.add(tag)
        }
      }
    }
  }
  return Array.from(tags)
})

function addSuggestedTag(tag: string) {
  if (!createData.value.tags.includes(tag)) {
    createData.value.tags.push(tag)
  }
}

// Find matching library item by name (case-insensitive)
function findMatchingLibraryItem(showName: string): { id: number; name: string } | null {
  const normalizedName = showName.toLowerCase().trim()
  const match = libraryItems.value.find(item =>
    item.name.toLowerCase().trim() === normalizedName
  )
  return match ? { id: match.id, name: match.name } : null
}

// Group files by show name and season
const groupedFiles = computed<FileGroup[]>(() => {
  const groups: Map<string, FileGroup> = new Map()

  for (const file of files.value) {
    const suggestion = file.suggested_match?.gemini_suggestion
    const showName = suggestion?.show_name || file.suggested_match?.library_item_name

    if (!showName) continue

    const key = showName.toLowerCase()

    if (!groups.has(key)) {
      // Check if this show name matches an existing library item
      const existingLibraryItem = findMatchingLibraryItem(showName)
      const libraryItemId = file.suggested_match?.library_item_id || existingLibraryItem?.id || null

      groups.set(key, {
        showName: existingLibraryItem?.name || showName, // Use existing name for consistency
        type: (suggestion?.type || 'tv_show') as 'tv_show' | 'movie',
        libraryItemId,
        isAiSuggestion: !!suggestion,
        seasons: [],
        files: [],
      })
    }

    const group = groups.get(key)!
    group.files.push(file)

    // Group by season
    const seasonName = suggestion?.season_name || ''
    const seasonNumber = suggestion?.season_number || file.suggested_match?.season_number || null

    let season = group.seasons.find(s =>
      (s.name && s.name === seasonName) ||
      (s.number !== null && s.number === seasonNumber)
    )

    if (!season) {
      season = {
        name: seasonName,
        number: seasonNumber,
        files: [],
      }
      group.seasons.push(season)
    }

    season.files.push(file)
  }

  // Sort seasons by number, then by name
  for (const group of groups.values()) {
    group.seasons.sort((a, b) => {
      if (a.number !== null && b.number !== null) return a.number - b.number
      return (a.name || '').localeCompare(b.name || '')
    })

    // Sort files within seasons by episode number
    for (const season of group.seasons) {
      season.files.sort((a, b) => {
        const epA = a.suggested_match?.gemini_suggestion?.episode_number || 0
        const epB = b.suggested_match?.gemini_suggestion?.episode_number || 0
        return epA - epB
      })
    }
  }

  return Array.from(groups.values()).sort((a, b) => a.showName.localeCompare(b.showName))
})

const ungroupedFiles = computed(() => {
  return files.value.filter(file => {
    const suggestion = file.suggested_match?.gemini_suggestion
    const showName = suggestion?.show_name || file.suggested_match?.library_item_name
    return !showName
  })
})

const isUngroupedSelected = computed(() => {
  return ungroupedFiles.value.length > 0 &&
    ungroupedFiles.value.every(f => selectedIds.value.includes(f.id))
})

const isUngroupedPartiallySelected = computed(() => {
  const selected = ungroupedFiles.value.filter(f => selectedIds.value.includes(f.id))
  return selected.length > 0 && selected.length < ungroupedFiles.value.length
})

const pendingCount = computed(() => files.value.filter(f => f.status === 'pending').length)
const rejectedCount = computed(() => files.value.filter(f => f.status === 'rejected').length)

function getConfidenceClass(confidence: number): string {
  if (confidence >= 0.8) return 'high'
  if (confidence >= 0.5) return 'medium'
  return 'low'
}

function formatFileSize(bytes: number): string {
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let size = bytes
  let unitIndex = 0
  while (size >= 1024 && unitIndex < units.length - 1) {
    size /= 1024
    unitIndex++
  }
  return `${size.toFixed(1)} ${units[unitIndex]}`
}

function isGroupSelected(group: FileGroup): boolean {
  return group.files.every(f => selectedIds.value.includes(f.id))
}

function isGroupPartiallySelected(group: FileGroup): boolean {
  const selected = group.files.filter(f => selectedIds.value.includes(f.id))
  return selected.length > 0 && selected.length < group.files.length
}

function toggleGroupSelect(group: FileGroup) {
  if (isGroupSelected(group)) {
    selectedIds.value = selectedIds.value.filter(id => !group.files.some(f => f.id === id))
  } else {
    const newIds = group.files.map(f => f.id).filter(id => !selectedIds.value.includes(id))
    selectedIds.value.push(...newIds)
  }
}

function isSeasonSelected(season: SeasonGroup): boolean {
  return season.files.every(f => selectedIds.value.includes(f.id))
}

function isSeasonPartiallySelected(season: SeasonGroup): boolean {
  const selected = season.files.filter(f => selectedIds.value.includes(f.id))
  return selected.length > 0 && selected.length < season.files.length
}

function toggleSeasonSelect(season: SeasonGroup) {
  if (isSeasonSelected(season)) {
    selectedIds.value = selectedIds.value.filter(id => !season.files.some(f => f.id === id))
  } else {
    const newIds = season.files.map(f => f.id).filter(id => !selectedIds.value.includes(id))
    selectedIds.value.push(...newIds)
  }
}

function toggleUngroupedSelect() {
  if (isUngroupedSelected.value) {
    selectedIds.value = selectedIds.value.filter(id => !ungroupedFiles.value.some(f => f.id === id))
  } else {
    const newIds = ungroupedFiles.value.map(f => f.id).filter(id => !selectedIds.value.includes(id))
    selectedIds.value.push(...newIds)
  }
}

function toggleSelectAll() {
  if (selectAll.value) {
    selectedIds.value = files.value.map(f => f.id)
  } else {
    selectedIds.value = []
  }
}

function toggleSelect(id: number) {
  const idx = selectedIds.value.indexOf(id)
  if (idx === -1) {
    selectedIds.value.push(id)
  } else {
    selectedIds.value.splice(idx, 1)
  }
  selectAll.value = selectedIds.value.length === files.value.length
}

async function loadFiles() {
  loading.value = true
  selectedIds.value = []
  try {
    // Request all pending files (limit=0 means no limit)
    const response = await api.get('/files/pending', { params: { limit: 0 } })
    files.value = response.data.items
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
}

async function undoProcessing(file: MediaFile) {
  try {
    await api.post(`/files/${file.id}/undo-processing`)
    files.value = files.value.filter(f => f.id !== file.id)
    toastStore.success(t('pending.undone'), t('pending.fileMovedBack'))
  } catch (e: any) {
    toastStore.error(t('common.error'), e.response?.data?.detail || t('pending.undoFailed'))
  }
}

function openEditDialog(file: MediaFile) {
  editingFile.value = file
  const suggestion = file.suggested_match?.gemini_suggestion

  // Find matching library item by name if not already matched
  let libraryItemId = file.suggested_match?.library_item_id || null
  if (!libraryItemId && suggestion?.show_name) {
    const match = findMatchingLibraryItem(suggestion.show_name)
    if (match) libraryItemId = match.id
  }

  // Find matching season if library item selected
  let seasonId: number | string | null = null
  if (libraryItemId) {
    const item = libraryItems.value.find(i => i.id === libraryItemId)
    if (item?.item_type === 'tv_show' && item.seasons?.length && suggestion?.season_number) {
      const matchingSeason = item.seasons.find(s => s.season_number === suggestion.season_number)
      if (matchingSeason) {
        seasonId = matchingSeason.id
      }
    }
  }

  editData.value = {
    library_item_id: libraryItemId,
    season_id: seasonId,
    show_name: suggestion?.show_name || '',
    season_name: suggestion?.season_name || '',
    season_number: suggestion?.season_number || null,
    episode_number: suggestion?.episode_number || null,
    type: (suggestion?.type || 'tv_show') as 'movie' | 'tv_show',
    new_season_number: suggestion?.season_number || 1,
    new_season_name: suggestion?.season_name || '',
  }

  episodeExists.value = false
  editDialog.value = true
}

function onSeasonSelected(value: number | string | null) {
  episodeExists.value = false
  // If switching to a specific season, check episode number
  if (value && value !== 'new' && editData.value.episode_number) {
    checkEpisodeNumber()
  }
}

async function checkEpisodeNumber() {
  if (!editingFile.value) return
  if (!editData.value.library_item_id) return
  if (!editData.value.episode_number) {
    episodeExists.value = false
    return
  }

  // Only check for existing seasons, not new ones
  if (editData.value.season_id === 'new' || !editData.value.season_id) {
    episodeExists.value = false
    return
  }

  try {
    const response = await api.get(`/files/${editingFile.value.id}/check-episode`, {
      params: {
        library_item_id: editData.value.library_item_id,
        season_id: editData.value.season_id,
        episode_number: editData.value.episode_number,
      },
    })
    episodeExists.value = response.data.exists
  } catch (e) {
    console.error('Failed to check episode:', e)
    episodeExists.value = false
  }
}

async function saveAndProcess() {
  if (!editingFile.value || !editData.value.library_item_id) return

  processing.value = true
  try {
    const params: any = {
      library_item_id: editData.value.library_item_id,
    }

    if (editData.value.season_id === 'new') {
      // Create new season
      params.create_season_number = editData.value.new_season_number
      params.create_season_name = editData.value.new_season_name || null
    } else if (editData.value.season_id) {
      params.season_id = editData.value.season_id
    }

    if (editData.value.episode_number) {
      params.episode_number = editData.value.episode_number
    }

    await api.post(`/files/${editingFile.value.id}/process`, null, { params })

    toastStore.success('File Processed', 'File has been moved and processed successfully.')
    editDialog.value = false
    await loadFiles()
    await libraryStore.fetch()  // Refresh to get new seasons
  } catch (e: any) {
    toastStore.error('Processing Failed', e.response?.data?.detail || 'Error processing file')
  } finally {
    processing.value = false
  }
}

async function saveEdit() {
  if (!editingFile.value) return

  try {
    const updatedSuggestion = {
      library_item_id: editData.value.library_item_id,
      library_item_name: editData.value.library_item_id
        ? libraryItems.value.find(i => i.id === editData.value.library_item_id)?.name
        : null,
      season_number: editData.value.season_number,
      episode_number: editData.value.episode_number,
      gemini_suggestion: editingFile.value.suggested_match?.gemini_suggestion
        ? {
            ...editingFile.value.suggested_match.gemini_suggestion,
            show_name: editData.value.show_name,
            season_name: editData.value.season_name,
            season_number: editData.value.season_number,
            episode_number: editData.value.episode_number,
            type: editData.value.type,
          }
        : {
            type: editData.value.type,
            show_name: editData.value.show_name,
            season_name: editData.value.season_name,
            season_number: editData.value.season_number,
            episode_number: editData.value.episode_number,
            confidence: 1.0,
            reasoning: 'Manually edited',
            tags: [],
          },
    }

    await api.patch(`/files/${editingFile.value.id}`, {
      suggested_match: updatedSuggestion,
      library_item_id: editData.value.library_item_id,
    })

    toastStore.success('File Updated', 'File information has been updated.')
    editDialog.value = false
    await loadFiles()
  } catch (e: any) {
    toastStore.error('Update Failed', e.response?.data?.detail || 'Error updating file')
  }
}

function openAssignDialog() {
  assignData.value = {
    library_item_id: null,
    season_id: null,
    auto_episode_numbers: true,
  }
  assignDialog.value = true
}

function openCreateMovieDialog() {
  createData.value = { name: '', item_type: 'movie', year: undefined, regex_pattern: '', tags: [], seasons: [] }
  prefillCreateData()
  createDialog.value = true
}

function openCreateTvShowDialog() {
  createData.value = { name: '', item_type: 'tv_show', year: undefined, regex_pattern: '', tags: [], seasons: [] }
  prefillCreateData()
  createDialog.value = true
}

function prefillCreateData() {
  const selectedFiles = files.value.filter(f => selectedIds.value.includes(f.id))
  const firstFile = selectedFiles[0]

  if (firstFile?.suggested_match?.gemini_suggestion) {
    const suggestion = firstFile.suggested_match.gemini_suggestion
    if (suggestion.show_name) {
      createData.value.name = suggestion.show_name
    }

    // Collect unique tags from all selected files
    const tags = new Set<string>()
    for (const file of selectedFiles) {
      if (file?.suggested_match?.gemini_suggestion?.tags) {
        for (const tag of file.suggested_match.gemini_suggestion.tags) {
          tags.add(tag)
        }
      }
    }
    createData.value.tags = Array.from(tags)

    // Group selected files by season for TV shows
    if (createData.value.item_type === 'tv_show') {
      const seasonMap = new Map<string, SeasonToCreate>()

      for (const file of selectedFiles) {
        const gs = file.suggested_match?.gemini_suggestion
        const seasonKey = gs?.season_name || `Season ${gs?.season_number || 1}`
        const seasonNum = gs?.season_number || 1

        if (!seasonMap.has(seasonKey)) {
          seasonMap.set(seasonKey, {
            number: seasonNum,
            name: gs?.season_name || '',
            file_ids: [],
          })
        }
        seasonMap.get(seasonKey)!.file_ids.push(file.id)
      }

      createData.value.seasons = Array.from(seasonMap.values())
        .sort((a, b) => a.number - b.number)
    }
  }
}

async function approveGroup(group: FileGroup) {
  if (!group.libraryItemId) return

  approving.value = true
  try {
    // Get the library item to check existing seasons
    const libraryItem = libraryItems.value.find(i => i.id === group.libraryItemId)
    const existingSeasons = libraryItem?.seasons || []

    // Build seasons_to_create for any seasons that don't exist yet
    const seasonsToCreate: { season_number: number; season_name: string | null; file_ids: number[] }[] = []

    for (const season of group.seasons) {
      const seasonNumber = season.number || 1
      const existingSeason = existingSeasons.find(s => s.season_number === seasonNumber)

      if (!existingSeason) {
        // Season doesn't exist, need to create it
        seasonsToCreate.push({
          season_number: seasonNumber,
          season_name: season.name || null,
          file_ids: season.files.map(f => f.id),
        })
      } else {
        // Season exists, just add files to that season via seasons_to_create
        // (The backend will find the existing season by number)
        seasonsToCreate.push({
          season_number: seasonNumber,
          season_name: season.name || null,
          file_ids: season.files.map(f => f.id),
        })
      }
    }

    // Build per-file assignments with episode numbers from AI suggestions
    const fileAssignments = group.files.map((file, index) => {
      // Get episode number from AI suggestion or use index+1
      let episodeNumber = index + 1
      if (file.suggested_match?.gemini_suggestion?.episode_number) {
        episodeNumber = file.suggested_match.gemini_suggestion.episode_number
      } else if (file.suggested_match?.episode_number) {
        episodeNumber = file.suggested_match.episode_number
      }

      return {
        file_id: file.id,
        episode_number: episodeNumber,
      }
    })

    const response = await api.post('/files/pending/bulk-decide', {
      file_ids: group.files.map(f => f.id),
      action: 'approve',
      library_item_id: group.libraryItemId,
      auto_episode_numbers: false, // We're providing episode numbers
      file_assignments: fileAssignments,
      seasons_to_create: seasonsToCreate.length > 0 ? seasonsToCreate : undefined,
    })

    const data = response.data
    if (data.duplicates && data.duplicates.length > 0) {
      // Build detailed duplicate message
      const dupList = data.duplicates.slice(0, 5).map((d: any) =>
        `Ep ${d.episode}: ${d.file.substring(0, 40)}${d.file.length > 40 ? '...' : ''}`
      ).join(' | ')
      const moreText = data.duplicates.length > 5
        ? ` (+${data.duplicates.length - 5} more)`
        : ''

      toastStore.warning(
        'Duplicate Episodes Skipped',
        `${data.processed} processed, ${data.duplicates.length} skipped. Already exist: ${dupList}${moreText}`
      )
    } else if (data.errors && data.errors.length > 0) {
      const errorList = data.errors.slice(0, 3).map((e: any) => e.file).join(', ')
      toastStore.warning(
        'Partially Approved',
        `${data.processed} processed, ${data.errors.length} errors: ${errorList}`
      )
    } else {
      toastStore.success('Files Approved', `Approved ${data.processed} files`)
    }
    // Refresh library items to get updated seasons
    await libraryStore.fetch()
    await loadFiles()
  } catch (e: any) {
    toastStore.error('Approval Failed', e.response?.data?.detail || 'Error approving files')
  } finally {
    approving.value = false
  }
}

async function createFromGroup(group: FileGroup) {
  // Collect tags from group files
  const tags = new Set<string>()
  for (const file of group.files) {
    if (file.suggested_match?.gemini_suggestion?.tags) {
      for (const tag of file.suggested_match.gemini_suggestion.tags) {
        tags.add(tag)
      }
    }
  }

  // Build seasons from group
  const seasons: SeasonToCreate[] = group.seasons.map((season, index) => ({
    number: season.number || index + 1,
    name: season.name || '',
    file_ids: season.files.map(f => f.id),
  }))

  createData.value = {
    name: group.showName,
    item_type: group.type,
    year: undefined,
    regex_pattern: '',
    tags: Array.from(tags),
    seasons,
  }
  selectedIds.value = group.files.map(f => f.id)
  createDialog.value = true
}

async function assignToLibraryItem() {
  assigning.value = true
  try {
    await api.post('/files/bulk-assign', {
      file_ids: selectedIds.value,
      library_item_id: assignData.value.library_item_id,
      season_id: assignData.value.season_id,
      auto_episode_numbers: assignData.value.auto_episode_numbers,
    })
    toastStore.success('Files Assigned', `Assigned ${selectedIds.value.length} files`)
    selectedIds.value = []
    assignDialog.value = false
    await loadFiles()
  } catch (e: any) {
    toastStore.error('Assignment Failed', e.response?.data?.detail || 'Error assigning files')
  } finally {
    assigning.value = false
  }
}

async function createNewItem() {
  creating.value = true
  try {
    await api.post('/files/pending/create-item', {
      file_ids: selectedIds.value,
      name: createData.value.name,
      item_type: createData.value.item_type,
      year: createData.value.year,
      regex_pattern: createData.value.regex_pattern || undefined,
      seasons: createData.value.seasons.length > 0 ? createData.value.seasons : undefined,
    })
    toastStore.success('Item Created', `Created ${createData.value.item_type} with ${selectedIds.value.length} files`)
    selectedIds.value = []
    createDialog.value = false
    await loadFiles()
    await libraryStore.fetch()
  } catch (e: any) {
    toastStore.error('Creation Failed', e.response?.data?.detail || 'Error creating item')
  } finally {
    creating.value = false
  }
}

async function rejectSelected() {
  try {
    await api.post('/files/pending/bulk-decide', {
      file_ids: selectedIds.value,
      action: 'reject',
    })
    toastStore.success('Files Rejected', `Rejected ${selectedIds.value.length} files`)
    selectedIds.value = []
    await loadFiles()
  } catch (e: any) {
    toastStore.error('Rejection Failed', e.response?.data?.detail || 'Error rejecting files')
  }
}

async function quickReject(file: MediaFile) {
  try {
    await api.post('/files/pending/bulk-decide', {
      file_ids: [file.id],
      action: 'reject',
    })
    toastStore.success('File Rejected', 'File has been rejected')
    await loadFiles()
  } catch (e: any) {
    toastStore.error('Rejection Failed', e.response?.data?.detail || 'Error rejecting file')
  }
}

async function resetToPending(file: MediaFile) {
  try {
    await api.post(`/files/${file.id}/reset-to-pending`)
    toastStore.success('File Reset', 'File has been reset to pending')
    await loadFiles()
  } catch (e: any) {
    toastStore.error('Reset Failed', e.response?.data?.detail || 'Error resetting file')
  }
}

async function rescanAllPending() {
  rescanning.value = true
  try {
    const response = await api.post('/files/rescan-pending')
    const data = response.data
    toastStore.success(
      'Rescan Complete',
      `Updated: ${data.updated}, Removed: ${data.removed}, Still empty: ${data.still_empty}`
    )
    await loadFiles()
  } catch (e: any) {
    toastStore.error('Rescan Failed', e.response?.data?.detail || 'Error rescanning files')
  } finally {
    rescanning.value = false
  }
}

async function rescanFile(file: MediaFile) {
  try {
    const response = await api.post(`/files/${file.id}/rescan`)
    if (response.data.status === 'incomplete') {
      toastStore.warning('File Still Empty', 'File is still being copied (0 bytes)')
    } else {
      toastStore.success('File Rescanned', `File size: ${formatFileSize(response.data.file_size)}`)
    }
    await loadFiles()
  } catch (e: any) {
    toastStore.error('Rescan Failed', e.response?.data?.detail || 'Error rescanning file')
  }
}

async function reanalyzeFile(file: MediaFile) {
  reanalyzingIds.value.push(file.id)
  try {
    await api.post(`/files/${file.id}/reanalyze`)
    toastStore.success('Analysis Complete', 'File has been reanalyzed with AI')
    await loadFiles()
  } catch (e: any) {
    toastStore.error('Analysis Failed', e.response?.data?.detail || 'Error reanalyzing file')
  } finally {
    reanalyzingIds.value = reanalyzingIds.value.filter(id => id !== file.id)
  }
}

async function reanalyzeBatch() {
  if (selectedIds.value.length === 0) return

  batchReanalyzing.value = true
  analysisStatus.value = 'Starting AI analysis...'

  try {
    analysisStatus.value = `Analyzing ${selectedIds.value.length} files...`
    const response = await api.post('/files/analyze-batch', selectedIds.value)

    const groupCount = response.data.group_count || 0
    toastStore.success(
      'AI Analysis Complete',
      `Analyzed ${selectedIds.value.length} files and found ${groupCount} related groups`
    )

    // Clear selection after successful analysis
    selectedIds.value = []
    await loadFiles()
  } catch (e: any) {
    toastStore.error('Batch Analysis Failed', e.response?.data?.detail || 'Error reanalyzing files')
  } finally {
    batchReanalyzing.value = false
    analysisStatus.value = ''
  }
}

function showReasoning(file: MediaFile) {
  selectedFileForReasoning.value = file
  reasoningDialog.value = true
}

// Drag & Drop handlers
function onDragStart(event: DragEvent, file: MediaFile, group: FileGroup, season: SeasonGroup) {
  draggedFile.value = file
  dragSourceGroup.value = group
  dragSourceSeason.value = season

  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/plain', file.id.toString())
  }
}

function onDragEnd() {
  draggedFile.value = null
  dragSourceGroup.value = null
  dragSourceSeason.value = null
  dropTargetGroup.value = null
  dropTargetSeason.value = null
  dropTargetFile.value = null
  dropPosition.value = null
}

function onDragOver(event: DragEvent, group: FileGroup, season: SeasonGroup) {
  event.preventDefault()
  if (event.dataTransfer) {
    event.dataTransfer.dropEffect = 'move'
  }
  dropTargetGroup.value = group
  dropTargetSeason.value = season
}

function onDragLeave(event: DragEvent, group: FileGroup, season: SeasonGroup) {
  // Only clear if we're actually leaving this element
  const relatedTarget = event.relatedTarget as HTMLElement
  const currentTarget = event.currentTarget as HTMLElement
  if (!currentTarget.contains(relatedTarget)) {
    if (dropTargetGroup.value === group && dropTargetSeason.value === season) {
      dropTargetGroup.value = null
      dropTargetSeason.value = null
    }
  }
}

function isDropTarget(group: FileGroup, season: SeasonGroup): boolean {
  return dropTargetGroup.value === group && dropTargetSeason.value === season && !dropTargetFile.value
}

function isDropAbove(file: MediaFile): boolean {
  return dropTargetFile.value === file && dropPosition.value === 'above'
}

function isDropBelow(file: MediaFile): boolean {
  return dropTargetFile.value === file && dropPosition.value === 'below'
}

function onFileDragOver(event: DragEvent, file: MediaFile, group: FileGroup, season: SeasonGroup, fileIndex: number) {
  if (!draggedFile.value || draggedFile.value.id === file.id) return

  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const midY = rect.top + rect.height / 2

  dropTargetFile.value = file
  dropTargetGroup.value = group
  dropTargetSeason.value = season
  dropPosition.value = event.clientY < midY ? 'above' : 'below'
}

function onFileDragLeave(file: MediaFile) {
  if (dropTargetFile.value === file) {
    dropTargetFile.value = null
    dropPosition.value = null
  }
}

function onFileDrop(event: DragEvent, targetFile: MediaFile, targetGroup: FileGroup, targetSeason: SeasonGroup, targetIndex: number) {
  if (!draggedFile.value || !dragSourceSeason.value) {
    onDragEnd()
    return
  }

  // Don't do anything if dropping on itself
  if (draggedFile.value.id === targetFile.id) {
    onDragEnd()
    return
  }

  const file = draggedFile.value
  const sourceSeason = dragSourceSeason.value
  const sourceGroup = dragSourceGroup.value

  // Calculate the insert position
  let insertIndex = targetIndex
  if (dropPosition.value === 'below') {
    insertIndex = targetIndex + 1
  }

  // If moving within the same season
  if (sourceSeason === targetSeason) {
    const sourceIndex = sourceSeason.files.findIndex(f => f.id === file.id)
    if (sourceIndex !== -1) {
      // Remove from current position
      sourceSeason.files.splice(sourceIndex, 1)
      // Adjust insert index if we removed before the target
      if (sourceIndex < insertIndex) {
        insertIndex--
      }
      // Insert at new position
      sourceSeason.files.splice(insertIndex, 0, file)
    }
  } else {
    // Moving between seasons
    const sourceIndex = sourceSeason.files.findIndex(f => f.id === file.id)
    if (sourceIndex !== -1) {
      sourceSeason.files.splice(sourceIndex, 1)
    }
    targetSeason.files.splice(insertIndex, 0, file)

    // Update the file's suggested_match to reflect new season
    if (file.suggested_match) {
      if (file.suggested_match.gemini_suggestion) {
        file.suggested_match.gemini_suggestion.season_name = targetSeason.name || undefined
        file.suggested_match.gemini_suggestion.season_number = targetSeason.number || undefined
      }
      file.suggested_match.season_number = targetSeason.number || undefined
    }

    // Update source season episode numbers
    updateEpisodeNumbers(sourceSeason)

    // Remove source season if empty
    if (sourceSeason.files.length === 0 && sourceGroup) {
      const seasonIndex = sourceGroup.seasons.findIndex(s => s === sourceSeason)
      if (seasonIndex !== -1) {
        sourceGroup.seasons.splice(seasonIndex, 1)
        toastStore.info('Season Removed', `Empty season "${sourceSeason.name || 'Season ' + sourceSeason.number}" was removed`)
      }
    }
  }

  // Update target season episode numbers
  updateEpisodeNumbers(targetSeason)

  onDragEnd()
}

function onDrop(event: DragEvent, targetGroup: FileGroup, targetSeason: SeasonGroup) {
  event.preventDefault()

  // If we have a file drop target, that handler will take care of it
  if (dropTargetFile.value) {
    return
  }

  if (!draggedFile.value || !dragSourceSeason.value) {
    onDragEnd()
    return
  }

  // Don't do anything if dropping in the same season
  if (dragSourceSeason.value === targetSeason) {
    onDragEnd()
    return
  }

  const file = draggedFile.value
  const sourceSeason = dragSourceSeason.value
  const sourceGroup = dragSourceGroup.value

  // Remove from source season
  const sourceIndex = sourceSeason.files.findIndex(f => f.id === file.id)
  if (sourceIndex !== -1) {
    sourceSeason.files.splice(sourceIndex, 1)
  }

  // Add to target season (at the end)
  targetSeason.files.push(file)

  // Update the file's suggested_match to reflect new season
  if (file.suggested_match) {
    if (file.suggested_match.gemini_suggestion) {
      file.suggested_match.gemini_suggestion.season_name = targetSeason.name || undefined
      file.suggested_match.gemini_suggestion.season_number = targetSeason.number || undefined
    }
    file.suggested_match.season_number = targetSeason.number || undefined
  }

  // Update episode numbers for both seasons
  updateEpisodeNumbers(sourceSeason)
  updateEpisodeNumbers(targetSeason)

  // Remove source season if empty (from the group)
  if (sourceSeason.files.length === 0 && sourceGroup) {
    const seasonIndex = sourceGroup.seasons.findIndex(s => s === sourceSeason)
    if (seasonIndex !== -1) {
      sourceGroup.seasons.splice(seasonIndex, 1)
      toastStore.info('Season Removed', `Empty season "${sourceSeason.name || 'Season ' + sourceSeason.number}" was removed`)
    }
  }

  toastStore.success('File Moved', `Moved to ${targetSeason.name || 'Season ' + targetSeason.number}`)

  onDragEnd()
}

function updateEpisodeNumbers(season: SeasonGroup) {
  // Update episode numbers based on new order
  season.files.forEach((file, index) => {
    const newEpisodeNumber = index + 1
    if (file.suggested_match) {
      if (file.suggested_match.gemini_suggestion) {
        file.suggested_match.gemini_suggestion.episode_number = newEpisodeNumber
      }
      file.suggested_match.episode_number = newEpisodeNumber
    }
  })
}

onMounted(() => {
  loadFiles()
  libraryStore.fetch()
})
</script>

<style scoped>
.pending-view {
  padding: 32px;
}

/* Header */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
  flex-wrap: wrap;
  gap: 16px;
}

.page-title {
  font-size: 1.75rem;
  font-weight: 700;
  color: #e0e0f0;
  display: flex;
  align-items: center;
}

.header-content {
  display: flex;
  align-items: center;
  gap: 24px;
  flex-wrap: wrap;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 16px;
}

.view-toggle {
  display: flex;
  background: rgba(0, 0, 0, 0.3);
  border-radius: 10px;
  padding: 4px;
}

.toggle-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: rgba(224, 224, 240, 0.6);
  font-size: 0.8125rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.toggle-btn:hover {
  color: #e0e0f0;
}

.toggle-btn.active {
  background: rgba(0, 240, 255, 0.15);
  color: #00f0ff;
}

.pending-badge {
  padding: 6px 14px;
  border-radius: 20px;
  background: linear-gradient(135deg, rgba(255, 184, 0, 0.2) 0%, rgba(255, 150, 0, 0.2) 100%);
  border: 1px solid rgba(255, 184, 0, 0.3);
  color: #ffb800;
  font-size: 0.8125rem;
  font-weight: 600;
}

.rejected-badge {
  padding: 6px 14px;
  border-radius: 20px;
  background: linear-gradient(135deg, rgba(255, 71, 87, 0.2) 0%, rgba(200, 50, 70, 0.2) 100%);
  border: 1px solid rgba(255, 71, 87, 0.3);
  color: #ff4757;
  font-size: 0.8125rem;
  font-weight: 600;
}

.rescan-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 10px;
  border: 1px solid rgba(0, 240, 255, 0.3);
  background: transparent;
  color: #00f0ff;
  font-size: 0.8125rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.rescan-btn:hover:not(:disabled) {
  background: rgba(0, 240, 255, 0.1);
}

.rescan-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* Bulk Actions */
.bulk-actions {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 14px 20px;
  border-radius: 12px;
  margin-bottom: 24px;
  flex-wrap: wrap;
}

.bulk-count {
  font-weight: 600;
  color: #e0e0f0;
}

.bulk-buttons {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-left: auto;
}

.bulk-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 8px;
  border: 1px solid rgba(0, 240, 255, 0.3);
  background: transparent;
  color: #00f0ff;
  font-size: 0.8125rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.bulk-btn:hover {
  background: rgba(0, 240, 255, 0.1);
}

.bulk-btn.success { border-color: rgba(0, 255, 136, 0.3); color: #00ff88; }
.bulk-btn.success:hover { background: rgba(0, 255, 136, 0.1); }
.bulk-btn.info { border-color: rgba(0, 180, 220, 0.3); color: #00b4dc; }
.bulk-btn.info:hover { background: rgba(0, 180, 220, 0.1); }
.bulk-btn.danger { border-color: rgba(255, 71, 87, 0.3); color: #ff4757; }
.bulk-btn.danger:hover { background: rgba(255, 71, 87, 0.1); }
.bulk-btn.purple { border-color: rgba(156, 39, 176, 0.3); color: #9c27b0; }
.bulk-btn.purple:hover { background: rgba(156, 39, 176, 0.1); }
.bulk-btn.ghost { border-color: transparent; color: rgba(224, 224, 240, 0.6); }

/* Alert Card */
.alert-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px 20px;
  border-radius: 12px;
  margin-bottom: 20px;
}

.alert-card.warning {
  background: linear-gradient(135deg, rgba(255, 184, 0, 0.1) 0%, rgba(255, 150, 0, 0.05) 100%);
  border: 1px solid rgba(255, 184, 0, 0.2);
}

.alert-icon {
  color: #ffb800;
}

.alert-content {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.alert-content strong {
  color: #ffb800;
}

.alert-content span {
  color: rgba(224, 224, 240, 0.7);
  font-size: 0.875rem;
}

/* Group Card */
.group-card {
  border-radius: 16px;
  margin-bottom: 20px;
  overflow: hidden;
}

.group-card.unmatched {
  border-color: rgba(255, 184, 0, 0.2);
}

.group-header {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px 20px;
  border-bottom: 1px solid rgba(0, 240, 255, 0.08);
}

.group-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.group-icon.tv_show {
  background: linear-gradient(135deg, rgba(0, 188, 212, 0.2) 0%, rgba(0, 151, 167, 0.2) 100%);
  color: #00bcd4;
}

.group-icon.movie {
  background: linear-gradient(135deg, rgba(156, 39, 176, 0.2) 0%, rgba(123, 31, 162, 0.2) 100%);
  color: #9c27b0;
}

.group-icon.unmatched {
  background: rgba(100, 100, 120, 0.2);
  color: rgba(224, 224, 240, 0.5);
}

.group-info {
  flex: 1;
  min-width: 0;
}

.group-name {
  font-size: 1.125rem;
  font-weight: 600;
  color: #e0e0f0;
  margin: 0 0 4px;
}

.group-meta {
  display: flex;
  align-items: center;
  gap: 10px;
}

.ai-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 10px;
  background: linear-gradient(135deg, rgba(156, 39, 176, 0.2) 0%, rgba(123, 31, 162, 0.2) 100%);
  color: #9c27b0;
  font-size: 0.6875rem;
  font-weight: 600;
  text-transform: uppercase;
}

.match-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 10px;
  font-size: 0.6875rem;
  font-weight: 600;
  text-transform: uppercase;
}

.match-badge.existing {
  background: linear-gradient(135deg, rgba(0, 255, 136, 0.15) 0%, rgba(0, 200, 100, 0.15) 100%);
  color: #00ff88;
}

.ai-badge.small {
  padding: 2px 6px;
  font-size: 0.625rem;
}

.file-count {
  color: rgba(224, 224, 240, 0.5);
  font-size: 0.8125rem;
}

.needs-review-badge {
  padding: 4px 10px;
  border-radius: 10px;
  background: rgba(255, 184, 0, 0.15);
  color: #ffb800;
  font-size: 0.75rem;
  font-weight: 500;
}

/* Season Block */
.season-block {
  border-bottom: 1px solid rgba(0, 240, 255, 0.05);
}

.season-block:last-child {
  border-bottom: none;
}

.season-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 20px;
  background: rgba(0, 0, 0, 0.15);
}

.season-icon {
  color: rgba(224, 224, 240, 0.5);
}

.season-name {
  flex: 1;
  font-weight: 500;
  color: #e0e0f0;
}

.season-input {
  width: 60px;
  padding: 6px 10px;
  border-radius: 6px;
  border: 1px solid rgba(0, 240, 255, 0.2);
  background: rgba(0, 0, 0, 0.3);
  color: #e0e0f0;
  font-size: 0.8125rem;
  text-align: center;
}

.season-input:focus {
  outline: none;
  border-color: #00f0ff;
}

.season-count {
  color: rgba(224, 224, 240, 0.5);
  font-size: 0.75rem;
}

/* Season Block - Drop Target */
.season-block {
  transition: all 0.2s ease;
}

.season-block.drop-target {
  background: rgba(0, 240, 255, 0.08);
  border-radius: 8px;
  box-shadow: inset 0 0 0 2px rgba(0, 240, 255, 0.4);
}

.season-block.drop-target .season-header {
  background: rgba(0, 240, 255, 0.1);
}

/* File List */
.file-list {
  padding: 8px 0;
}

.file-list.flat {
  padding: 8px 20px;
}

.file-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 20px;
  transition: all 0.15s ease;
  cursor: grab;
}

.file-item:hover {
  background: rgba(0, 240, 255, 0.03);
}

.file-item.rejected {
  background: rgba(255, 71, 87, 0.05);
  border-left: 3px solid rgba(255, 71, 87, 0.5);
}

.file-item.rejected:hover {
  background: rgba(255, 71, 87, 0.08);
}

.table-row.rejected {
  background: rgba(255, 71, 87, 0.05);
  border-left: 3px solid rgba(255, 71, 87, 0.5);
}

.table-row.rejected:hover {
  background: rgba(255, 71, 87, 0.08);
}

.status-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 8px;
  font-size: 0.6875rem;
  font-weight: 600;
  text-transform: uppercase;
}

.status-badge.rejected {
  background: rgba(255, 71, 87, 0.15);
  color: #ff4757;
}

.status-badge.rejected.small {
  padding: 2px 6px;
  font-size: 0.625rem;
}

.status-badge.empty {
  background: rgba(255, 184, 0, 0.15);
  color: #ffb800;
}

.status-badge.analyzing {
  background: rgba(156, 39, 176, 0.15);
  color: #9c27b0;
}

.file-item.analyzing,
.table-row.analyzing {
  background: rgba(156, 39, 176, 0.05);
  border-left: 3px solid rgba(156, 39, 176, 0.5);
}

.file-item.analyzing .file-actions .icon-btn:disabled,
.table-row.analyzing .td.actions .icon-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.analyzing-text {
  display: flex;
  align-items: center;
  color: #9c27b0;
  font-size: 0.875rem;
}

.icon-btn.warning:hover {
  background: rgba(255, 184, 0, 0.1);
  color: #ffb800;
}

.text-warning {
  color: #ffb800 !important;
}

.btn-neon:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.file-meta-inline {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 4px;
}

.filename-meta {
  display: flex;
  align-items: center;
  gap: 8px;
}

.file-item.dragging {
  opacity: 0.4;
  background: rgba(0, 240, 255, 0.1);
  transform: scale(0.98);
}

.file-item.drop-above {
  position: relative;
}

.file-item.drop-above::before {
  content: '';
  position: absolute;
  top: 0;
  left: 20px;
  right: 20px;
  height: 3px;
  background: linear-gradient(90deg, #00f0ff, #ff00ff);
  border-radius: 2px;
  box-shadow: 0 0 8px rgba(0, 240, 255, 0.5);
}

.file-item.drop-below {
  position: relative;
}

.file-item.drop-below::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 20px;
  right: 20px;
  height: 3px;
  background: linear-gradient(90deg, #00f0ff, #ff00ff);
  border-radius: 2px;
  box-shadow: 0 0 8px rgba(0, 240, 255, 0.5);
}

.file-item:active {
  cursor: grabbing;
}

/* Drag Handle */
.drag-handle {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 24px;
  color: rgba(224, 224, 240, 0.3);
  cursor: grab;
  transition: color 0.15s ease;
  flex-shrink: 0;
}

.drag-handle:active {
  cursor: grabbing;
}

.file-item:hover .drag-handle {
  color: rgba(224, 224, 240, 0.6);
}

.drag-handle:hover {
  color: #00f0ff;
}

.file-info {
  flex: 1;
  min-width: 0;
}

.file-name {
  display: block;
  font-size: 0.875rem;
  color: #e0e0f0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.file-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 4px;
}

.file-size {
  font-size: 0.75rem;
  color: rgba(224, 224, 240, 0.5);
}

.confidence-indicator {
  width: 50px;
  height: 4px;
  background: rgba(0, 0, 0, 0.3);
  border-radius: 2px;
  overflow: hidden;
}

.confidence-bar {
  height: 100%;
  border-radius: 2px;
  transition: width 0.3s ease;
}

.confidence-bar.high { background: linear-gradient(90deg, #00ff88, #00d4aa); }
.confidence-bar.medium { background: linear-gradient(90deg, #ffb800, #ff9500); }
.confidence-bar.low { background: linear-gradient(90deg, #ff4757, #c0392b); }

.confidence-value {
  font-size: 0.6875rem;
  font-weight: 600;
  color: rgba(224, 224, 240, 0.6);
}

.episode-badge {
  padding: 2px 8px;
  border-radius: 8px;
  background: rgba(0, 240, 255, 0.1);
  color: #00f0ff;
  font-size: 0.6875rem;
  font-weight: 600;
}

/* File Actions */
.file-actions {
  display: flex;
  gap: 4px;
}

.icon-btn {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  border: none;
  background: transparent;
  color: rgba(224, 224, 240, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.15s ease;
}

.icon-btn:hover {
  background: rgba(0, 240, 255, 0.1);
  color: #00f0ff;
}

.icon-btn.danger:hover {
  background: rgba(255, 71, 87, 0.1);
  color: #ff4757;
}

.icon-btn.purple:hover {
  background: rgba(156, 39, 176, 0.1);
  color: #9c27b0;
}

.icon-btn.success:hover {
  background: rgba(0, 255, 136, 0.1);
  color: #00ff88;
}

.icon-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.spinning {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* Checkbox */
.checkbox-wrapper {
  display: flex;
  align-items: center;
  cursor: pointer;
}

.checkbox-wrapper input {
  display: none;
}

.checkbox-custom {
  width: 20px;
  height: 20px;
  border-radius: 4px;
  border: 2px solid rgba(0, 240, 255, 0.3);
  background: transparent;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s ease;
}

.checkbox-wrapper.small .checkbox-custom {
  width: 16px;
  height: 16px;
  border-radius: 3px;
}

.checkbox-wrapper input:checked + .checkbox-custom {
  background: #00f0ff;
  border-color: #00f0ff;
}

.checkbox-wrapper input:checked + .checkbox-custom::after {
  content: '✓';
  color: #0a0a14;
  font-size: 12px;
  font-weight: bold;
}

.checkbox-wrapper.small input:checked + .checkbox-custom::after {
  font-size: 10px;
}

.checkbox-wrapper input:indeterminate + .checkbox-custom {
  background: rgba(0, 240, 255, 0.3);
  border-color: #00f0ff;
}

.checkbox-wrapper input:indeterminate + .checkbox-custom::after {
  content: '−';
  color: #0a0a14;
  font-size: 14px;
  font-weight: bold;
}

/* List View Table */
.list-card {
  border-radius: 16px;
  overflow: hidden;
}

.list-table {
  width: 100%;
}

.table-header {
  display: grid;
  grid-template-columns: 40px 2fr 2fr 120px 100px;
  gap: 16px;
  padding: 14px 20px;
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
  max-height: calc(100vh - 300px);
  overflow-y: auto;
}

.table-row {
  display: grid;
  grid-template-columns: 40px 2fr 2fr 120px 100px;
  gap: 16px;
  padding: 12px 20px;
  border-bottom: 1px solid rgba(0, 240, 255, 0.05);
  align-items: center;
}

.table-row:hover {
  background: rgba(0, 240, 255, 0.03);
}

.td {
  font-size: 0.875rem;
  color: rgba(224, 224, 240, 0.8);
}

.td.filename {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.td.filename .file-name {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.td.suggested {
  min-width: 0;
}

.suggestion-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.suggestion-detail {
  font-size: 0.75rem;
  color: rgba(224, 224, 240, 0.5);
}

.no-match {
  color: rgba(224, 224, 240, 0.4);
  font-style: italic;
}

.confidence-bar-wrapper {
  width: 60px;
  height: 6px;
  background: rgba(0, 0, 0, 0.3);
  border-radius: 3px;
  overflow: hidden;
}

.confidence-text {
  font-size: 0.75rem;
  font-weight: 600;
  color: rgba(224, 224, 240, 0.7);
}

.td.confidence {
  display: flex;
  align-items: center;
  gap: 8px;
}

.td.actions {
  display: flex;
  gap: 4px;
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
  display: flex;
  align-items: center;
  justify-content: center;
}

.empty-icon.success {
  background: linear-gradient(135deg, rgba(0, 255, 136, 0.1) 0%, rgba(0, 212, 170, 0.05) 100%);
  color: #00ff88;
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

/* Dialogs */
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

.dialog-header.purple {
  color: #9c27b0;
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

.file-preview {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: rgba(0, 240, 255, 0.05);
  border-radius: 10px;
  color: #00f0ff;
  font-size: 0.875rem;
  margin-bottom: 20px;
  word-break: break-all;
}

.form-group {
  margin-bottom: 16px;
}

.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  margin-bottom: 16px;
}

.form-row.three-col {
  grid-template-columns: 1fr 1fr 1fr;
}

.type-chip {
  padding: 4px 10px;
  border-radius: 8px;
  font-size: 0.6875rem;
  font-weight: 600;
  text-transform: uppercase;
}

.type-chip.movie {
  background: rgba(156, 39, 176, 0.15);
  color: #9c27b0;
}

.type-chip.tv_show {
  background: rgba(0, 188, 212, 0.15);
  color: #00bcd4;
}

.switch-row {
  display: flex;
  align-items: center;
  gap: 12px;
  color: rgba(224, 224, 240, 0.8);
}

/* Seasons Section */
.seasons-section {
  margin-top: 20px;
}

.section-title {
  display: flex;
  align-items: center;
  font-size: 0.9375rem;
  font-weight: 600;
  color: #e0e0f0;
  margin-bottom: 12px;
}

.season-edit-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: rgba(0, 0, 0, 0.2);
  border: 1px solid rgba(0, 240, 255, 0.1);
  border-radius: 10px;
  margin-bottom: 8px;
}

.season-num-input {
  width: 50px;
  padding: 8px 10px;
  border-radius: 6px;
  border: 1px solid rgba(0, 240, 255, 0.2);
  background: rgba(0, 0, 0, 0.3);
  color: #e0e0f0;
  font-size: 0.875rem;
  text-align: center;
}

.season-name-input {
  flex: 1;
  padding: 8px 12px;
  border-radius: 6px;
  border: 1px solid rgba(0, 240, 255, 0.2);
  background: rgba(0, 0, 0, 0.3);
  color: #e0e0f0;
  font-size: 0.875rem;
}

.season-num-input:focus,
.season-name-input:focus {
  outline: none;
  border-color: #00f0ff;
}

.season-file-count {
  padding: 4px 10px;
  border-radius: 8px;
  background: rgba(0, 240, 255, 0.1);
  color: #00f0ff;
  font-size: 0.75rem;
  font-weight: 600;
}

/* Suggested Tags */
.suggested-tags {
  margin-top: 16px;
  padding: 12px 16px;
  background: rgba(156, 39, 176, 0.05);
  border: 1px solid rgba(156, 39, 176, 0.1);
  border-radius: 10px;
}

.suggested-label {
  display: block;
  font-size: 0.75rem;
  color: rgba(224, 224, 240, 0.6);
  margin-bottom: 8px;
}

.tag-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 12px;
  border: none;
  background: rgba(156, 39, 176, 0.15);
  color: #9c27b0;
  font-size: 0.75rem;
  font-weight: 500;
  cursor: pointer;
  margin: 2px;
  transition: all 0.15s ease;
}

.tag-btn:hover {
  background: rgba(156, 39, 176, 0.25);
}

/* Reasoning Dialog */
.reasoning-details {
  margin-bottom: 20px;
}

.detail-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid rgba(0, 240, 255, 0.05);
}

.detail-row .v-icon {
  color: rgba(224, 224, 240, 0.5);
}

.detail-label {
  width: 120px;
  font-size: 0.8125rem;
  color: rgba(224, 224, 240, 0.6);
}

.detail-value {
  flex: 1;
  font-size: 0.9375rem;
  color: #e0e0f0;
}

.reasoning-text {
  background: rgba(0, 0, 0, 0.2);
  padding: 16px;
  border-radius: 10px;
  margin-bottom: 16px;
}

.reasoning-text h4 {
  font-size: 0.8125rem;
  color: rgba(224, 224, 240, 0.6);
  margin-bottom: 8px;
}

.reasoning-text p {
  color: rgba(224, 224, 240, 0.9);
  line-height: 1.6;
}

.reasoning-tags h4 {
  font-size: 0.8125rem;
  color: rgba(224, 224, 240, 0.6);
  margin-bottom: 8px;
}

.tags-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.tag {
  padding: 4px 12px;
  border-radius: 12px;
  background: rgba(0, 240, 255, 0.1);
  color: #00f0ff;
  font-size: 0.75rem;
  font-weight: 500;
}

/* Buttons */
.btn-neon.small {
  padding: 8px 16px;
  font-size: 0.8125rem;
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

/* Transitions */
.slide-down-enter-active,
.slide-down-leave-active {
  transition: all 0.3s ease;
}

.slide-down-enter-from,
.slide-down-leave-to {
  opacity: 0;
  transform: translateY(-20px);
}

/* Responsive */
@media (max-width: 900px) {
  .table-header,
  .table-row {
    grid-template-columns: 40px 1fr 100px 80px;
  }

  .th.suggested,
  .td.suggested {
    display: none;
  }
}

@media (max-width: 768px) {
  .pending-view {
    padding: 16px;
  }

  .page-header {
    flex-direction: column;
    align-items: flex-start;
  }

  .header-actions {
    width: 100%;
    justify-content: space-between;
  }

  .bulk-actions {
    flex-direction: column;
    align-items: flex-start;
  }

  .bulk-buttons {
    margin-left: 0;
    width: 100%;
  }

  .form-row {
    grid-template-columns: 1fr;
  }

  .form-row.three-col {
    grid-template-columns: 1fr 1fr;
  }
}

/* AI Loading Overlay */
.ai-loading-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(10, 10, 20, 0.95);
  backdrop-filter: blur(10px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
}

.ai-loading-content {
  text-align: center;
  max-width: 400px;
  padding: 40px;
}

.ai-loading-icon {
  margin-bottom: 24px;
}

.ai-loading-icon .v-icon {
  color: #00f0ff;
  filter: drop-shadow(0 0 20px rgba(0, 240, 255, 0.5));
}

.ai-loading-icon .pulse {
  animation: pulse 2s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% {
    transform: scale(1);
    opacity: 1;
  }
  50% {
    transform: scale(1.1);
    opacity: 0.8;
  }
}

.ai-loading-title {
  font-size: 1.5rem;
  font-weight: 700;
  color: #e0e0f0;
  margin-bottom: 8px;
}

.ai-loading-subtitle {
  font-size: 1rem;
  color: rgba(224, 224, 240, 0.7);
  margin-bottom: 32px;
}

.ai-loading-steps {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-bottom: 24px;
  text-align: left;
  background: rgba(0, 240, 255, 0.05);
  border: 1px solid rgba(0, 240, 255, 0.2);
  border-radius: 12px;
  padding: 20px;
}

.ai-step {
  display: flex;
  align-items: center;
  gap: 12px;
  color: rgba(224, 224, 240, 0.8);
  font-size: 0.9375rem;
}

.ai-step .v-icon {
  color: #00f0ff;
}

.ai-step .spinning {
  animation: spin 1s linear infinite;
}

.ai-step.active {
  color: #00f0ff;
}

.ai-loading-bar {
  height: 4px;
  background: rgba(0, 240, 255, 0.2);
  border-radius: 2px;
  overflow: hidden;
  margin-bottom: 20px;
}

.ai-loading-bar-inner {
  height: 100%;
  background: linear-gradient(90deg, #00f0ff, #ff00ff, #00f0ff);
  background-size: 200% 100%;
  animation: loading-bar 1.5s ease-in-out infinite;
  border-radius: 2px;
}

@keyframes loading-bar {
  0% {
    width: 0%;
    background-position: 0% 50%;
  }
  50% {
    width: 70%;
    background-position: 100% 50%;
  }
  100% {
    width: 100%;
    background-position: 0% 50%;
  }
}

.ai-loading-hint {
  font-size: 0.8125rem;
  color: rgba(224, 224, 240, 0.4);
  line-height: 1.6;
}

/* Fade transition for overlay */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

/* Edit dialog improvements */
.season-select-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.new-season-fields {
  padding: 16px;
  background: rgba(0, 240, 255, 0.05);
  border-radius: 8px;
  border: 1px dashed rgba(0, 240, 255, 0.2);
}

.manual-fields {
  padding: 16px;
  background: rgba(255, 184, 0, 0.05);
  border-radius: 8px;
  border: 1px dashed rgba(255, 184, 0, 0.2);
}

.btn-neon-outline {
  background: transparent;
  color: #00f0ff;
  border: 2px solid #00f0ff;
  padding: 10px 22px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.3s ease;
  text-transform: uppercase;
  letter-spacing: 1px;
  font-weight: 600;
}

.btn-neon-outline:hover {
  background: rgba(0, 240, 255, 0.1);
  box-shadow:
    0 0 10px rgba(0, 240, 255, 0.3),
    inset 0 0 10px rgba(0, 240, 255, 0.1);
}

.btn-neon-outline:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
</style>
