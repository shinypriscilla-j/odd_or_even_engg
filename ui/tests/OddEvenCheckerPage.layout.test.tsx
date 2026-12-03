import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { page } from 'vitest/browser'
import OddEvenCheckerPage from '../src/pages/OddEvenCheckerPage.tsx'

// Runs in Chromium: breakpoints need real CSS layout (ui-design.md § 6).

const MAX_WIDTH = 480

afterEach(cleanup)

async function layoutAt(width: number) {
  await page.viewport(width, 800)
  render(<OddEvenCheckerPage />)
  return {
    viewport: document.documentElement.clientWidth,
    screenBox: screen.getByRole('main').getBoundingClientRect(),
    check: screen
      .getByRole('button', { name: 'Check' })
      .getBoundingClientRect(),
    clear: screen
      .getByRole('button', { name: 'Clear' })
      .getBoundingClientRect(),
  }
}

describe('F07 Lay out the screen for mobile, tablet and desktop', () => {
  it('599px → mobile: full width with side margins; Check and Clear side by side', async () => {
    const { viewport, screenBox, check, clear } = await layoutAt(599)

    expect(screenBox.left).toBeGreaterThan(0)
    expect(screenBox.left).toBeCloseTo(viewport - screenBox.right, 0)
    expect(screenBox.width).toBeGreaterThan(MAX_WIDTH)
    expect(check.top).toBeCloseTo(clear.top, 0)
    expect(check.right).toBeLessThanOrEqual(clear.left)
  })

  it.each([600, 1024])(
    '%ipx → desktop: single column, centred, max width 480px',
    async (width) => {
      const { viewport, screenBox, check, clear } = await layoutAt(width)

      expect(screenBox.width).toBeCloseTo(MAX_WIDTH, 0)
      expect(screenBox.left).toBeCloseTo(viewport - screenBox.right, 0)
      expect(check.top).toBeCloseTo(clear.top, 0)
    },
  )
})
