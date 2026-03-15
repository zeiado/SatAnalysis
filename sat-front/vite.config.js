import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    // Allow mapbox-gl to resolve its browser bundle correctly
    mainFields: ['browser', 'module', 'main'],
  },
  optimizeDeps: {
    // Force Vite to pre-bundle these CJS modules
    include: ['mapbox-gl'],
  },
})
