<template>
  <div class="monitors-view">
    <!-- Header -->
    <header class="page-header">
      <div class="header-content">
        <h1 class="page-title">
          <v-icon class="mr-3" size="32">mdi-folder-eye</v-icon>
          {{ $t('monitors.title') }}
        </h1>
        <p class="page-subtitle">Monitor folders for new media files</p>
      </div>
      <button class="btn-neon" @click="openCreateDialog">
        <v-icon start>mdi-plus</v-icon>
        {{ $t('monitors.add') }}
      </button>
    </header>

    <!-- Monitors List -->
    <div v-if="store.items.length > 0" class="monitors-grid">
      <div
        v-for="monitor in store.items"
        :key="monitor.id"
        class="monitor-card glass"
      >
        <div class="monitor-header">
          <div class="monitor-status" :class="{ active: monitor.enabled }">
            <v-icon size="20">{{ monitor.enabled ? 'mdi-eye' : 'mdi-eye-off' }}</v-icon>
          </div>
          <div class="monitor-info">
            <h3 class="monitor-path">{{ monitor.path }}</h3>
          </div>
        </div>

        <div class="monitor-meta">
          <div class="meta-item" v-if="monitor.last_scan_at">
            <v-icon size="16">mdi-clock-outline</v-icon>
            <span>{{ formatDate(monitor.last_scan_at) }}</span>
          </div>
          <div class="meta-badges">
            <span v-if="monitor.recursive" class="meta-badge">
              <v-icon size="14">mdi-folder-multiple</v-icon>
              Recursive
            </span>
            <span v-if="monitor.delete_after_processing" class="meta-badge warning">
              <v-icon size="14">mdi-delete</v-icon>
              Auto-delete
            </span>
          </div>
        </div>

        <div class="monitor-actions">
          <button
            class="action-btn"
            :class="{ loading: scanning === monitor.id }"
            @click="scanMonitor(monitor.id)"
            :title="$t('monitors.scan')"
          >
            <v-icon size="20">mdi-refresh</v-icon>
          </button>
          <button class="action-btn" @click="openEditDialog(monitor)" :title="$t('monitors.edit')">
            <v-icon size="20">mdi-pencil</v-icon>
          </button>
          <button class="action-btn danger" @click="confirmDelete(monitor)" :title="$t('monitors.delete')">
            <v-icon size="20">mdi-delete</v-icon>
          </button>
        </div>
      </div>
    </div>

    <!-- Empty State -->
    <div v-else class="empty-state glass">
      <div class="empty-icon">
        <v-icon size="80">mdi-folder-eye</v-icon>
      </div>
      <h2 class="empty-title">No Monitors Yet</h2>
      <p class="empty-text">{{ $t('monitors.noMonitors') }}</p>
      <button class="btn-neon mt-4" @click="openCreateDialog">
        <v-icon start>mdi-plus</v-icon>
        {{ $t('monitors.add') }}
      </button>
    </div>

    <!-- Create/Edit Dialog -->
    <v-dialog v-model="dialog" max-width="600" class="neon-dialog">
      <div class="dialog-card glass">
        <div class="dialog-header">
          <v-icon class="mr-2">{{ editingMonitor ? 'mdi-pencil' : 'mdi-plus-circle' }}</v-icon>
          {{ editingMonitor ? $t('monitors.edit') : $t('monitors.add') }}
        </div>
        <div class="dialog-content">
          <v-form ref="form" v-model="formValid">
            <div class="input-with-button">
              <v-text-field
                v-model="formData.path"
                :label="$t('monitors.path')"
                :rules="[
                  v => !!v || 'Path is required',
                  v => v !== '/' || 'Cannot use root directory'
                ]"
                hint="Docker mount path, e.g. /media/source"
                persistent-hint
                required
                prepend-inner-icon="mdi-folder"
                variant="outlined"
                class="neon-input"
              />
              <button type="button" class="browse-btn" @click="openPathBrowser">
                <v-icon size="20">mdi-folder-search</v-icon>
              </button>
            </div>

            <!-- Directory Browser Dialog -->
            <DirectoryBrowser
              v-model="pathBrowserOpen"
              :initial-path="formData.path || '/media/source'"
              :restrict-to-source="true"
              @select="onPathSelect"
            />

            <div class="switches-grid">
              <div class="switch-item">
                <v-switch
                  v-model="formData.enabled"
                  color="primary"
                  hide-details
                />
                <div class="switch-label">
                  <span class="label-text">{{ $t('monitors.enabled') }}</span>
                  <span class="label-hint">Monitor is actively watching</span>
                </div>
              </div>

              <div class="switch-item">
                <v-switch
                  v-model="formData.recursive"
                  color="primary"
                  hide-details
                />
                <div class="switch-label">
                  <span class="label-text">{{ $t('monitors.recursive') }}</span>
                  <span class="label-hint">Include subdirectories</span>
                </div>
              </div>

              <div class="switch-item warning">
                <v-switch
                  v-model="formData.delete_after_processing"
                  color="warning"
                  hide-details
                />
                <div class="switch-label">
                  <span class="label-text">{{ $t('monitors.deleteAfterProcessing') }}</span>
                  <span class="label-hint">Delete source file after processing</span>
                </div>
              </div>
            </div>
          </v-form>
        </div>
        <div class="dialog-actions">
          <button class="btn-text" @click="dialog = false">{{ $t('common.cancel') }}</button>
          <button class="btn-neon" :disabled="!formValid" @click="saveMonitor">
            {{ $t('common.save') }}
          </button>
        </div>
      </div>
    </v-dialog>

    <!-- Delete Confirmation -->
    <v-dialog v-model="deleteDialog" max-width="400" class="neon-dialog">
      <div class="dialog-card glass">
        <div class="dialog-header danger">
          <v-icon class="mr-2" color="error">mdi-alert-circle</v-icon>
          {{ $t('monitors.delete') }}
        </div>
        <div class="dialog-content">
          <p class="confirm-text">{{ $t('monitors.confirmDelete') }}</p>
          <p class="confirm-path">{{ deletingMonitor?.path }}</p>
        </div>
        <div class="dialog-actions">
          <button class="btn-text" @click="deleteDialog = false">{{ $t('common.cancel') }}</button>
          <button class="btn-danger" @click="deleteMonitor">{{ $t('common.delete') }}</button>
        </div>
      </div>
    </v-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useMonitorStore, type MonitoredFolder, type MonitorCreate } from '@/stores/monitors'
