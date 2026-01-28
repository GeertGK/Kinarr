<template>
  <div class="settings-view">
    <!-- Header -->
    <header class="page-header">
      <h1 class="page-title">
        <v-icon class="mr-3" size="32">mdi-cog</v-icon>
        {{ $t('settings.title') }}
      </h1>
    </header>

    <div class="settings-card glass" v-if="store.data" :class="{ loading: store.loading }">
      <!-- Tab Navigation -->
      <div class="settings-tabs">
        <button
          v-for="tabItem in tabs"
          :key="tabItem.value"
          class="tab-btn"
          :class="{ active: tab === tabItem.value }"
          @click="tab = tabItem.value"
        >
          <v-icon size="18">{{ tabItem.icon }}</v-icon>
          {{ tabItem.label }}
        </button>
      </div>

      <!-- Tab Content -->
      <div class="settings-content">
        <!-- Paths Tab -->
        <div v-if="tab === 'paths'" class="tab-panel">
          <div class="section-label">
            <v-icon size="20" class="mr-2">mdi-folder</v-icon>
            Directory Paths
          </div>
          <p class="section-hint">Configure default source and destination directories.</p>

          <div class="form-grid">
            <div class="input-with-button">
              <v-text-field
                v-model="formData.default_source_dir"
                :label="$t('settings.sourceDir')"
                prepend-inner-icon="mdi-folder-download"
                variant="outlined"
                class="neon-input"
              />
              <button type="button" class="browse-btn" @click="openSourceBrowser">
                <v-icon size="20">mdi-folder-search</v-icon>
              </button>
            </div>
            <div class="input-with-button">
              <v-text-field
                v-model="formData.default_dest_dir"
                :label="$t('settings.destDir')"
                prepend-inner-icon="mdi-folder-upload"
                variant="outlined"
                class="neon-input"
              />
              <button type="button" class="browse-btn" @click="openDestBrowser">
                <v-icon size="20">mdi-folder-search</v-icon>
              </button>
            </div>
          </div>

          <!-- Directory Browser Dialogs -->
          <DirectoryBrowser
            v-model="sourceBrowserOpen"
            :initial-path="formData.default_source_dir || '/'"
            :restrict-to-source="false"
            @select="onSourceSelect"
          />
          <DirectoryBrowser
            v-model="destBrowserOpen"
            :initial-path="formData.default_dest_dir || '/'"
            :restrict-to-source="false"
            @select="onDestSelect"
          />
        </div>

        <!-- Processing Tab -->
        <div v-if="tab === 'processing'" class="tab-panel">
          <div class="section-label">
            <v-icon size="20" class="mr-2">mdi-cogs</v-icon>
            Processing Settings
          </div>
          <p class="section-hint">Configure how files are processed and handled.</p>

          <div class="form-grid">
            <div class="slider-group">
              <label class="slider-label">{{ $t('settings.fileStability') }}</label>
              <v-slider
                v-model="formData.file_stability_seconds"
                min="1"
                max="60"
                step="1"
                thumb-label
                color="primary"
                track-color="rgba(0, 240, 255, 0.2)"
              />
              <span class="slider-value">{{ formData.file_stability_seconds }}s</span>
            </div>

            <v-text-field
              v-model="extensionsString"
              :label="$t('settings.supportedExtensions')"
              hint="Comma-separated, e.g.: .mp4,.mkv,.avi"
              persistent-hint
              prepend-inner-icon="mdi-file-video"
              variant="outlined"
              class="neon-input"
            />
          </div>
        </div>

        <!-- Screenshots Tab -->
        <div v-if="tab === 'screenshots'" class="tab-panel">
          <div class="section-label">
            <v-icon size="20" class="mr-2">mdi-image-multiple</v-icon>
            Screenshot Settings
          </div>
          <p class="section-hint">Configure screenshot generation for processed files.</p>

          <div class="form-grid">
            <div class="slider-group">
              <label class="slider-label">{{ $t('settings.screenshotCount') }}</label>
              <v-slider
                v-model="formData.screenshot_count"
                min="1"
                max="10"
                step="1"
                thumb-label
                color="primary"
                track-color="rgba(0, 240, 255, 0.2)"
              />
              <span class="slider-value">{{ formData.screenshot_count }}</span>
            </div>

            <v-text-field
              v-model="positionsString"
              :label="$t('settings.screenshotPositions')"
              hint="Comma-separated percentages, e.g.: 0.25,0.50,0.70"
              persistent-hint
              prepend-inner-icon="mdi-percent"
              variant="outlined"
              class="neon-input"
            />

            <v-select
              v-model="formData.screenshot_format"
              :label="$t('settings.screenshotFormat')"
              :items="['jpg', 'png', 'webp']"
              prepend-inner-icon="mdi-file-image"
              variant="outlined"
              class="neon-input"
            />

            <div class="slider-group">
              <label class="slider-label">{{ $t('settings.screenshotQuality') }}</label>
              <v-slider
                v-model="formData.screenshot_quality"
                min="1"
                max="100"
                step="1"
                thumb-label
                color="primary"
                track-color="rgba(0, 240, 255, 0.2)"
              />
              <span class="slider-value">{{ formData.screenshot_quality }}%</span>
            </div>
          </div>
        </div>

        <!-- Matching Tab -->
        <div v-if="tab === 'matching'" class="tab-panel">
          <div class="section-label">
            <v-icon size="20" class="mr-2">mdi-percent</v-icon>
            Confidence Thresholds
          </div>
          <p class="section-hint">Set confidence thresholds for automatic matching.</p>

          <div class="form-grid">
            <div class="slider-group">
              <label class="slider-label">{{ $t('settings.confidenceHigh') }}</label>
              <v-slider
                v-model="formData.confidence_high"
                min="0"
                max="1"
                step="0.05"
                thumb-label
                color="success"
                track-color="rgba(0, 255, 136, 0.2)"
              />
              <span class="slider-value success">{{ (formData.confidence_high * 100).toFixed(0) }}%</span>
            </div>

            <div class="slider-group">
              <label class="slider-label">{{ $t('settings.confidenceMedium') }}</label>
              <v-slider
                v-model="formData.confidence_medium"
                min="0"
                max="1"
                step="0.05"
                thumb-label
                color="warning"
                track-color="rgba(255, 184, 0, 0.2)"
              />
              <span class="slider-value warning">{{ (formData.confidence_medium * 100).toFixed(0) }}%</span>
            </div>
          </div>
        </div>

        <!-- AI Tab -->
        <div v-if="tab === 'ai'" class="tab-panel">
          <div class="section-label">
            <v-icon size="20" class="mr-2">mdi-robot</v-icon>
            AI Classification
          </div>
          <p class="section-hint">Configure Gemini AI for automatic file classification.</p>

          <!-- Connection Status Card -->
          <div class="ai-status-card" :class="geminiStatus?.connected ? 'connected' : 'disconnected'">
            <div class="status-indicator">
              <v-icon v-if="loadingStatus" size="24" class="spin">mdi-loading</v-icon>
              <v-icon v-else-if="geminiStatus?.connected" size="24" color="success">mdi-check-circle</v-icon>
              <v-icon v-else size="24" color="error">mdi-alert-circle</v-icon>
            </div>
            <div class="status-info">
              <div class="status-title">
                {{ geminiStatus?.connected ? $t('settings.aiConnected') : $t('settings.aiDisconnected') }}
              </div>
              <div class="status-details" v-if="geminiStatus">
                <span v-if="geminiStatus.model">{{ $t('settings.currentModel') }}: <strong>{{ geminiStatus.model }}</strong></span>
                <span v-if="geminiStatus.enabled" class="status-badge enabled">{{ $t('settings.enabled') }}</span>
                <span v-else class="status-badge disabled">{{ $t('settings.disabled') }}</span>
              </div>
            </div>
            <button class="btn-refresh" @click="refreshStatus" :disabled="loadingStatus">
              <v-icon size="18" :class="{ spin: loadingStatus }">mdi-refresh</v-icon>
            </button>
          </div>

          <div class="form-grid">
            <v-switch
              v-model="formData.gemini_enabled"
              :label="$t('settings.aiEnabled')"
              color="primary"
              class="neon-switch"
            />

            <v-text-field
              v-model="formData.gemini_api_key"
              :label="$t('settings.geminiApiKey')"
              :type="showApiKey ? 'text' : 'password'"
              :append-inner-icon="showApiKey ? 'mdi-eye-off' : 'mdi-eye'"
              @click:append-inner="showApiKey = !showApiKey"
              @blur="onApiKeyBlur"
              prepend-inner-icon="mdi-key"
              variant="outlined"
              class="neon-input"
            />

            <div class="button-row">
              <button
                class="btn-neon-outline"
                :class="{ loading: testingGemini }"
                :disabled="!formData.gemini_api_key || testingGemini"
                @click="testGeminiConnection"
              >
                <v-icon start size="18">mdi-connection</v-icon>
                {{ testingGemini ? $t('settings.testing') : $t('settings.testConnection') }}
              </button>
            </div>

            <v-alert
              v-if="geminiTestResult !== null"
              :type="geminiTestResult ? 'success' : 'error'"
              variant="tonal"
              closable
              @click:close="geminiTestResult = null"
              class="mt-2"
            >
              {{ geminiTestResult ? $t('settings.connectionSuccess') : $t('settings.connectionFailed') }}
            </v-alert>

            <v-select
              v-model="formData.gemini_model"
              :label="$t('settings.geminiModel')"
              :items="geminiModels"
              :loading="loadingModels"
              :disabled="loadingModels"
              prepend-inner-icon="mdi-robot"
              variant="outlined"
              class="neon-input"
            >
              <template #item="{ props, item }">
                <v-list-item v-bind="props">
                  <template #subtitle v-if="item.raw.description">
                    {{ item.raw.description?.substring(0, 80) }}{{ item.raw.description?.length > 80 ? '...' : '' }}
                  </template>
                </v-list-item>
              </template>
            </v-select>

            <v-textarea
              v-model="formData.gemini_context_prompt"
              :label="$t('settings.contextPrompt')"
              :hint="$t('settings.contextPromptHint')"
              rows="4"
              prepend-inner-icon="mdi-text"
              persistent-hint
              variant="outlined"
              class="neon-input"
            />
          </div>

          <!-- AI Usage Stats -->
          <div class="section-divider"></div>
          <div class="section-label">
            <v-icon size="20" class="mr-2">mdi-chart-line</v-icon>
            {{ $t('settings.aiUsageStats') }}
          </div>
          <p class="section-hint">{{ $t('settings.aiUsageHint') }}</p>

          <div class="ai-stats-grid" v-if="aiStats">
            <div class="stat-box">
              <div class="stat-value">{{ aiStats.total_requests }}</div>
              <div class="stat-label">{{ $t('settings.totalRequests') }}</div>
            </div>
            <div class="stat-box">
              <div class="stat-value">{{ formatTokens(aiStats.total_tokens) }}</div>
              <div class="stat-label">{{ $t('settings.totalTokens') }}</div>
            </div>
            <div class="stat-box">
              <div class="stat-value cost">${{ aiStats.total_cost.toFixed(4) }}</div>
              <div class="stat-label">{{ $t('settings.totalCost') }}</div>
            </div>
            <div class="stat-box">
              <div class="stat-value" :class="aiStats.success_rate >= 95 ? 'success' : 'warning'">
                {{ aiStats.success_rate.toFixed(1) }}%
              </div>
              <div class="stat-label">{{ $t('settings.successRate') }}</div>
            </div>
          </div>

          <!-- Recent Requests Table -->
          <div class="recent-requests" v-if="aiStats?.recent_requests?.length">
            <div class="table-header">{{ $t('settings.recentRequests') }}</div>
            <div class="requests-table">
              <div class="table-row header">
                <div class="col-time">{{ $t('settings.time') }}</div>
                <div class="col-type">{{ $t('settings.requestType') }}</div>
                <div class="col-file">{{ $t('settings.file') }}</div>
                <div class="col-tokens">{{ $t('settings.tokens') }}</div>
                <div class="col-cost">{{ $t('settings.cost') }}</div>
                <div class="col-status">{{ $t('settings.status') }}</div>
              </div>
              <div
                v-for="req in aiStats.recent_requests.slice(0, 10)"
                :key="req.id"
                class="table-row"
                :class="{ error: !req.success }"
              >
                <div class="col-time">{{ formatTime(req.created_at) }}</div>
                <div class="col-type">{{ req.request_type }}</div>
                <div class="col-file" :title="req.filename || '-'">{{ truncateFilename(req.filename) }}</div>
                <div class="col-tokens">{{ req.tokens.toLocaleString() }}</div>
                <div class="col-cost">${{ req.cost.toFixed(5) }}</div>
                <div class="col-status">
                  <v-icon v-if="req.success" size="16" color="success">mdi-check</v-icon>
                  <v-icon v-else size="16" color="error">mdi-close</v-icon>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Notifications Tab -->
        <div v-if="tab === 'notifications'" class="tab-panel">
          <div class="section-label">
            <v-icon size="20" class="mr-2">mdi-email</v-icon>
            SMTP Settings
          </div>
          <p class="section-hint">Configure email notifications.</p>

          <div class="form-grid two-col">
            <v-text-field
              v-model="formData.smtp_host"
              :label="$t('settings.smtpHost')"
              prepend-inner-icon="mdi-server"
              variant="outlined"
              class="neon-input"
            />
            <v-text-field
              v-model.number="formData.smtp_port"
              :label="$t('settings.smtpPort')"
              type="number"
              prepend-inner-icon="mdi-numeric"
              variant="outlined"
              class="neon-input"
            />
            <v-text-field
              v-model="formData.smtp_user"
              :label="$t('settings.smtpUser')"
              prepend-inner-icon="mdi-account"
              variant="outlined"
              class="neon-input"
            />
            <v-text-field
              v-model="formData.smtp_password"
              :label="$t('settings.smtpPassword')"
              type="password"
              prepend-inner-icon="mdi-lock"
              variant="outlined"
              class="neon-input"
            />
            <v-text-field
              v-model="formData.smtp_from"
              :label="$t('settings.smtpFrom')"
              prepend-inner-icon="mdi-email-send"
              variant="outlined"
              class="neon-input"
            />
            <v-text-field
              v-model="formData.smtp_to"
              :label="$t('settings.smtpTo')"
              prepend-inner-icon="mdi-email-receive"
              variant="outlined"
              class="neon-input"
            />
          </div>

          <div class="section-divider"></div>

          <div class="section-label">
            <v-icon size="20" class="mr-2">mdi-webhook</v-icon>
            Webhooks
          </div>
          <p class="section-hint">Send notifications to external services.</p>

          <div class="form-grid">
            <v-text-field
              v-model="formData.webhook_discord"
              :label="$t('settings.webhookDiscord')"
              prepend-inner-icon="mdi-discord"
              variant="outlined"
              class="neon-input"
            />
            <v-text-field
              v-model="formData.webhook_slack"
              :label="$t('settings.webhookSlack')"
              prepend-inner-icon="mdi-slack"
              variant="outlined"
              class="neon-input"
            />
            <v-text-field
              v-model="formData.webhook_generic"
              :label="$t('settings.webhookGeneric')"
              prepend-inner-icon="mdi-webhook"
              variant="outlined"
              class="neon-input"
            />
          </div>
        </div>

        <!-- Security Tab -->
        <div v-if="tab === 'security'" class="tab-panel">
          <div class="section-label">
            <v-icon size="20" class="mr-2">mdi-shield-lock</v-icon>
            Authentication
          </div>
          <p class="section-hint">Configure how users access the application.</p>

          <div class="form-grid">
            <!-- Authentication Mode -->
            <div class="auth-mode-selector">
              <label class="auth-mode-label">Authentication Mode</label>
              <div class="auth-mode-options">
                <div
                  class="auth-mode-option"
                  :class="{ active: !formData.auth_enabled }"
                  @click="formData.auth_enabled = false"
                >
                  <v-icon size="24" class="mb-2">mdi-lock-open-variant</v-icon>
                  <span class="option-title">None</span>
                  <span class="option-desc">No login required</span>
                </div>
                <div
                  class="auth-mode-option"
                  :class="{ active: formData.auth_enabled }"
                  @click="formData.auth_enabled = true"
                >
                  <v-icon size="24" class="mb-2">mdi-form-textbox-password</v-icon>
                  <span class="option-title">Forms</span>
                  <span class="option-desc">Login page required</span>
                </div>
              </div>
            </div>

            <!-- Admin Credentials (only shown when auth enabled) -->
            <div v-if="formData.auth_enabled" class="credentials-section">
              <div class="section-divider"></div>
              <div class="section-label">
                <v-icon size="20" class="mr-2">mdi-account-key</v-icon>
                Admin Credentials
              </div>
              <p class="section-hint">Set or update the admin user credentials.</p>

              <!-- Error/Success Alerts -->
              <v-alert
                v-if="securityError"
                type="error"
                variant="tonal"
                closable
                class="mb-4"
                @click:close="securityError = null"
              >
                {{ securityError }}
              </v-alert>

              <v-alert
                v-if="securitySuccess"
                type="success"
                variant="tonal"
                closable
                class="mb-4"
                @click:close="securitySuccess = null"
              >
                {{ securitySuccess }}
              </v-alert>

              <v-text-field
                v-model="securityUsername"
                label="Username"
                prepend-inner-icon="mdi-account"
                variant="outlined"
                class="neon-input mb-4"
                autocomplete="username"
              />

              <v-text-field
                v-model="securityPassword"
                label="Password"
                :type="showSecurityPassword ? 'text' : 'password'"
                prepend-inner-icon="mdi-lock"
                :append-inner-icon="showSecurityPassword ? 'mdi-eye-off' : 'mdi-eye'"
                @click:append-inner="showSecurityPassword = !showSecurityPassword"
                variant="outlined"
                class="neon-input mb-4"
                autocomplete="new-password"
                :hint="hasExistingAdmin ? 'Leave empty to keep current password' : 'Minimum 6 characters'"
                persistent-hint
              />

              <v-text-field
                v-model="securityPasswordConfirm"
                label="Confirm Password"
                :type="showSecurityPassword ? 'text' : 'password'"
                prepend-inner-icon="mdi-lock-check"
                variant="outlined"
                class="neon-input mb-4"
                autocomplete="new-password"
                :disabled="!securityPassword"
              />

              <div class="button-row">
                <button
                  class="btn-neon-outline"
                  :disabled="savingSecurity || (!hasExistingAdmin && (!securityUsername || !securityPassword)) || (hasExistingAdmin && !securityUsername && !securityPassword)"
                  @click="saveSecuritySettings"
                >
                  <v-icon start size="18">mdi-content-save</v-icon>
                  {{ savingSecurity ? 'Saving...' : (hasExistingAdmin ? 'Update Credentials' : 'Create Admin & Enable Auth') }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Save Actions -->
      <div class="settings-actions">
        <button class="btn-neon" :disabled="saving" @click="saveSettings">
          <v-icon start size="18">mdi-content-save</v-icon>
          {{ saving ? 'Saving...' : $t('settings.save') }}
        </button>
      </div>
    </div>

    <!-- Loading State -->
    <div v-else class="loading-state">
      <div class="loading-spinner"></div>
      <span>Loading settings...</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useSettingsStore, type Settings, type GeminiModel, type GeminiStatus, type AIStats } from '@/stores/settings'
