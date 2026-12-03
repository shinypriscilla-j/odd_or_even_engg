import type {
  CheckOutcome,
  CheckRequest,
  CheckResult,
  ErrorResponse,
  RefusalCode,
} from '../types/oddEvenCheck.ts'

const CHECK_PATH = '/odd-even-checks'
const REFUSAL_CODES: readonly string[] = ['OEC-4001', 'OEC-4002', 'OEC-4003']

const baseUrl: string = import.meta.env.VITE_API_BASE_URL ?? ''
const timeoutMs = Number(import.meta.env.VITE_API_TIMEOUT_MS) || undefined

const FAILED: CheckOutcome = { kind: 'failed' }

function isCheckResult(body: unknown): body is CheckResult {
  if (typeof body !== 'object' || body === null) return false
  const { number, classification } = body as Record<string, unknown>
  return (
    typeof number === 'string' &&
    (classification === 'EVEN' || classification === 'ODD')
  )
}

function refusalCode(body: unknown): RefusalCode | undefined {
  const code = (body as Partial<ErrorResponse> | null)?.error?.code
  return typeof code === 'string' && REFUSAL_CODES.includes(code)
    ? (code as RefusalCode)
    : undefined
}

// Sends the entry exactly as typed: no trimming or parsing, the service applies every rule.
export async function checkOddOrEven(entry: string): Promise<CheckOutcome> {
  const request: CheckRequest = { entry }
  let response: Response
  try {
    response = await fetch(`${baseUrl}${CHECK_PATH}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(request),
      signal: timeoutMs ? AbortSignal.timeout(timeoutMs) : undefined,
    })
  } catch {
    // No network, or the configured timeout elapsed.
    return FAILED
  }

  let body: unknown
  try {
    body = await response.json()
  } catch {
    return FAILED
  }

  if (response.status === 200 && isCheckResult(body)) {
    return {
      kind: 'result',
      result: { number: body.number, classification: body.classification },
    }
  }
  if (response.status === 400) {
    const code = refusalCode(body)
    if (code) return { kind: 'refused', code }
  }
  return FAILED
}
