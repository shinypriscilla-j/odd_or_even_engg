import type { RefusalCode } from '../types/oddEvenCheck.ts'

// Word for word from ui-design.md § 4 Fields and Validation and § 8.
export const REFUSAL_MESSAGES: Record<RefusalCode, string> = {
  'OEC-4001': 'Please enter a number',
  'OEC-4002': 'Please enter a valid number',
  'OEC-4003': 'Please enter a whole number',
}

// OEC-4000, OEC-5000, timeout or no network (D-004).
export const FAILURE_MESSAGE = 'Something went wrong. Please try again.'