import { useToastStore } from '@/stores/toast'
import { useAuthStore } from '@/stores/auth'
import api from '@/stores/api'
import DirectoryBrowser from '@/components/DirectoryBrowser.vue'

const { t } = useI18n()
const store = useSettingsStore()
const toastStore = useToastStore()
const authStore = useAuthStore()

const tab = ref('paths')
const saving = ref(false)

const tabs = [
  { value: 'paths', label: t('settings.paths'), icon: 'mdi-folder' },
  { value: 'processing', label: t('settings.processing'), icon: 'mdi-cogs' },
  { value: 'screenshots', label: t('settings.screenshots'), icon: 'mdi-image-multiple' },
  { value: 'matching', label: t('settings.matching'), icon: 'mdi-percent' },
  { value: 'ai', label: t('settings.ai'), icon: 'mdi-robot' },
  { value: 'notifications', label: t('settings.notifications'), icon: 'mdi-bell' },
  { value: 'security', label: 'Security', icon: 'mdi-shield-lock' },
]

// AI settings
const showApiKey = ref(false)
const testingGemini = ref(false)
const geminiTestResult = ref<boolean | null>(null)
const loadingModels = ref(false)
const loadingStatus = ref(false)
const geminiStatus = ref<GeminiStatus | null>(null)
const aiStats = ref<AIStats | null>(null)
const geminiModels = ref<{ title: string; value: string; description?: string }[]>([
  { title: 'Gemini 2.0 Flash', value: 'gemini-2.0-flash' },
  { title: 'Gemini 1.5 Pro', value: 'gemini-1.5-pro' },
  { title: 'Gemini 1.5 Flash', value: 'gemini-1.5-flash' },
])

