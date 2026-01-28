import 'vuetify/styles'
import '@mdi/font/css/materialdesignicons.css'
import { createVuetify } from 'vuetify'

// 80s Synthwave Theme
export default createVuetify({
  theme: {
    defaultTheme: 'synthwave',
    themes: {
      synthwave: {
        dark: true,
        colors: {
          background: '#0a0a14',
          surface: '#12121f',
          'surface-bright': '#1a1a2e',
          'surface-light': '#16162a',
          'surface-variant': '#1e1e35',
          'on-surface-variant': '#a8a8c0',
          primary: '#00f0ff',
          'primary-darken-1': '#00c8d4',
          secondary: '#ff00ff',
          'secondary-darken-1': '#cc00cc',
          accent: '#f700ff',
          error: '#ff4757',
          info: '#00f0ff',
          success: '#00ff88',
          warning: '#ffb800',
          'on-background': '#e0e0f0',
          'on-surface': '#e0e0f0',
          'on-primary': '#0a0a14',
          'on-secondary': '#0a0a14',
        },
        variables: {
          'border-color': '#2a2a45',
          'border-opacity': 0.3,
          'high-emphasis-opacity': 0.95,
          'medium-emphasis-opacity': 0.70,
          'disabled-opacity': 0.38,
          'idle-opacity': 0.04,
          'hover-opacity': 0.08,
          'focus-opacity': 0.12,
          'selected-opacity': 0.12,
          'activated-opacity': 0.12,
          'pressed-opacity': 0.16,
          'dragged-opacity': 0.08,
          'theme-kbd': '#1a1a2e',
          'theme-on-kbd': '#e0e0f0',
          'theme-code': '#1a1a2e',
          'theme-on-code': '#00f0ff',
        },
      },
    },
  },
  defaults: {
    VCard: {
      elevation: 0,
      rounded: 'lg',
    },
    VBtn: {
      variant: 'flat',
      rounded: 'lg',
    },
    VTextField: {
      variant: 'outlined',
      density: 'comfortable',
      rounded: 'lg',
    },
    VSelect: {
      variant: 'outlined',
      density: 'comfortable',
      rounded: 'lg',
    },
    VTextarea: {
      variant: 'outlined',
      density: 'comfortable',
      rounded: 'lg',
    },
    VChip: {
      rounded: 'lg',
    },
  },
})
