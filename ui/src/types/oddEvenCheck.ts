// Shapes from contracts/openapi.yaml (CheckRequest, CheckResult, Error).

export type CheckRequest = {
  entry: string
}

export type Classification = 'EVEN' | 'ODD'

export type CheckResult = {
  number: string
  classification: Classification
}

export type RefusalCode = 'OEC-4001' | 'OEC-4002' | 'OEC-4003'

export type ErrorCode = 'OEC-4000' | RefusalCode | 'OEC-5000'

export type ErrorResponse = {
  error: {
    code: ErrorCode
    message: string
    field?: 'entry'
    correlationId: string
    timestamp: string
  }
}

// What the screen gets back from one check: the result, the refusal code, or a failure
// (OEC-4000, OEC-5000, timeout or no network).
export type CheckOutcome =
  | { kind: 'result'; result: CheckResult }
  | { kind: 'refused'; code: RefusalCode }
  | { kind: 'failed' }
