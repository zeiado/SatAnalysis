/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: '#0f1117',
        card: '#1a1d27',
        accent: '#00d4aa',
        'accent-dim': '#00a887',
        border: '#2a2d3a',
        muted: '#6b7280',
      },
    },
  },
  plugins: [],
}