const formData = ref<Partial<Settings>>({})
const formInitialized = ref(false)

// Directory browser state
const sourceBrowserOpen = ref(false)
const destBrowserOpen = ref(false)

function openSourceBrowser() {
  sourceBrowserOpen.value = true
}

function openDestBrowser() {
  destBrowserOpen.value = true
}

function onSourceSelect(path: string) {
  formData.value.default_source_dir = path
}

function onDestSelect(path: string) {
  formData.value.default_dest_dir = path
}

// Security settings state
const securityUsername = ref('')
const securityPassword = ref('')
const securityPasswordConfirm = ref('')
const showSecurityPassword = ref(false)
const savingSecurity = ref(false)
const securityError = ref<string | null>(null)
const securitySuccess = ref<string | null>(null)
const hasExistingAdmin = ref(false)

async function loadAdminInfo() {
  try {
    const response = await api.get('/auth/admin')
    securityUsername.value = response.data.username || ''
    hasExistingAdmin.value = response.data.has_user || false
  } catch (e) {
    console.error('Failed to load admin info', e)
    hasExistingAdmin.value = false
  }
}

async function saveSecuritySettings() {
  securityError.value = null
  securitySuccess.value = null

  // Validate passwords match if password is being changed
  if (securityPassword.value && securityPassword.value !== securityPasswordConfirm.value) {
    securityError.value = 'Passwords do not match'
    return
  }

  // If no admin exists, both username and password are required
  if (!hasExistingAdmin.value) {
    if (!securityUsername.value || !securityPassword.value) {
      securityError.value = 'Username and password are required to create admin user'
      return
    }
  } else {
    // For existing admin, at least one field must be provided to update
    if (!securityUsername.value && !securityPassword.value) {
      securityError.value = 'Enter username or password to update'
      return
    }
  }

  savingSecurity.value = true
  try {
    // First save auth_enabled setting
    await api.put('/settings', { auth_enabled: true })

    // Then save credentials
    const payload: { username?: string; password?: string } = {}
    if (securityUsername.value) {
      payload.username = securityUsername.value
    }
    if (securityPassword.value) {
      payload.password = securityPassword.value
    }

    await api.put('/auth/admin', payload)

    // Clear password fields
    securityPassword.value = ''
    securityPasswordConfirm.value = ''

    // Mark that admin now exists
    hasExistingAdmin.value = true

    // Refresh auth status
    await authStore.checkSetupStatus()

    securitySuccess.value = 'Security settings saved successfully'
    toastStore.success('Security Saved', 'Security settings have been updated.')
  } catch (e: any) {
    securityError.value = e.response?.data?.detail || 'Failed to save security settings'
  } finally {
    savingSecurity.value = false
  }
}

