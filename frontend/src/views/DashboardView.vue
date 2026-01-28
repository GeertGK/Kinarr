<template>
  <div class="dashboard">
    <!-- Hero Section with Featured Item -->
    <section v-if="featuredItem" class="hero-section">
      <div
        class="hero-backdrop"
        :style="{ backgroundImage: featuredItem.backdrop_path ? `url(/api/library/${featuredItem.id}/images/backdrop)` : 'linear-gradient(135deg, #1a1a2e 0%, #0a0a14 100%)' }"
      >
        <div class="hero-gradient"></div>
        <div class="hero-content">
          <span class="hero-badge badge-status" :class="featuredItem.item_type === 'movie' ? 'badge-movie' : 'badge-tv'">
            {{ featuredItem.item_type === 'movie' ? 'Movie' : 'TV Show' }}
          </span>
          <h1 class="hero-title">{{ featuredItem.name }}</h1>
          <div class="hero-meta">
            <span v-if="featuredItem.year">{{ featuredItem.year }}</span>
            <span v-if="featuredItem.seasons?.length">{{ featuredItem.seasons.length }} Seasons</span>
            <span>{{ featuredItem.file_count }} Files</span>
          </div>
          <p v-if="featuredItem.description" class="hero-description">
            {{ featuredItem.description }}
          </p>
          <div class="hero-actions">
            <router-link :to="`/library/${featuredItem.id}`" class="btn-neon">
              <v-icon start>mdi-play</v-icon>
              View Details
            </router-link>
            <button class="btn-neon-outline" @click="selectRandomFeatured">
              <v-icon start>mdi-shuffle</v-icon>
              Random
            </button>
          </div>
        </div>
        <div class="hero-poster" v-if="featuredItem.cover_path">
          <img :src="`/api/library/${featuredItem.id}/images/cover?t=${Date.now()}`" :alt="featuredItem.name" />
        </div>
      </div>
    </section>

    <!-- Quick Stats -->
    <section class="stats-section">
      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-icon">
            <v-icon size="32" color="primary">mdi-file-video</v-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ stats?.total_files ?? 0 }}</div>
            <div class="stat-label">{{ $t('dashboard.stats.totalFiles') }}</div>
          </div>
        </div>

        <div class="stat-card">
          <div class="stat-icon">
            <v-icon size="32" color="secondary">mdi-database</v-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ formatSize(stats?.total_size ?? 0) }}</div>
            <div class="stat-label">{{ $t('dashboard.stats.totalSize') }}</div>
          </div>
        </div>

        <div class="stat-card">
          <div class="stat-icon">
            <v-icon size="32" color="success">mdi-clock-check</v-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ stats?.recent_count ?? 0 }}</div>
            <div class="stat-label">{{ $t('dashboard.stats.recentFiles') }}</div>
          </div>
        </div>

        <router-link to="/pending" class="stat-card stat-card-clickable">
          <div class="stat-icon">
            <v-icon size="32" color="warning">mdi-clock-alert</v-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ stats?.pending_files ?? 0 }}</div>
            <div class="stat-label">{{ $t('dashboard.stats.pendingFiles') }}</div>
          </div>
          <v-icon class="stat-arrow">mdi-chevron-right</v-icon>
        </router-link>
      </div>
    </section>

    <!-- AI Usage Section -->
    <section v-if="aiStats && aiStats.total_requests > 0" class="content-section">
      <div class="section-header">
        <h2 class="section-title">
          <v-icon class="mr-2">mdi-robot</v-icon>
          {{ $t('dashboard.aiUsage') }}
        </h2>
        <router-link to="/settings" class="section-link">
          {{ $t('dashboard.viewSettings') }} <v-icon size="18">mdi-chevron-right</v-icon>
        </router-link>
      </div>

      <div class="ai-usage-card glass">
        <div class="ai-stats-row">
          <div class="ai-stat">
            <div class="ai-stat-value">{{ aiStats.total_requests }}</div>
            <div class="ai-stat-label">{{ $t('dashboard.aiRequests') }}</div>
          </div>
          <div class="ai-stat">
            <div class="ai-stat-value">{{ formatTokens(aiStats.total_tokens) }}</div>
            <div class="ai-stat-label">{{ $t('dashboard.aiTokens') }}</div>
          </div>
          <div class="ai-stat cost">
            <div class="ai-stat-value">${{ aiStats.total_cost.toFixed(4) }}</div>
            <div class="ai-stat-label">{{ $t('dashboard.aiCost') }}</div>
          </div>
          <div class="ai-stat" :class="aiStats.success_rate >= 95 ? 'success' : 'warning'">
            <div class="ai-stat-value">{{ aiStats.success_rate.toFixed(0) }}%</div>
            <div class="ai-stat-label">{{ $t('dashboard.aiSuccessRate') }}</div>
          </div>
        </div>

        <div class="ai-recent" v-if="aiStats.recent_requests?.length">
          <div class="ai-recent-header">{{ $t('dashboard.recentAIRequests') }}</div>
          <div class="ai-recent-list">
            <div
              v-for="req in aiStats.recent_requests.slice(0, 5)"
              :key="req.id"
              class="ai-recent-item"
              :class="{ error: !req.success }"
            >
              <v-icon v-if="req.success" size="16" color="success">mdi-check-circle</v-icon>
              <v-icon v-else size="16" color="error">mdi-alert-circle</v-icon>
              <span class="ai-recent-type">{{ req.request_type }}</span>
              <span class="ai-recent-file" :title="req.filename || ''">
                {{ truncateFilename(req.filename, 40) }}
              </span>
              <span class="ai-recent-cost">${{ req.cost.toFixed(5) }}</span>
              <span class="ai-recent-time">{{ formatRecentTime(req.created_at) }}</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- TV Shows Row -->
    <section v-if="tvShows.length > 0" class="content-section">
      <div class="section-header">
        <h2 class="section-title">TV Shows</h2>
        <router-link to="/library" class="section-link">
          View All <v-icon size="18">mdi-chevron-right</v-icon>
        </router-link>
      </div>
      <div class="scroll-container">
        <PosterCard
          v-for="item in tvShows"
          :key="item.id"
          :item="item"
          @click="$router.push(`/library/${item.id}`)"
        />
      </div>
    </section>

    <!-- Movies Row -->
    <section v-if="movies.length > 0" class="content-section">
      <div class="section-header">
        <h2 class="section-title">Movies</h2>
        <router-link to="/library" class="section-link">
          View All <v-icon size="18">mdi-chevron-right</v-icon>
        </router-link>
      </div>
      <div class="scroll-container">
        <PosterCard
          v-for="item in movies"
          :key="item.id"
          :item="item"
          @click="$router.push(`/library/${item.id}`)"
        />
      </div>
    </section>

    <!-- Recent Activity -->
    <section v-if="recentFiles.length > 0" class="content-section">
      <div class="section-header">
        <h2 class="section-title">{{ $t('dashboard.recentActivity') }}</h2>
        <router-link to="/files" class="section-link">
          View All <v-icon size="18">mdi-chevron-right</v-icon>
        </router-link>
      </div>
      <div class="activity-grid">
        <div
          v-for="file in recentFiles"
          :key="file.id"
          class="activity-card glass"
        >
          <div class="activity-icon">
            <v-icon size="24">mdi-file-video</v-icon>
          </div>
          <div class="activity-info">
            <div class="activity-title">{{ file.new_filename || file.original_filename }}</div>
            <div class="activity-meta">
              <span class="activity-library">{{ file.library_item_name }}</span>
              <span class="activity-date">{{ formatDate(file.processed_at) }}</span>
            </div>
          </div>
          <span class="badge-status badge-processed">Processed</span>
        </div>
      </div>
    </section>

    <!-- Empty State -->
    <section v-if="libraryStore.items.length === 0 && !loading" class="empty-state">
      <div class="empty-content">
        <v-icon size="80" color="primary" class="mb-4">mdi-movie-open</v-icon>
        <h2>Welcome to Sortarr</h2>
        <p>Start by adding your first movie or TV show to your library.</p>
        <router-link to="/library" class="btn-neon mt-4">
          <v-icon start>mdi-plus</v-icon>
          Add to Library
        </router-link>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useLibraryStore, type LibraryItem } from '@/stores/library'
