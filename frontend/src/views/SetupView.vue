<template>
  <div class="setup-view">
    <div class="setup-container">
      <div class="setup-card glass">
        <!-- Logo -->
        <div class="setup-logo">
          <SortarrLogo :collapsed="false" />
        </div>

        <h1 class="setup-title">Welcome to Sortarr</h1>
        <p class="setup-subtitle">Let's get you set up</p>

        <!-- Progress Steps -->
        <div class="setup-steps">
          <div class="step" :class="{ active: step === 1, completed: step > 1 }">
            <div class="step-number">{{ step > 1 ? '✓' : '1' }}</div>
            <span class="step-label">Security</span>
          </div>
          <div class="step-line" :class="{ active: step > 1 }"></div>
          <div class="step" :class="{ active: step === 2 }">
            <div class="step-number">2</div>
            <span class="step-label">Credentials</span>
          </div>
        </div>

        <!-- Error Alert -->
        <v-alert
          v-if="error"
          type="error"
          variant="tonal"
          closable
          class="mb-4"
          @click:close="error = null"
        >
          {{ error }}
        </v-alert>

        <!-- Step 1: Choose Auth Mode -->
        <div v-if="step === 1" class="wizard-step">
          <div class="section-label">How do you want to secure Sortarr?</div>
          <p class="section-hint">Choose whether to require login or allow open access.</p>

          <div class="auth-mode-options">
            <div
              class="auth-mode-option"
              :class="{ active: !authEnabled }"
              @click="authEnabled = false"
            >
              <v-icon size="32" class="mb-2">mdi-lock-open-variant</v-icon>
              <span class="option-title">No Authentication</span>
              <span class="option-desc">Anyone on your network can access Sortarr without logging in</span>
            </div>
            <div
              class="auth-mode-option"
              :class="{ active: authEnabled }"
              @click="authEnabled = true"
            >
              <v-icon size="32" class="mb-2">mdi-shield-lock</v-icon>
              <span class="option-title">Password Protected</span>
              <span class="option-desc">Require username and password to access Sortarr</span>
            </div>
          </div>

          <div class="wizard-actions">
            <button class="btn-neon btn-full" @click="nextStep">
              Continue
              <v-icon end>mdi-arrow-right</v-icon>
            </button>
          </div>
        </div>

        <!-- Step 2: Create Credentials (only if auth enabled) -->
        <div v-if="step === 2" class="wizard-step">
          <template v-if="authEnabled">
            <div class="section-label">Create Admin Account</div>
            <p class="section-hint">Set up your administrator credentials.</p>

            <v-form ref="form" v-model="formValid" @submit.prevent="completeSetup">
              <v-text-field
                v-model="username"
                label="Username"
                :rules="usernameRules"
                prepend-inner-icon="mdi-account"
                variant="outlined"
                class="neon-input mb-4"
                autocomplete="username"
              />

              <v-text-field
                v-model="password"
                label="Password"
                :type="showPassword ? 'text' : 'password'"
                :rules="passwordRules"
                prepend-inner-icon="mdi-lock"
                :append-inner-icon="showPassword ? 'mdi-eye-off' : 'mdi-eye'"
                @click:append-inner="showPassword = !showPassword"
                variant="outlined"
                class="neon-input mb-4"
                autocomplete="new-password"
              />

              <v-text-field
                v-model="confirmPassword"
                label="Confirm Password"
                :type="showPassword ? 'text' : 'password'"
                :rules="confirmPasswordRules"
                prepend-inner-icon="mdi-lock-check"
                variant="outlined"
                class="neon-input mb-6"
                autocomplete="new-password"
              />

              <div class="wizard-actions">
                <button type="button" class="btn-text" @click="step = 1">
                  <v-icon start>mdi-arrow-left</v-icon>
                  Back
                </button>
                <button
                  type="submit"
                  class="btn-neon"
                  :disabled="!formValid || loading"
                >
                  <v-progress-circular
                    v-if="loading"
                    indeterminate
                    size="20"
                    width="2"
                    class="mr-2"
                  />
                  <v-icon v-else start>mdi-check</v-icon>
                  {{ loading ? 'Setting up...' : 'Complete Setup' }}
                </button>
              </div>
            </v-form>
          </template>

          <template v-else>
            <div class="section-label">Confirm Setup</div>
            <p class="section-hint">
              You've chosen to run Sortarr without authentication.
              Anyone on your network will be able to access it.
            </p>

            <div class="confirm-box">
              <v-icon size="48" color="warning" class="mb-3">mdi-alert-circle</v-icon>
              <p>Are you sure you want to continue without password protection?</p>
              <p class="text-caption">You can enable authentication later in Settings.</p>
            </div>

            <div class="wizard-actions">
              <button type="button" class="btn-text" @click="step = 1">
                <v-icon start>mdi-arrow-left</v-icon>
                Back
              </button>
              <button
                class="btn-neon"
                :disabled="loading"
                @click="completeSetup"
              >
                <v-progress-circular
                  v-if="loading"
                  indeterminate
                  size="20"
                  width="2"
                  class="mr-2"
                />
                <v-icon v-else start>mdi-check</v-icon>
                {{ loading ? 'Setting up...' : 'Complete Setup' }}
              </button>
            </div>
          </template>
        </div>
      </div>

      <!-- Footer -->
      <div class="setup-footer">
        <span>Sortarr - Media Organization</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import SortarrLogo from '@/components/SortarrLogo.vue'