const extensionsString = computed({
  get: () => formData.value.supported_extensions?.join(',') || '',
  set: (val: string) => {
    formData.value.supported_extensions = val.split(',').map(e => e.trim())
  }
})

const positionsString = computed({
  get: () => formData.value.screenshot_positions?.join(',') || '',
  set: (val: string) => {
    formData.value.screenshot_positions = val.split(',').map(p => parseFloat(p.trim()))
  }
})

// Only initialize formData once when settings are first loaded
watch(() => store.data, (data) => {
  if (data && !formInitialized.value) {
    formData.value = { ...data }
    formInitialized.value = true
  }
}, { immediate: true })

async function saveSettings() {
  saving.value = true
  const success = await store.update(formData.value)
  saving.value = false
  if (success) {
    toastStore.success('Settings Saved', 'Your settings have been saved successfully.')
    // Sync formData with the response to ensure consistency
    if (store.data) {
      // Preserve the API key in formData since it's not returned from the server
      const currentApiKey = formData.value.gemini_api_key
      formData.value = { ...store.data, gemini_api_key: currentApiKey }
    }
    // Refresh auth status (in case auth_enabled changed)
    await authStore.checkSetupStatus()
    // Refresh Gemini status after save
    refreshStatus()
  } else {
    toastStore.error('Save Failed', 'Failed to save settings. Please try again.')
  }
}

