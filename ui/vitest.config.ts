import react from '@vitejs/plugin-react'
import { playwright } from '@vitest/browser-playwright'
import { defineConfig } from 'vitest/config'

const LAYOUT_TESTS = 'tests/**/*.layout.test.tsx'

export default defineConfig({
  plugins: [react()],
  test: {
    projects: [
      {
        extends: true,
        test: {
          name: 'unit',
          environment: 'jsdom',
          include: ['tests/**/*.test.{ts,tsx}'],
          exclude: [LAYOUT_TESTS],
          setupFiles: ['tests/setup.ts'],
        },
      },
      {
        // Breakpoints need real CSS layout, which jsdom does not compute.
        extends: true,
        test: {
          name: 'layout',
          include: [LAYOUT_TESTS],
          browser: {
            enabled: true,
            headless: true,
            provider: playwright(),
            instances: [{ browser: 'chromium' }],
          },
        },
      },
    ],
  },
})
