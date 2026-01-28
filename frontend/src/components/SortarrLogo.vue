<template>
  <div class="logo-container" :class="{ 'logo-collapsed': collapsed }">
    <svg
      v-if="!collapsed"
      viewBox="0 0 200 50"
      class="logo-full"
      xmlns="http://www.w3.org/2000/svg"
    >
      <defs>
        <!-- Chrome gradient for text -->
        <linearGradient id="chromeGradient" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" style="stop-color:#ffffff" />
          <stop offset="25%" style="stop-color:#c0c0c0" />
          <stop offset="50%" style="stop-color:#ffffff" />
          <stop offset="75%" style="stop-color:#a0a0a0" />
          <stop offset="100%" style="stop-color:#e0e0e0" />
        </linearGradient>

        <!-- Neon cyan glow -->
        <filter id="neonGlow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="2" result="coloredBlur"/>
          <feMerge>
            <feMergeNode in="coloredBlur"/>
            <feMergeNode in="SourceGraphic"/>
          </feMerge>
        </filter>

        <!-- Stronger glow for icon -->
        <filter id="iconGlow" x="-100%" y="-100%" width="300%" height="300%">
          <feGaussianBlur stdDeviation="3" result="coloredBlur"/>
          <feMerge>
            <feMergeNode in="coloredBlur"/>
            <feMergeNode in="coloredBlur"/>
            <feMergeNode in="SourceGraphic"/>
          </feMerge>
        </filter>

        <!-- Magenta to cyan gradient -->
        <linearGradient id="neonGradient" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" style="stop-color:#ff00ff" />
          <stop offset="100%" style="stop-color:#00f0ff" />
        </linearGradient>

        <!-- Scanline pattern -->
        <pattern id="scanlines" patternUnits="userSpaceOnUse" width="4" height="4">
          <line x1="0" y1="0" x2="4" y2="0" stroke="rgba(0,0,0,0.1)" stroke-width="1"/>
        </pattern>
      </defs>

      <!-- Retro grid/sun backdrop (subtle) -->
      <g opacity="0.3">
        <circle cx="25" cy="25" r="18" fill="url(#neonGradient)" filter="url(#iconGlow)" opacity="0.4"/>
        <line x1="7" y1="32" x2="43" y2="32" stroke="#ff00ff" stroke-width="0.5" opacity="0.6"/>
        <line x1="5" y1="36" x2="45" y2="36" stroke="#ff00ff" stroke-width="0.5" opacity="0.5"/>
        <line x1="3" y1="40" x2="47" y2="40" stroke="#ff00ff" stroke-width="0.5" opacity="0.4"/>
      </g>

      <!-- Film reel / media icon -->
      <g filter="url(#iconGlow)">
        <circle cx="25" cy="22" r="12" fill="none" stroke="#00f0ff" stroke-width="2"/>
        <circle cx="25" cy="22" r="4" fill="#00f0ff"/>
        <circle cx="25" cy="11" r="2" fill="#00f0ff"/>
        <circle cx="25" cy="33" r="2" fill="#00f0ff"/>
        <circle cx="14" cy="22" r="2" fill="#00f0ff"/>
        <circle cx="36" cy="22" r="2" fill="#00f0ff"/>
      </g>

      <!-- SORTARR text -->
      <text
        x="55"
        y="35"
        font-family="'Segoe UI', Arial, sans-serif"
        font-size="28"
        font-weight="700"
        letter-spacing="3"
        fill="url(#chromeGradient)"
        filter="url(#neonGlow)"
      >
        SORTARR
      </text>

      <!-- Underline accent -->
      <line x1="55" y1="42" x2="195" y2="42" stroke="url(#neonGradient)" stroke-width="2" filter="url(#neonGlow)"/>
    </svg>

    <!-- Collapsed icon only -->
    <svg
      v-else
      viewBox="0 0 50 50"
      class="logo-icon"
      xmlns="http://www.w3.org/2000/svg"
    >
      <defs>
        <filter id="iconGlowSmall" x="-100%" y="-100%" width="300%" height="300%">
          <feGaussianBlur stdDeviation="2" result="coloredBlur"/>
          <feMerge>
            <feMergeNode in="coloredBlur"/>
            <feMergeNode in="coloredBlur"/>
            <feMergeNode in="SourceGraphic"/>
          </feMerge>
        </filter>
        <linearGradient id="neonGradientSmall" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" style="stop-color:#ff00ff" />
          <stop offset="100%" style="stop-color:#00f0ff" />
        </linearGradient>
      </defs>

      <!-- Glow backdrop -->
      <circle cx="25" cy="25" r="20" fill="url(#neonGradientSmall)" opacity="0.2" filter="url(#iconGlowSmall)"/>

      <!-- Film reel icon -->
      <g filter="url(#iconGlowSmall)">
        <circle cx="25" cy="25" r="14" fill="none" stroke="#00f0ff" stroke-width="2.5"/>
        <circle cx="25" cy="25" r="5" fill="#00f0ff"/>
        <circle cx="25" cy="12" r="2.5" fill="#00f0ff"/>
        <circle cx="25" cy="38" r="2.5" fill="#00f0ff"/>
        <circle cx="12" cy="25" r="2.5" fill="#00f0ff"/>
        <circle cx="38" cy="25" r="2.5" fill="#00f0ff"/>
      </g>
    </svg>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  collapsed?: boolean
}>()
</script>

<style scoped>
.logo-container {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  transition: all 0.3s ease;
}

.logo-collapsed {
  padding: 12px;
}

.logo-full {
  width: 180px;
  height: 45px;
}

.logo-icon {
  width: 40px;
  height: 40px;
}

/* Subtle animation on hover */
.logo-container:hover .logo-full,
.logo-container:hover .logo-icon {
  filter: brightness(1.1);
}

/* Pulsing glow animation */
@keyframes pulse-glow {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.8; }
}

.logo-icon {
  animation: pulse-glow 3s ease-in-out infinite;
}
</style>
