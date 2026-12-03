import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { checkOddOrEven } from '../src/api/oddEvenCheckClient.ts'
import OddEvenCheckerPage from '../src/pages/OddEvenCheckerPage.tsx'

vi.mock('../src/api/oddEvenCheckClient.ts', () => ({ checkOddOrEven: vi.fn() }))

const checkMock = vi.mocked(checkOddOrEven)

// Messages word for word from ui-design.md § 4 and § 8.
const MESSAGES = [
  'Please enter a number',
  'Please enter a valid number',
  'Please enter a whole number',
  'Something went wrong. Please try again.',
]

function renderPage() {
  const user = userEvent.setup()
  render(<OddEvenCheckerPage />)
  return {
    user,
    field: screen.getByRole('textbox', { name: 'Number' }),
    check: screen.getByRole('button', { name: 'Check' }),
    clear: screen.getByRole('button', { name: 'Clear' }),
  }
}

function expectNoResultOrMessage() {
  expect(screen.queryByRole('status')).not.toBeInTheDocument()
  for (const message of MESSAGES) {
    expect(screen.queryByText(message)).not.toBeInTheDocument()
  }
}

beforeEach(() => {
  checkMock.mockReset()
})

describe('F02 Add the Odd or Even Checker screen', () => {
  it('opened → the title, an empty text field, Check and Clear; no result or message', () => {
    const { field, check, clear } = renderPage()

    expect(
      screen.getByRole('heading', { level: 1, name: 'Odd or Even Checker' }),
    ).toBeInTheDocument()
    expect(field).toHaveAttribute('type', 'text')
    expect(field).toHaveValue('')
    expect(check).toBeEnabled()
    expect(clear).toBeEnabled()
    expectNoResultOrMessage()
  })
})
