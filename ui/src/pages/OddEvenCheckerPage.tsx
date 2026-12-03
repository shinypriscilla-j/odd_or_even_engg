import { useRef, useState } from 'react'
import { checkOddOrEven } from '../api/oddEvenCheckClient.ts'
import type { CheckResult } from '../types/oddEvenCheck.ts'
import './OddEvenCheckerPage.css'

const TITLE = 'Odd or Even Checker'
const NUMBER_LABEL = 'Number'
const CHECK_LABEL = 'Check'
const CLEAR_LABEL = 'Clear'
const NUMBER_INPUT_ID = 'odd-even-number'

function resultSentence({ number, classification }: CheckResult): string {
  return classification === 'EVEN'
    ? `${number} is an Even number`
    : `${number} is an Odd number`
}

export default function OddEvenCheckerPage() {
  const [entry, setEntry] = useState('')
  const [result, setResult] = useState<CheckResult | null>(null)
  // Each check gets a number; only the answer to the latest one is shown.
  const latestCheck = useRef(0)

  async function handleCheck() {
    const checkId = ++latestCheck.current
    const outcome = await checkOddOrEven(entry)
    if (checkId !== latestCheck.current) return
    if (outcome.kind === 'result') {
      setResult(outcome.result)
    }
  }

  return (
    <main className="odd-even-checker">
      <h1>{TITLE}</h1>
      <div className="field">
        <label htmlFor={NUMBER_INPUT_ID}>{NUMBER_LABEL}</label>
        {/* Plain text, not a numeric field, so the entry stays exactly as typed (AC-02). */}
        <input
          id={NUMBER_INPUT_ID}
          type="text"
          value={entry}
          onChange={(event) => setEntry(event.target.value)}
        />
      </div>
      <div className="actions">
        <button type="button" className="btn-primary" onClick={handleCheck}>
          {CHECK_LABEL}
        </button>
        <button type="button" className="btn-secondary">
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
