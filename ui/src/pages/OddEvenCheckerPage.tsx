import { useState } from 'react'
import './OddEvenCheckerPage.css'

const TITLE = 'Odd or Even Checker'
const NUMBER_LABEL = 'Number'
const CHECK_LABEL = 'Check'
const CLEAR_LABEL = 'Clear'
const NUMBER_INPUT_ID = 'odd-even-number'

export default function OddEvenCheckerPage() {
  const [entry, setEntry] = useState('')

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
        <button type="button" className="btn-primary">
          {CHECK_LABEL}
        </button>
        <button type="button" className="btn-secondary">
          {CLEAR_LABEL}
        </button>
      </div>
    </main>
  )
}