async function saveApiKeyOnly(): Promise<boolean> {
  // Save only the API key without affecting other form fields
  try {
    await api.put('/settings', { gemini_api_key: formData.value.gemini_api_key })
    return true
  } catch (e) {
    return false
  }
}

async function testGeminiConnection() {
  testingGemini.value = true
  geminiTestResult.value = null

  // First save the current API key (without resetting form)
  await saveApiKeyOnly()

  // Then test the connection
  const success = await store.testGeminiConnection()
  geminiTestResult.value = success
  testingGemini.value = false

  // Refresh status and models after successful test
  if (success) {
    refreshStatus()
    loadGeminiModels()
  }
}

async function loadGeminiModels() {
  loadingModels.value = true
  const models = await store.fetchGeminiModels()
  if (models.length > 0) {
    geminiModels.value = models.map(m => ({
      title: m.display_name,
      value: m.name,
      description: m.description,
    }))
  }
  loadingModels.value = false
}

async function refreshStatus() {
  loadingStatus.value = true
  geminiStatus.value = await store.fetchGeminiStatus()
  aiStats.value = await store.fetchAIStats(30)
  loadingStatus.value = false

  // Load models if connected
  if (geminiStatus.value?.connected) {
    loadGeminiModels()
  }
}

async function onApiKeyBlur() {
  // When API key field loses focus and has value, save it and load models
  if (formData.value.gemini_api_key) {
    await saveApiKeyOnly()
    loadGeminiModels()
  }
}

