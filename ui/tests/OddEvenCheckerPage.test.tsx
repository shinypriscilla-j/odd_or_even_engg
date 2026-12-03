import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { checkOddOrEven } from '../src/api/oddEvenCheckClient.ts'
import OddEvenCheckerPage from '../src/pages/OddEvenCheckerPage.tsx'
import type { CheckOutcome } from '../src/types/oddEvenCheck.ts'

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

function odd(number: string): CheckOutcome {
  return { kind: 'result', result: { number, classification: 'ODD' } }
}

function even(number: string): CheckOutcome {
  return { kind: 'result', result: { number, classification: 'EVEN' } }
}

// An API answer the test releases when it chooses.
function pendingAnswer() {
  let release: (outcome: CheckOutcome) => void = () => {}
  const promise = new Promise<CheckOutcome>((resolve) => {
    release = resolve
  })
  checkMock.mockReturnValueOnce(promise)
  return async (outcome: CheckOutcome) => {
    await act(async () => release(outcome))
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

describe('F03 Check an entry and show its result', () => {
  it('EVEN → "<number> is an Even number"', async () => {
    checkMock.mockResolvedValue(even('8'))
    const { user, field, check } = renderPage()

    await user.type(field, '8')
    await user.click(check)

    expect(checkMock).toHaveBeenCalledWith('8')
    expect((await screen.findByRole('status')).textContent).toBe(
      '8 is an Even number',
    )
  })

  it('ODD → "<number> is an Odd number"', async () => {
    checkMock.mockResolvedValue(odd('7'))
    const { user, field, check } = renderPage()

    await user.type(field, '7')
    await user.click(check)

    expect((await screen.findByRole('status')).textContent).toBe(
      '7 is an Odd number',
    )
  })

  it('the field keeps the entry as typed; the result shows the number as returned', async () => {
    checkMock.mockResolvedValue(odd('7'))
    const { user, field, check } = renderPage()

    await user.type(field, '+007')
    await user.click(check)

    expect(checkMock).toHaveBeenCalledWith('+007')
    expect((await screen.findByRole('status')).textContent).toBe(
      '7 is an Odd number',
    )
    expect(field).toHaveValue('+007')
  })

  it('a very long number is shown in full', async () => {
    const long = '123456789012345678901234567890'
    checkMock.mockResolvedValue(even(long))
    const { user, field, check } = renderPage()

    await user.type(field, long)
    await user.click(check)

    expect(await screen.findByRole('status')).toHaveTextContent(
      `${long} is an Even number`,
    )
  })

  it('the result replaces an earlier result', async () => {
    checkMock.mockResolvedValueOnce(odd('7')).mockResolvedValueOnce(even('8'))
    const { user, field, check } = renderPage()

    await user.type(field, '7')
    await user.click(check)
    await screen.findByText('7 is an Odd number')
    await user.clear(field)
    await user.type(field, '8')
    await user.click(check)

    expect(await screen.findByText('8 is an Even number')).toBeInTheDocument()
    expect(screen.queryByText('7 is an Odd number')).not.toBeInTheDocument()
  })

  it('the result replaces an earlier message', async () => {
    checkMock
      .mockResolvedValueOnce({ kind: 'refused', code: 'OEC-4002' })
      .mockResolvedValueOnce(odd('7'))
    const { user, field, check } = renderPage()

    await user.type(field, 'abc')
    await user.click(check)
    await screen.findByText('Please enter a valid number')
    await user.clear(field)
    await user.type(field, '7')
    await user.click(check)

    expect(await screen.findByText('7 is an Odd number')).toBeInTheDocument()
    expect(
      screen.queryByText('Please enter a valid number'),
    ).not.toBeInTheDocument()
  })

  // Check is disabled while a check runs (F06), so the second check is started after Clear.
  it('two checks whose answers arrive out of order → only the second one’s result shown', async () => {
    const releaseFirst = pendingAnswer()
    const releaseSecond = pendingAnswer()
    const { user, field, check, clear } = renderPage()

    await user.type(field, '8')
    await user.click(check)
    await user.click(clear)
    await user.type(field, '9')
    await user.click(check)
    await releaseSecond(odd('9'))
    await releaseFirst(even('8'))

    expect(screen.getByRole('status').textContent).toBe('9 is an Odd number')
    expect(screen.queryByText('8 is an Even number')).not.toBeInTheDocument()
  })
})

describe('F04 Show the message for a refused or failed check', () => {
  it.each<[string, CheckOutcome, string]>([
    [
      'OEC-4001',
      { kind: 'refused', code: 'OEC-4001' },
      'Please enter a number',
    ],
    [
      'OEC-4002',
      { kind: 'refused', code: 'OEC-4002' },
      'Please enter a valid number',
    ],
    [
      'OEC-4003',
      { kind: 'refused', code: 'OEC-4003' },
      'Please enter a whole number',
    ],
    [
      'failed (OEC-4000, OEC-5000, timeout or no network)',
      { kind: 'failed' },
      'Something went wrong. Please try again.',
    ],
  ])(
    '%s → "%s" under the Number field, entry as typed, focus on the field',
    async (_name, outcome, message) => {
      checkMock.mockResolvedValue(outcome)
      const { user, field, check } = renderPage()

      await user.type(field, '4.5')
      await user.click(check)

      expect(await screen.findByText(message)).toBeInTheDocument()
      expect(field).toHaveAccessibleDescription(message)
      expect(field).toBeInvalid()
      expect(field).toHaveValue('4.5')
      expect(field).toHaveFocus()
    },
  )

  it.each<[string, CheckOutcome]>([
    ['a refusal', { kind: 'refused', code: 'OEC-4002' }],
    ['a failure', { kind: 'failed' }],
  ])(
    '%s removes the earlier result; no classification shown',
    async (_name, outcome) => {
      checkMock.mockResolvedValueOnce(odd('7')).mockResolvedValueOnce(outcome)
      const { user, field, check } = renderPage()

      await user.type(field, '7')
      await user.click(check)
      await screen.findByText('7 is an Odd number')
      await user.clear(field)
      await user.type(field, 'abc')
      await user.click(check)

      await screen.findByText(/^Please enter|^Something went wrong/)
      expect(screen.queryByRole('status')).not.toBeInTheDocument()
      expect(
        screen.queryByText(/Odd number|Even number/),
      ).not.toBeInTheDocument()
      expect(field).toHaveValue('abc')
    },
  )
})

describe('F06 Show the loading state', () => {
  it('while a check is in progress: Check disabled; field and Clear usable; earlier result stays', async () => {
    checkMock.mockResolvedValueOnce(odd('7'))
    const release = pendingAnswer()
    const { user, field, check, clear } = renderPage()

    await user.type(field, '7')
    await user.click(check)
    await screen.findByText('7 is an Odd number')
    await user.clear(field)
    await user.type(field, '8')
    await user.click(check)

    expect(check).toBeDisabled()
    expect(clear).toBeEnabled()
    await user.type(field, '0')
    expect(field).toHaveValue('80')
    expect(screen.getByText('7 is an Odd number')).toBeInTheDocument()

    await release(even('80'))
  })

  it.each<[string, CheckOutcome]>([
    ['a result', even('8')],
    ['a refusal', { kind: 'refused', code: 'OEC-4003' }],
    ['a failure', { kind: 'failed' }],
  ])('answer arrives (%s) → Check enabled again', async (_name, outcome) => {
    const release = pendingAnswer()
    const { user, field, check } = renderPage()

    await user.type(field, '8')
    await user.click(check)
    expect(check).toBeDisabled()

    await release(outcome)

    expect(check).toBeEnabled()
  })
})

describe('F05 Clear the entry and the result', () => {
  it('Clear → no API call made', async () => {
    const { user, field, clear } = renderPage()

    await user.type(field, '7')
    await user.click(clear)

    expect(checkMock).not.toHaveBeenCalled()
  })

  it.each<[string, CheckOutcome]>([
    ['a result', odd('7')],
    ['a message', { kind: 'refused', code: 'OEC-4002' }],
  ])(
    'Clear after %s → field empty; no result or message',
    async (_name, outcome) => {
      checkMock.mockResolvedValue(outcome)
      const { user, field, check, clear } = renderPage()

      await user.type(field, '7')
      await user.click(check)
      await screen.findByText(/Odd number|Please enter a valid number/)
      await user.click(clear)

      expect(field).toHaveValue('')
      expectNoResultOrMessage()
      expect(checkMock).toHaveBeenCalledTimes(1)
    },
  )

  it('Clear while a check is in progress → that answer is ignored; the screen stays empty', async () => {
    const release = pendingAnswer()
    const { user, field, check, clear } = renderPage()

    await user.type(field, '8')
    await user.click(check)
    await user.click(clear)
    await release(even('8'))

    expect(field).toHaveValue('')
    expectNoResultOrMessage()
    expect(check).toBeEnabled()
  })
})