import { useSettingsStore, type AIStats } from '@/stores/settings'
import api from '@/stores/api'
import PosterCard from '@/components/PosterCard.vue'

const libraryStore = useLibraryStore()
const settingsStore = useSettingsStore()

const stats = ref<{
  total_files: number
  pending_files: number
  total_size: number
  recent_count: number
} | null>(null)

const recentFiles = ref<any[]>([])
const aiStats = ref<AIStats | null>(null)
const loading = ref(true)
const featuredItem = ref<LibraryItem | null>(null)

const tvShows = computed(() => libraryStore.items.filter(i => i.item_type === 'tv_show'))
const movies = computed(() => libraryStore.items.filter(i => i.item_type === 'movie'))

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`
  return `${(bytes / 1024 ** 3).toFixed(1)} GB`
}

function formatDate(dateStr: string | null): string {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  const now = new Date()
  const diffMs = now.getTime() - date.getTime()
  const diffMins = Math.floor(diffMs / 60000)
  const diffHours = Math.floor(diffMs / 3600000)
  const diffDays = Math.floor(diffMs / 86400000)

  if (diffMins < 1) return 'Just now'
  if (diffMins < 60) return `${diffMins}m ago`
  if (diffHours < 24) return `${diffHours}h ago`
  if (diffDays < 7) return `${diffDays}d ago`
  return date.toLocaleDateString()
}

function formatTokens(tokens: number): string {
  if (tokens >= 1000000) return `${(tokens / 1000000).toFixed(1)}M`
  if (tokens >= 1000) return `${(tokens / 1000).toFixed(1)}K`
  return tokens.toString()
}

function formatRecentTime(dateStr: string): string {
  const date = new Date(dateStr)
  const now = new Date()
  const diffMs = now.getTime() - date.getTime()
  const diffMins = Math.floor(diffMs / 60000)
  const diffHours = Math.floor(diffMs / 3600000)

  if (diffMins < 1) return 'now'
  if (diffMins < 60) return `${diffMins}m`
  if (diffHours < 24) return `${diffHours}h`
  return date.toLocaleDateString()
}

function truncateFilename(filename: string | null, maxLen: number = 30): string {
  if (!filename) return '-'
  if (filename.length <= maxLen) return filename
  return filename.substring(0, maxLen - 3) + '...'
}

function selectRandomFeatured() {
  const items = libraryStore.items.filter(i => i.backdrop_path || i.cover_path)
  if (items.length > 0) {
    const randomIndex = Math.floor(Math.random() * items.length)
    featuredItem.value = items[randomIndex]
  } else if (libraryStore.items.length > 0) {
    const randomIndex = Math.floor(Math.random() * libraryStore.items.length)
    featuredItem.value = libraryStore.items[randomIndex]
  }
}

async function fetchStats() {
  try {
    const response = await api.get('/files/stats/summary')
    stats.value = response.data
  } catch (e) {
    console.error('Failed to fetch stats', e)
  }
}

async function fetchRecentFiles() {
  try {
    const response = await api.get('/files', {
      params: { status_filter: 'processed', limit: 6, sort_by: 'processed_at', sort_order: 'desc' }
    })
    recentFiles.value = response.data.items
  } catch (e) {
    console.error('Failed to fetch recent files', e)
  }
}

async function fetchAIStats() {
  try {
    aiStats.value = await settingsStore.fetchAIStats(30)
  } catch (e) {
    console.error('Failed to fetch AI stats', e)
  }
}

onMounted(async () => {
  loading.value = true
  await Promise.all([
    fetchStats(),
    fetchRecentFiles(),
    fetchAIStats(),
    libraryStore.fetch()
  ])
  selectRandomFeatured()
  loading.value = false
})
</script>

<style scoped>
.dashboard {
  min-height: 100%;
}

/* ===== Hero Section ===== */
.hero-section {
  position: relative;
  margin: -73px -32px 0;
  padding-top: 73px;
}

.hero-backdrop {
  position: relative;
  min-height: 550px;
  background-size: cover;
  background-position: center top;
  display: flex;
  align-items: flex-end;
}

.hero-gradient {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(180deg, rgba(10, 10, 20, 0.3) 0%, rgba(10, 10, 20, 0.6) 50%, #0a0a14 100%),
    linear-gradient(90deg, rgba(10, 10, 20, 0.95) 0%, rgba(10, 10, 20, 0.5) 40%, transparent 70%);
}

.hero-content {
  position: relative;
  z-index: 1;
  padding: 60px 48px;
  max-width: 600px;
}

.hero-badge {
  display: inline-block;
  margin-bottom: 16px;
}

.hero-title {
  font-size: 3rem;
  font-weight: 700;
  color: #fff;
  margin: 0 0 16px;
  line-height: 1.1;
  text-shadow: 0 2px 20px rgba(0, 0, 0, 0.5);
}

.hero-meta {
  display: flex;
  gap: 16px;
  color: rgba(255, 255, 255, 0.7);
  font-size: 0.875rem;
  margin-bottom: 16px;
}

.hero-meta span {
  display: flex;
  align-items: center;
  gap: 4px;
}

.hero-description {
  color: rgba(255, 255, 255, 0.8);
  font-size: 1rem;
  line-height: 1.6;
  margin-bottom: 24px;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.hero-actions {
  display: flex;
  gap: 12px;
}

.hero-poster {
  position: absolute;
  right: 80px;
  bottom: 60px;
  width: 220px;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);
  z-index: 1;
}

.hero-poster img {
  width: 100%;
  display: block;
}

/* ===== Stats Section ===== */
.stats-section {
  padding: 32px;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 20px;
}

.stat-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px 24px;
  text-decoration: none;
}

.stat-card-clickable {
  cursor: pointer;
}

.stat-card-clickable:hover {
  transform: translateY(-2px);
}

.stat-icon {
  width: 56px;
  height: 56px;
  border-radius: 14px;
  background: rgba(0, 240, 255, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
}

.stat-info {
  flex: 1;
}

.stat-arrow {
  color: rgba(224, 224, 240, 0.4);
  transition: transform 0.2s ease;
}

.stat-card-clickable:hover .stat-arrow {
  transform: translateX(4px);
  color: #00f0ff;
}

/* ===== Content Sections ===== */
.content-section {
  padding: 0 32px 32px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.section-link {
  color: rgba(224, 224, 240, 0.6);
  text-decoration: none;
  font-size: 0.875rem;
  display: flex;
  align-items: center;
  gap: 4px;
  transition: color 0.2s ease;
}

.section-link:hover {
  color: #00f0ff;
}

/* ===== Activity Grid ===== */
.activity-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(400px, 1fr));
  gap: 16px;
}

.activity-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px 20px;
  border-radius: 12px;
  transition: all 0.2s ease;
}

.activity-card:hover {
  background: rgba(0, 240, 255, 0.05);
  border-color: rgba(0, 240, 255, 0.2);
}

.activity-icon {
  width: 44px;
  height: 44px;
  border-radius: 10px;
  background: rgba(0, 240, 255, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #00f0ff;
}

.activity-info {
  flex: 1;
  min-width: 0;
}

.activity-title {
  font-weight: 500;
  color: #e0e0f0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.activity-meta {
  display: flex;
  gap: 12px;
  font-size: 0.8rem;
  color: rgba(224, 224, 240, 0.5);
  margin-top: 4px;
}

.activity-library {
  color: #00f0ff;
}

/* ===== AI Usage Section ===== */
.ai-usage-card {
  border-radius: 16px;
  overflow: hidden;
}

.ai-stats-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 24px;
  padding: 24px;
}

.ai-stat {
  text-align: center;
}

.ai-stat-value {
  font-size: 1.75rem;
  font-weight: 700;
  color: #00f0ff;
}

.ai-stat.cost .ai-stat-value {
  color: #ff88ff;
}

.ai-stat.success .ai-stat-value {
  color: #00ff88;
}

.ai-stat.warning .ai-stat-value {
  color: #ffb800;
}

.ai-stat-label {
  font-size: 0.8rem;
  color: rgba(224, 224, 240, 0.5);
  margin-top: 4px;
}

.ai-recent {
  border-top: 1px solid rgba(0, 240, 255, 0.1);
  padding: 16px 24px;
}

.ai-recent-header {
  font-size: 0.8rem;
  font-weight: 600;
  color: rgba(224, 224, 240, 0.6);
  margin-bottom: 12px;
  text-transform: uppercase;
}

.ai-recent-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ai-recent-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 12px;
  border-radius: 8px;
  background: rgba(0, 0, 0, 0.2);
  font-size: 0.8125rem;
}

.ai-recent-item:hover {
  background: rgba(0, 240, 255, 0.05);
}

.ai-recent-item.error {
  background: rgba(255, 100, 100, 0.05);
}

.ai-recent-type {
  color: #00f0ff;
  font-weight: 500;
  min-width: 100px;
}

.ai-recent-file {
  flex: 1;
  color: rgba(224, 224, 240, 0.8);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ai-recent-cost {
  color: #ff88ff;
  min-width: 80px;
  text-align: right;
}

.ai-recent-time {
  color: rgba(224, 224, 240, 0.5);
  min-width: 50px;
  text-align: right;
}

/* ===== Empty State ===== */
.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 60vh;
  padding: 48px;
}

.empty-content {
  text-align: center;
  max-width: 400px;
}

.empty-content h2 {
  font-size: 1.75rem;
  color: #e0e0f0;
  margin-bottom: 8px;
}

.empty-content p {
  color: rgba(224, 224, 240, 0.6);
  margin-bottom: 24px;
}

/* ===== Responsive ===== */
@media (max-width: 1200px) {
  .hero-poster {
    display: none;
  }

  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 960px) {
  .hero-section {
    margin: -73px -16px 0;
  }

  .hero-backdrop {
    min-height: 450px;
  }

  .hero-content {
    padding: 40px 24px;
  }

  .hero-title {
    font-size: 2.25rem;
  }

  .stats-section,
  .content-section {
    padding-left: 16px;
    padding-right: 16px;
  }

  .activity-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 600px) {
  .hero-backdrop {
    min-height: 380px;
  }

  .hero-title {
    font-size: 1.75rem;
  }

  .hero-actions {
    flex-direction: column;
  }

  .stats-grid {
    grid-template-columns: 1fr;
  }

  .ai-stats-row {
    grid-template-columns: repeat(2, 1fr);
    gap: 16px;
    padding: 16px;
  }

  .ai-stat-value {
    font-size: 1.25rem;
  }

  .ai-recent-item {
    flex-wrap: wrap;
    gap: 8px;
  }

  .ai-recent-type {
    min-width: auto;
  }

  .ai-recent-file {
    flex: 0 0 100%;
    order: 3;
  }
}
</style>