function formatTokens(tokens: number): string {
  if (tokens >= 1000000) return `${(tokens / 1000000).toFixed(1)}M`
  if (tokens >= 1000) return `${(tokens / 1000).toFixed(1)}K`
  return tokens.toString()
}

function formatTime(dateStr: string): string {
  const date = new Date(dateStr)
  const now = new Date()
  const diffMs = now.getTime() - date.getTime()
  const diffMins = Math.floor(diffMs / 60000)
  const diffHours = Math.floor(diffMs / 3600000)

  if (diffMins < 1) return 'Just now'
  if (diffMins < 60) return `${diffMins}m ago`
  if (diffHours < 24) return `${diffHours}h ago`
  return date.toLocaleDateString()
}

function truncateFilename(filename: string | null): string {
  if (!filename) return '-'
  if (filename.length <= 30) return filename
  return filename.substring(0, 27) + '...'
}

onMounted(async () => {
  await store.fetch()
  await refreshStatus()
  await loadAdminInfo()
})
</script>

<style scoped>
.settings-view {
  padding: 32px;
  max-width: 900px;
  margin: 0 auto;
}

.page-header {
  margin-bottom: 32px;
}

.page-title {
  font-size: 1.75rem;
  font-weight: 700;
  color: #e0e0f0;
  display: flex;
  align-items: center;
}

