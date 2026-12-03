import { useRef, useState } from 'react'
import { checkOddOrEven } from '../api/oddEvenCheckClient.ts'
import { FAILURE_MESSAGE, REFUSAL_MESSAGES } from '../constants/messages.ts'
import type { CheckResult } from '../types/oddEvenCheck.ts'
import './OddEvenCheckerPage.css'

const TITLE = 'Odd or Even Checker'
const NUMBER_LABEL = 'Number'
const CHECK_LABEL = 'Check'
const CLEAR_LABEL = 'Clear'
const NUMBER_INPUT_ID = 'odd-even-number'
const MESSAGE_ID = 'odd-even-number-message'

function resultSentence({ number, classification }: CheckResult): string {
  return classification === 'EVEN'
    ? `${number} is an Even number`
    : `${number} is an Odd number`
}

export default function OddEvenCheckerPage() {
  const [entry, setEntry] = useState('')
  const [result, setResult] = useState<CheckResult | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [checking, setChecking] = useState(false)
  const numberInput = useRef<HTMLInputElement>(null)
  // Each check gets a number; only the answer to the latest one is shown.
  const latestCheck = useRef(0)

  async function handleCheck() {
    const checkId = ++latestCheck.current
    // The earlier result or message stays on screen until this answer arrives.
    setChecking(true)
    const outcome = await checkOddOrEven(entry)
    if (checkId !== latestCheck.current) return
    setChecking(false)
    if (outcome.kind === 'result') {
      setResult(outcome.result)
      setMessage(null)
      return
    }
    // Refused or failed: the message replaces the result and the entry is left as typed.
    setResult(null)
    setMessage(
      outcome.kind === 'refused'
        ? REFUSAL_MESSAGES[outcome.code]
        : FAILURE_MESSAGE,
    )
    numberInput.current?.focus()
  }

  function handleClear() {
    // Moving past any check in progress means its answer is ignored and the screen stays empty.
    latestCheck.current++
    setChecking(false)
    setEntry('')
    setResult(null)
    setMessage(null)
  }

  return (
    <main className="odd-even-checker">
      <h1>{TITLE}</h1>
      <div className="field">
        <label htmlFor={NUMBER_INPUT_ID}>{NUMBER_LABEL}</label>
        {/* Plain text, not a numeric field, so the entry stays exactly as typed (AC-02). */}
        <input
          ref={numberInput}
          id={NUMBER_INPUT_ID}
          type="text"
          value={entry}
          onChange={(event) => setEntry(event.target.value)}
          aria-invalid={message ? true : undefined}
          aria-describedby={message ? MESSAGE_ID : undefined}
        />
        {message && (
          <p id={MESSAGE_ID} className="inline-error">
            {message}
          </p>
        )}
      </div>
      <div className="actions">
        <button
          type="button"
          className="btn-primary"
          onClick={handleCheck}
          disabled={checking}
        >
          {CHECK_LABEL}
        </button>
        <button type="button" className="btn-secondary" onClick={handleClear}>
          {CLEAR_LABEL}
        </button>
      </div>
      {result && (
        <div className="result" role="status">
          {resultSentence(result)}
        </div>
      )}
    </main>
  )
}