import { useToastStore } from '@/stores/toast'
import DirectoryBrowser from '@/components/DirectoryBrowser.vue'

const store = useMonitorStore()
const toastStore = useToastStore()

const dialog = ref(false)
const deleteDialog = ref(false)
const formValid = ref(false)
const scanning = ref<number | null>(null)
const editingMonitor = ref<MonitoredFolder | null>(null)
const deletingMonitor = ref<MonitoredFolder | null>(null)

const formData = ref<MonitorCreate>({
  path: '',
  enabled: true,
  recursive: true,
  delete_after_processing: false,
})

// Directory browser state
const pathBrowserOpen = ref(false)

function openPathBrowser() {
  pathBrowserOpen.value = true
}

function onPathSelect(path: string) {
  formData.value.path = path
}

function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleString()
}

function openCreateDialog() {
  editingMonitor.value = null
  formData.value = {
    path: '/media/source',
    enabled: true,
    recursive: true,
    delete_after_processing: false,
  }
  dialog.value = true
}

function openEditDialog(monitor: MonitoredFolder) {
  editingMonitor.value = monitor
  formData.value = {
    path: monitor.path,
    enabled: monitor.enabled,
    recursive: monitor.recursive,
    delete_after_processing: monitor.delete_after_processing,
  }
  dialog.value = true
}

async function saveMonitor() {
  if (editingMonitor.value) {
    await store.update(editingMonitor.value.id, formData.value)
    toastStore.success('Monitor Updated', 'Monitor settings have been updated.')
  } else {
    await store.create(formData.value)
    toastStore.success('Monitor Created', 'New folder monitor has been created.')
  }
  dialog.value = false
}

function confirmDelete(monitor: MonitoredFolder) {
  deletingMonitor.value = monitor
  deleteDialog.value = true
}

async function deleteMonitor() {
  if (deletingMonitor.value) {
    await store.remove(deletingMonitor.value.id)
    toastStore.success('Monitor Deleted', 'Folder monitor has been removed.')
  }
  deleteDialog.value = false
}

async function scanMonitor(id: number) {
  scanning.value = id
  await store.scan(id)
  toastStore.success('Scan Complete', 'Folder scan completed successfully.')
  scanning.value = null
}

onMounted(() => {
  store.fetch()
})
</script>

<style scoped>
.monitors-view {
  padding: 32px;
}

/* Header */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 32px;
}

.header-content {
  flex: 1;
}

.page-title {
  font-size: 1.75rem;
  font-weight: 700;
  color: #e0e0f0;
  display: flex;
  align-items: center;
  margin-bottom: 8px;
}

