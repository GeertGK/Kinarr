<template>
  <div class="login-view">
    <div class="login-container">
      <div class="login-card glass">
        <!-- Logo -->
        <div class="login-logo">
          <SortarrLogo :collapsed="false" />
        </div>

        <h1 class="login-title">Welcome Back</h1>
        <p class="login-subtitle">Sign in to continue to Sortarr</p>

        <!-- Error Alert -->
        <v-alert
          v-if="authStore.error"
          type="error"
          variant="tonal"
          closable
          class="mb-4"
          @click:close="authStore.error = null"
        >
          {{ authStore.error }}
        </v-alert>

        <!-- Login Form -->
        <v-form ref="form" v-model="formValid" @submit.prevent="handleLogin">
          <v-text-field
            v-model="username"
            label="Username"
            :rules="[v => !!v || 'Username is required']"
            prepend-inner-icon="mdi-account"
            variant="outlined"
            class="neon-input mb-4"
            autocomplete="username"
          />

          <v-text-field
            v-model="password"
            label="Password"
            :type="showPassword ? 'text' : 'password'"
            :rules="[v => !!v || 'Password is required']"
            prepend-inner-icon="mdi-lock"
            :append-inner-icon="showPassword ? 'mdi-eye-off' : 'mdi-eye'"
            @click:append-inner="showPassword = !showPassword"
            variant="outlined"
            class="neon-input mb-6"
            autocomplete="current-password"
          />

          <button
            type="submit"
            class="btn-neon btn-full"
            :disabled="!formValid || authStore.loading"
          >
            <v-progress-circular
              v-if="authStore.loading"
              indeterminate
              size="20"
              width="2"
              class="mr-2"
            />
            <v-icon v-else start>mdi-login</v-icon>
            {{ authStore.loading ? 'Signing in...' : 'Sign In' }}
          </button>
        </v-form>
      </div>

      <!-- Footer -->
      <div class="login-footer">
        <span>Sortarr - Media Organization</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import SortarrLogo from '@/components/SortarrLogo.vue'

const router = useRouter()
const authStore = useAuthStore()

const form = ref()
const formValid = ref(false)
const username = ref('')
const password = ref('')
const showPassword = ref(false)

async function handleLogin() {
  if (!formValid.value) return

  const success = await authStore.login(username.value, password.value)
  if (success) {
    router.push('/')
  }
}
</script>

<style scoped>
.login-view {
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

.login-container {
  width: 100%;
  max-width: 420px;
}

.login-card {
  border-radius: 20px;
  padding: 40px;
}

.login-logo {
  display: flex;
  justify-content: center;
  margin-bottom: 24px;
}

.login-title {
  font-size: 1.75rem;
  font-weight: 700;
  color: #e0e0f0;
  text-align: center;
  margin-bottom: 8px;
}

.login-subtitle {
  font-size: 0.9375rem;
  color: rgba(224, 224, 240, 0.5);
  text-align: center;
  margin-bottom: 32px;
}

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

.login-footer {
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
</style>