.settings-card {
  border-radius: 16px;
  overflow: hidden;
}

.settings-card.loading {
  opacity: 0.7;
  pointer-events: none;
}

/* Tab Navigation */
.settings-tabs {
  display: flex;
  gap: 4px;
  padding: 16px 20px;
  border-bottom: 1px solid rgba(0, 240, 255, 0.1);
  overflow-x: auto;
  scrollbar-width: none;
}

.settings-tabs::-webkit-scrollbar {
  display: none;
}

.tab-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  border-radius: 20px;
  border: 1px solid transparent;
  background: transparent;
  color: rgba(224, 224, 240, 0.6);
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
  border-color: rgba(0, 240, 255, 0.3);
  color: #00f0ff;
}

/* Tab Content */
.settings-content {
  padding: 24px;
}

.tab-panel {
  animation: fadeIn 0.2s ease;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.section-label {
  display: flex;
  align-items: center;
  font-size: 1rem;
  font-weight: 600;
  color: #00f0ff;
  margin-bottom: 8px;
}

.section-hint {
  color: rgba(224, 224, 240, 0.5);
  font-size: 0.875rem;
  margin-bottom: 24px;
}

.section-divider {
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(0, 240, 255, 0.2), transparent);
  margin: 32px 0;
}

/* Input with Browse Button */
.input-with-button {
  display: flex;
  gap: 8px;
  align-items: flex-start;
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

/* Form Grid */
.form-grid {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.form-grid.two-col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

@media (max-width: 600px) {
  .form-grid.two-col {
    grid-template-columns: 1fr;
  }
}

/* Slider Group */
.slider-group {
  background: rgba(0, 0, 0, 0.2);
  padding: 16px 20px;
  border-radius: 12px;
  border: 1px solid rgba(0, 240, 255, 0.1);
}

.slider-label {
  display: block;
  font-size: 0.875rem;
  font-weight: 500;
  color: rgba(224, 224, 240, 0.8);
  margin-bottom: 12px;
}

.slider-value {
  display: inline-block;
  padding: 4px 12px;
  background: rgba(0, 240, 255, 0.15);
  border-radius: 8px;
  font-size: 0.875rem;
  font-weight: 600;
  color: #00f0ff;
  margin-top: 8px;
}

.slider-value.success {
  background: rgba(0, 255, 136, 0.15);
  color: #00ff88;
}

.slider-value.warning {
  background: rgba(255, 184, 0, 0.15);
  color: #ffb800;
}

/* Button Row */
.button-row {
  display: flex;
  gap: 12px;
}

.btn-neon-outline {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 10px 20px;
  border-radius: 8px;
  border: 1px solid rgba(0, 240, 255, 0.4);
  background: transparent;
  color: #00f0ff;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-neon-outline:hover:not(:disabled) {
  background: rgba(0, 240, 255, 0.1);
  border-color: #00f0ff;
  box-shadow: 0 0 20px rgba(0, 240, 255, 0.2);
}

.btn-neon-outline:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-neon-outline.loading {
  pointer-events: none;
}

/* Actions */
.settings-actions {
  padding: 20px 24px;
  border-top: 1px solid rgba(0, 240, 255, 0.1);
  display: flex;
  justify-content: flex-end;
}

/* Loading State */
.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 300px;
  color: rgba(224, 224, 240, 0.6);
  gap: 16px;
}

.loading-spinner {
  width: 40px;
  height: 40px;
  border: 3px solid rgba(0, 240, 255, 0.2);
  border-top-color: #00f0ff;
  border-radius: 50%;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* AI Status Card */
.ai-status-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px 20px;
  border-radius: 12px;
  margin-bottom: 24px;
  border: 1px solid rgba(0, 240, 255, 0.2);
  background: rgba(0, 0, 0, 0.2);
}

.ai-status-card.connected {
  border-color: rgba(0, 255, 136, 0.3);
  background: rgba(0, 255, 136, 0.05);
}

.ai-status-card.disconnected {
  border-color: rgba(255, 100, 100, 0.3);
  background: rgba(255, 100, 100, 0.05);
}

.status-indicator {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.3);
}

.status-info {
  flex: 1;
}

.status-title {
  font-weight: 600;
  color: #e0e0f0;
  font-size: 1rem;
}

.status-details {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 4px;
  font-size: 0.875rem;
  color: rgba(224, 224, 240, 0.6);
}

.status-badge {
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
}

.status-badge.enabled {
  background: rgba(0, 255, 136, 0.15);
  color: #00ff88;
}

