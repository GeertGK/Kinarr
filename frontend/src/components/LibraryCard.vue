<template>
  <v-card>
    <v-card-title class="d-flex justify-space-between align-center">
      <span>{{ item.name }}</span>
      <v-chip size="small" :color="item.item_type === 'movie' ? 'purple' : 'blue'">
        {{ item.item_type === 'movie' ? 'Movie' : 'TV Show' }}
      </v-chip>
    </v-card-title>
    <v-card-subtitle v-if="item.year">
      {{ item.year }}
    </v-card-subtitle>
    <v-card-text>
      <div v-if="item.description" class="text-grey-darken-1 mb-2">
        {{ item.description }}
      </div>
      <div class="text-grey-darken-1 text-truncate">
        <v-icon size="small">mdi-folder</v-icon>
        {{ item.destination_path }}
      </div>

      <div v-if="item.regex_patterns && item.regex_patterns.length > 0" class="mt-2">
        <v-chip
          v-for="(pattern, idx) in item.regex_patterns.slice(0, 2)"
          :key="idx"
          size="x-small"
          class="mr-1"
        >
          {{ pattern.length > 20 ? pattern.substring(0, 20) + '...' : pattern }}
        </v-chip>
        <v-chip v-if="item.regex_patterns.length > 2" size="x-small">
          +{{ item.regex_patterns.length - 2 }}
        </v-chip>
      </div>

      <v-divider class="my-3" />
      <div class="d-flex justify-space-between">
        <span>
          <v-icon size="small">mdi-file-video</v-icon>
          {{ item.file_count }} files
        </span>
        <span v-if="item.item_type === 'tv_show'">
          <v-icon size="small">mdi-folder-multiple</v-icon>
          {{ item.seasons?.length || 0 }} seasons
        </span>
        <span v-if="item.pending_count > 0" class="text-warning">
          <v-icon size="small" color="warning">mdi-clock-alert</v-icon>
          {{ item.pending_count }} pending
        </span>
      </div>
    </v-card-text>
    <v-card-actions>
      <v-btn :to="'/library/' + item.id" variant="text">
        View
      </v-btn>
      <v-spacer />
      <v-btn icon size="small" @click="$emit('edit', item)">
        <v-icon>mdi-pencil</v-icon>
      </v-btn>
      <v-btn icon size="small" color="error" @click="$emit('delete', item)">
        <v-icon>mdi-delete</v-icon>
      </v-btn>
    </v-card-actions>
  </v-card>
</template>

<script setup lang="ts">
defineProps<{
  item: {
    id: number
    name: string
    item_type: string
    year?: number
    description?: string
    destination_path: string
    regex_patterns?: string[]
    file_count: number
    seasons?: any[]
    pending_count: number
  }
}>()

defineEmits<{
  edit: [item: any]
  delete: [item: any]
}>()
</script>