.page-subtitle {
  color: rgba(224, 224, 240, 0.5);
  font-size: 0.9375rem;
  margin-left: 44px;
}

/* Monitors Grid */
.monitors-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(400px, 1fr));
  gap: 20px;
}

@media (max-width: 500px) {
  .monitors-grid {
    grid-template-columns: 1fr;
  }
}

/* Monitor Card */
.monitor-card {
  border-radius: 16px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  transition: all 0.2s ease;
}

.monitor-card:hover {
  border-color: rgba(0, 240, 255, 0.3);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
}

.monitor-header {
  display: flex;
  align-items: flex-start;
  gap: 16px;
}

.monitor-status {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(100, 100, 120, 0.3);
  color: rgba(224, 224, 240, 0.5);
  flex-shrink: 0;
}

.monitor-status.active {
  background: rgba(0, 255, 136, 0.15);
  color: #00ff88;
}

.monitor-info {
  flex: 1;
  min-width: 0;
}

.monitor-path {
  font-size: 1rem;
  font-weight: 600;
  color: #e0e0f0;
  margin: 0;
  word-break: break-all;
}

/* Monitor Meta */
.monitor-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding-top: 12px;
  border-top: 1px solid rgba(0, 240, 255, 0.08);
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.75rem;
  color: rgba(224, 224, 240, 0.5);
}

.meta-badges {
  display: flex;
  gap: 8px;
}

.meta-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 12px;
  font-size: 0.6875rem;
  font-weight: 500;
  background: rgba(0, 240, 255, 0.1);
  color: rgba(0, 240, 255, 0.8);
  text-transform: uppercase;
  letter-spacing: 0.3px;
}

.meta-badge.warning {
  background: rgba(255, 184, 0, 0.15);
  color: rgba(255, 184, 0, 0.9);
}

/* Monitor Actions */
.monitor-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}

.action-btn {
  width: 36px;
  height: 36px;
  border-radius: 10px;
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

.action-btn.danger:hover {
  background: rgba(255, 71, 87, 0.1);
  border-color: rgba(255, 71, 87, 0.4);
  color: #ff4757;
}

.action-btn.loading {
  pointer-events: none;
}

.action-btn.loading .v-icon {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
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

/* Dialog Card */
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

.dialog-header.danger {
  color: #ff4757;
}

.dialog-content {
  padding: 24px;
}

/* Input with Browse Button */
.input-with-button {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  margin-bottom: 16px;
}

.input-with-button .neon-input {
  flex: 1;
}

.browse-btn {
  flex-shrink: 0;
  width: 48px;
  height: 56px;
  border-radius: 8px;
  border: 1px solid rgba(0, 240, 255, 0.3);
  background: rgba(0, 0, 0, 0.2);
  color: #00f0ff;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s ease;
}

.browse-btn:hover {
  background: rgba(0, 240, 255, 0.1);
  border-color: #00f0ff;
  box-shadow: 0 0 15px rgba(0, 240, 255, 0.2);
}

.dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid rgba(0, 240, 255, 0.1);
}

/* Switches Grid */
.switches-grid {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.switch-item {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 12px 16px;
  border-radius: 12px;
  background: rgba(0, 0, 0, 0.2);
  border: 1px solid rgba(0, 240, 255, 0.08);
}

.switch-item.warning {
  border-color: rgba(255, 184, 0, 0.2);
}

.switch-label {
  flex: 1;
}

.label-text {
  display: block;
  font-size: 0.9375rem;
  font-weight: 500;
  color: #e0e0f0;
}

.label-hint {
  display: block;
  font-size: 0.75rem;
  color: rgba(224, 224, 240, 0.5);
  margin-top: 2px;
}

/* Confirm Dialog */
.confirm-text {
  color: rgba(224, 224, 240, 0.8);
  margin-bottom: 12px;
}

.confirm-path {
  font-family: monospace;
  font-size: 0.875rem;
  padding: 12px 16px;
  background: rgba(0, 0, 0, 0.3);
  border-radius: 8px;
  color: #00f0ff;
  word-break: break-all;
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

.btn-danger {
  padding: 10px 20px;
  border-radius: 8px;
  border: none;
  background: linear-gradient(135deg, #ff4757 0%, #c0392b 100%);
  color: white;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-danger:hover {
  box-shadow: 0 0 20px rgba(255, 71, 87, 0.4);
}

/* Responsive */
@media (max-width: 768px) {
  .monitors-view {
    padding: 16px;
  }

  .page-header {
    flex-direction: column;
    gap: 16px;
  }

  .page-subtitle {
    margin-left: 0;
  }
}
</style>