.status-badge.disabled {
  background: rgba(255, 184, 0, 0.15);
  color: #ffb800;
}

.btn-refresh {
  width: 36px;
  height: 36px;
  border-radius: 8px;
  border: 1px solid rgba(0, 240, 255, 0.3);
  background: transparent;
  color: #00f0ff;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s ease;
}

.btn-refresh:hover:not(:disabled) {
  background: rgba(0, 240, 255, 0.1);
}

.btn-refresh:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.spin {
  animation: spin 1s linear infinite;
}

/* AI Stats Grid */
.ai-stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-top: 16px;
}

.stat-box {
  padding: 20px;
  border-radius: 12px;
  background: rgba(0, 0, 0, 0.2);
  border: 1px solid rgba(0, 240, 255, 0.1);
  text-align: center;
}

.stat-box .stat-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #00f0ff;
}

.stat-box .stat-value.cost {
  color: #ff88ff;
}

.stat-box .stat-value.success {
  color: #00ff88;
}

.stat-box .stat-value.warning {
  color: #ffb800;
}

.stat-box .stat-label {
  font-size: 0.8rem;
  color: rgba(224, 224, 240, 0.5);
  margin-top: 4px;
}

/* Recent Requests Table */
.recent-requests {
  margin-top: 24px;
}

.table-header {
  font-size: 0.875rem;
  font-weight: 600;
  color: rgba(224, 224, 240, 0.8);
  margin-bottom: 12px;
}

.requests-table {
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid rgba(0, 240, 255, 0.1);
}

.table-row {
  display: grid;
  grid-template-columns: 100px 100px 1fr 80px 80px 60px;
  gap: 12px;
  padding: 12px 16px;
  align-items: center;
  font-size: 0.8125rem;
  border-bottom: 1px solid rgba(0, 240, 255, 0.05);
}

.table-row.header {
  background: rgba(0, 0, 0, 0.3);
  font-weight: 600;
  color: rgba(224, 224, 240, 0.6);
  font-size: 0.75rem;
  text-transform: uppercase;
}

.table-row:not(.header):hover {
  background: rgba(0, 240, 255, 0.03);
}

.table-row.error {
  background: rgba(255, 100, 100, 0.05);
}

.table-row:last-child {
  border-bottom: none;
}

.col-time { color: rgba(224, 224, 240, 0.6); }
.col-type { color: #00f0ff; }
.col-file {
  color: #e0e0f0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.col-tokens { text-align: right; color: rgba(224, 224, 240, 0.8); }
.col-cost { text-align: right; color: #ff88ff; }
.col-status { text-align: center; }

/* Responsive */
@media (max-width: 768px) {
  .settings-view {
    padding: 16px;
  }

  .settings-tabs {
    padding: 12px 16px;
  }

  .tab-btn {
    padding: 8px 12px;
    font-size: 0.8125rem;
  }

  .settings-content {
    padding: 16px;
  }

  .ai-stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .table-row {
    grid-template-columns: 80px 80px 1fr 60px 60px 40px;
    gap: 8px;
    padding: 10px 12px;
    font-size: 0.75rem;
  }
}

/* Auth Mode Selector */
.auth-mode-selector {
  margin-bottom: 16px;
}

.auth-mode-label {
  display: block;
  font-size: 0.875rem;
  font-weight: 500;
  color: rgba(224, 224, 240, 0.8);
  margin-bottom: 12px;
}

.auth-mode-options {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.auth-mode-option {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 24px 20px;
  border-radius: 12px;
  background: rgba(0, 0, 0, 0.2);
  border: 2px solid rgba(0, 240, 255, 0.1);
  cursor: pointer;
  transition: all 0.2s ease;
  text-align: center;
}

.auth-mode-option:hover {
  border-color: rgba(0, 240, 255, 0.3);
  background: rgba(0, 240, 255, 0.05);
}

.auth-mode-option.active {
  border-color: #00f0ff;
  background: rgba(0, 240, 255, 0.1);
}

.auth-mode-option .v-icon {
  color: rgba(224, 224, 240, 0.5);
}

.auth-mode-option.active .v-icon {
  color: #00f0ff;
}

.auth-mode-option .option-title {
  font-size: 1rem;
  font-weight: 600;
  color: #e0e0f0;
  margin-bottom: 4px;
}

.auth-mode-option .option-desc {
  font-size: 0.75rem;
  color: rgba(224, 224, 240, 0.5);
}

.auth-mode-option.active .option-title {
  color: #00f0ff;
}

.credentials-section {
  margin-top: 8px;
}

@media (max-width: 500px) {
  .auth-mode-options {
    grid-template-columns: 1fr;
  }
}
</style>