import api from '@/stores/api'

const router = useRouter()
const authStore = useAuthStore()

const step = ref(1)
const authEnabled = ref(true)
const form = ref()
const formValid = ref(false)
const username = ref('')
const password = ref('')
const confirmPassword = ref('')
const showPassword = ref(false)
const loading = ref(false)
const error = ref<string | null>(null)

const usernameRules = [
  (v: string) => !!v || 'Username is required',
  (v: string) => v.length >= 3 || 'Username must be at least 3 characters',
  (v: string) => v.length <= 100 || 'Username must be less than 100 characters',
  (v: string) => /^[a-zA-Z0-9_-]+$/.test(v) || 'Username can only contain letters, numbers, underscores, and hyphens',
]

const passwordRules = [
  (v: string) => !!v || 'Password is required',
  (v: string) => v.length >= 6 || 'Password must be at least 6 characters',
]

const confirmPasswordRules = computed(() => [
  (v: string) => !!v || 'Please confirm your password',
  (v: string) => v === password.value || 'Passwords do not match',
])

function nextStep() {
  step.value = 2
}

async function completeSetup() {
  error.value = null
  loading.value = true

  try {
    const payload: { auth_enabled: boolean; username?: string; password?: string } = {
      auth_enabled: authEnabled.value,
    }

    if (authEnabled.value) {
      payload.username = username.value
      payload.password = password.value
    }

    const response = await api.post('/auth/setup-wizard', payload)

    // If we got a token, store it
    if (response.data.token) {
      authStore.setToken(response.data.token)
      await authStore.fetchCurrentUser()
    }

    // Refresh setup status
    await authStore.checkSetupStatus()

    // Redirect to dashboard
    router.push('/')
  } catch (e: any) {
    error.value = e.response?.data?.detail || 'Setup failed. Please try again.'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.setup-view {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #0a0a14;
  background-image:
    radial-gradient(circle at 20% 80%, rgba(0, 240, 255, 0.05) 0%, transparent 50%),
    radial-gradient(circle at 80% 20%, rgba(255, 0, 255, 0.05) 0%, transparent 50%);
  padding: 20px;
}

.setup-container {
  width: 100%;
  max-width: 520px;
}

.setup-card {
  border-radius: 20px;
  padding: 40px;
}

.setup-logo {
  display: flex;
  justify-content: center;
  margin-bottom: 24px;
}

.setup-title {
  font-size: 1.75rem;
  font-weight: 700;
  color: #e0e0f0;
  text-align: center;
  margin-bottom: 8px;
}

.setup-subtitle {
  font-size: 0.9375rem;
  color: rgba(224, 224, 240, 0.5);
  text-align: center;
  margin-bottom: 24px;
}

/* Setup Steps */
.setup-steps {
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 32px;
}

.step {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.step-number {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.3);
  border: 2px solid rgba(0, 240, 255, 0.3);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  font-size: 0.875rem;
  color: rgba(224, 224, 240, 0.5);
  transition: all 0.3s ease;
}

.step.active .step-number {
  background: linear-gradient(135deg, #00f0ff 0%, #00a8ff 100%);
  border-color: #00f0ff;
  color: #0a0a14;
}

.step.completed .step-number {
  background: rgba(0, 255, 136, 0.2);
  border-color: #00ff88;
  color: #00ff88;
}

.step-label {
  font-size: 0.75rem;
  color: rgba(224, 224, 240, 0.5);
}

.step.active .step-label {
  color: #00f0ff;
}

.step.completed .step-label {
  color: #00ff88;
}

.step-line {
  width: 60px;
  height: 2px;
  background: rgba(0, 240, 255, 0.2);
  margin: 0 16px;
  margin-bottom: 24px;
  transition: background 0.3s ease;
}

.step-line.active {
  background: linear-gradient(90deg, #00ff88, #00f0ff);
}

/* Wizard Step */
.wizard-step {
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.section-label {
  font-size: 1.125rem;
  font-weight: 600;
  color: #e0e0f0;
  margin-bottom: 8px;
  text-align: center;
}

.section-hint {
  font-size: 0.875rem;
  color: rgba(224, 224, 240, 0.5);
  text-align: center;
  margin-bottom: 24px;
}

/* Auth Mode Options */
.auth-mode-options {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  margin-bottom: 24px;
}

.auth-mode-option {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 24px 16px;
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
  font-size: 0.9375rem;
  font-weight: 600;
  color: #e0e0f0;
  margin-bottom: 8px;
}

.auth-mode-option .option-desc {
  font-size: 0.75rem;
  color: rgba(224, 224, 240, 0.5);
  line-height: 1.4;
}

.auth-mode-option.active .option-title {
  color: #00f0ff;
}

/* Confirm Box */
.confirm-box {
  text-align: center;
  padding: 24px;
  background: rgba(255, 184, 0, 0.1);
  border: 1px solid rgba(255, 184, 0, 0.3);
  border-radius: 12px;
  margin-bottom: 24px;
}

.confirm-box p {
  color: rgba(224, 224, 240, 0.8);
  margin-bottom: 8px;
}

.confirm-box .text-caption {
  color: rgba(224, 224, 240, 0.5);
  font-size: 0.75rem;
}

/* Wizard Actions */
.wizard-actions {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}

.wizard-actions .btn-neon {
  flex: 1;
}

/* Buttons */
.btn-neon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 14px 24px;
  border-radius: 10px;
  border: none;
  background: linear-gradient(135deg, #00f0ff 0%, #00a8ff 100%);
  color: #0a0a14;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-neon:hover:not(:disabled) {
  box-shadow: 0 0 30px rgba(0, 240, 255, 0.4);
  transform: translateY(-2px);
}

.btn-neon:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-full {
  width: 100%;
}

.btn-text {
  padding: 14px 20px;
  border-radius: 10px;
  border: none;
  background: transparent;
  color: rgba(224, 224, 240, 0.6);
  font-size: 1rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.btn-text:hover {
  color: #e0e0f0;
  background: rgba(255, 255, 255, 0.05);
}

.setup-footer {
  text-align: center;
  margin-top: 24px;
  color: rgba(224, 224, 240, 0.3);
  font-size: 0.8125rem;
}

/* Neon Input Styles */
:deep(.neon-input .v-field) {
  background: rgba(0, 0, 0, 0.3);
  border: 1px solid rgba(0, 240, 255, 0.2);
  border-radius: 10px;
}

:deep(.neon-input .v-field:hover) {
  border-color: rgba(0, 240, 255, 0.4);
}

:deep(.neon-input .v-field--focused) {
  border-color: #00f0ff;
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.2);
}

:deep(.neon-input .v-field__outline) {
  display: none;
}

:deep(.neon-input input) {
  color: #e0e0f0;
}

:deep(.neon-input .v-label) {
  color: rgba(224, 224, 240, 0.6);
}

/* Responsive */
@media (max-width: 500px) {
  .auth-mode-options {
    grid-template-columns: 1fr;
  }

  .setup-card {
    padding: 24px;
  }
}
</style>
