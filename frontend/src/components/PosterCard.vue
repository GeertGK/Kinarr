<template>
  <div class="poster-card" @click="$emit('click')">
    <div class="poster-image">
      <img
        v-if="item.cover_path"
        :src="`/api/library/${item.id}/images/cover?t=${cacheKey}`"
        :alt="item.name"
        loading="lazy"
        @error="handleImageError"
      />
      <div v-else class="poster-placeholder">
        <v-icon size="48" color="grey">{{ item.item_type === 'movie' ? 'mdi-movie' : 'mdi-television' }}</v-icon>
      </div>

      <!-- Hover Overlay -->
      <div class="poster-overlay">
        <div class="overlay-content">
          <v-btn icon size="large" color="primary" class="play-btn">
            <v-icon size="32">mdi-play</v-icon>
          </v-btn>
          <div class="overlay-info">
            <span v-if="item.year" class="info-year">{{ item.year }}</span>
            <span class="info-count">{{ item.file_count }} files</span>
          </div>
        </div>
      </div>

      <!-- Type Badge -->
      <span class="type-badge" :class="item.item_type === 'movie' ? 'badge-movie' : 'badge-tv'">
        {{ item.item_type === 'movie' ? 'Movie' : 'TV' }}
      </span>

      <!-- Pending Badge -->
      <span v-if="item.pending_count > 0" class="pending-badge">
        {{ item.pending_count }}
      </span>
    </div>

    <div class="poster-info">
      <h3 class="poster-title">{{ item.name }}</h3>
      <p v-if="item.seasons?.length" class="poster-subtitle">
        {{ item.seasons.length }} Season{{ item.seasons.length > 1 ? 's' : '' }}
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'

const props = defineProps<{
  item: {
    id: number
    name: string
    item_type: string
    year?: number | null
    cover_path?: string | null
    file_count: number
    pending_count: number
    seasons?: any[]
  }
}>()

defineEmits<{
  click: []
}>()

const cacheKey = ref(Date.now())

function handleImageError(event: Event) {
  const img = event.target as HTMLImageElement
  img.style.display = 'none'
}
</script>

<style scoped>
.poster-card {
  flex-shrink: 0;
  width: 180px;
  cursor: pointer;
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.poster-card:hover {
  transform: scale(1.05);
}

.poster-card:hover .poster-overlay {
  opacity: 1;
}

.poster-card:hover .poster-image::after {
  opacity: 1;
}

.poster-image {
  position: relative;
  aspect-ratio: 2/3;
  border-radius: 12px;
  overflow: hidden;
  background: linear-gradient(135deg, #1a1a2e 0%, #12121f 100%);
}

.poster-image::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 12px;
  padding: 2px;
  background: linear-gradient(135deg, #00f0ff 0%, #ff00ff 100%);
  -webkit-mask:
    linear-gradient(#fff 0 0) content-box,
    linear-gradient(#fff 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
  opacity: 0;
  transition: opacity 0.3s ease;
  pointer-events: none;
}

.poster-image img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.3s ease;
}

.poster-card:hover .poster-image img {
  transform: scale(1.08);
}

.poster-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.poster-overlay {
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, transparent 0%, rgba(0, 0, 0, 0.9) 100%);
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  padding: 16px;
  opacity: 0;
  transition: opacity 0.3s ease;
}

.overlay-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}

.play-btn {
  background: linear-gradient(135deg, #00f0ff 0%, #00c8d4 100%) !important;
  box-shadow: 0 0 20px rgba(0, 240, 255, 0.4);
}

.overlay-info {
  display: flex;
  gap: 12px;
  font-size: 0.75rem;
  color: rgba(255, 255, 255, 0.8);
}

.type-badge {
  position: absolute;
  top: 8px;
  left: 8px;
  padding: 3px 8px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.badge-movie {
  background: linear-gradient(135deg, rgba(156, 39, 176, 0.9) 0%, rgba(123, 31, 162, 0.9) 100%);
  color: white;
}

.badge-tv {
  background: linear-gradient(135deg, rgba(0, 188, 212, 0.9) 0%, rgba(0, 151, 167, 0.9) 100%);
  color: white;
}

.pending-badge {
  position: absolute;
  top: 8px;
  right: 8px;
  min-width: 22px;
  height: 22px;
  padding: 0 6px;
  border-radius: 11px;
  background: linear-gradient(135deg, #ffb800 0%, #ff9500 100%);
  color: #0a0a14;
  font-size: 11px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

.poster-info {
  padding: 12px 4px 4px;
}

.poster-title {
  font-size: 0.9rem;
  font-weight: 600;
  color: #e0e0f0;
  margin: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.poster-subtitle {
  font-size: 0.75rem;
  color: rgba(224, 224, 240, 0.5);
  margin: 4px 0 0;
}
</style>
