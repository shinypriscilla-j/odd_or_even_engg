import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { checkOddOrEven } from '../src/api/oddEvenCheckClient.ts'

const fetchMock = vi.fn<typeof fetch>()

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function errorBody(code: string, message: string) {
  return {
    error: {
      code,
      message,
      correlationId: '3f2b6c1e-9a4d-4e2b-8c71-1d2e3f4a5b6c',
      timestamp: '2026-12-02T10:15:30Z',
    },
  }
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  vi.resetModules()
})

describe('F01 Call POST /odd-even-checks from the screen', () => {
  it('sends the entry exactly as typed, spaces and sign included, as JSON with no Authorization', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(200, { number: '7', classification: 'ODD' }),
    )

    await checkOddOrEven(' +007 ')

    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/odd-even-checks')
    expect(init?.method).toBe('POST')
    expect(init?.body).toBe('{"entry":" +007 "}')
    const headers = new Headers(init?.headers)
    expect(headers.get('Content-Type')).toBe('application/json')
    expect(headers.has('Authorization')).toBe(false)
  })

  it.each([
    { number: '8', classification: 'EVEN' },
    { number: '7', classification: 'ODD' },
    { number: '123456789012345678901234567890', classification: 'EVEN' },
  ] as const)(
    '200 $classification → hands back number $number and its classification',
    async (result) => {
      fetchMock.mockResolvedValue(jsonResponse(200, result))

      await expect(checkOddOrEven(result.number)).resolves.toEqual({
        kind: 'result',
        result,
      })
    },
  )

  it.each([
    ['OEC-4001', 'Please enter a number'],
    ['OEC-4002', 'Please enter a valid number'],
    ['OEC-4003', 'Please enter a whole number'],
  ])('400 %s → hands back the code', async (code, message) => {
    fetchMock.mockResolvedValue(
      jsonResponse(400, {
        error: { ...errorBody(code, message).error, field: 'entry' },
      }),
    )

    await expect(checkOddOrEven('x')).resolves.toEqual({
      kind: 'refused',
      code,
    })
  })

  it.each([
    [400, 'OEC-4000', 'The request is not valid'],
    [500, 'OEC-5000', 'Internal server error'],
  ])(
    '%i %s → hands back the one "failed" outcome',
    async (status, code, message) => {
      fetchMock.mockResolvedValue(
        jsonResponse(status, errorBody(code, message)),
      )

      await expect(checkOddOrEven('8')).resolves.toEqual({ kind: 'failed' })
    },
  )

  it('no network → hands back the one "failed" outcome', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))

    await expect(checkOddOrEven('8')).resolves.toEqual({ kind: 'failed' })
  })

  it('timeout → hands back the one "failed" outcome', async () => {
    vi.stubEnv('VITE_API_TIMEOUT_MS', '20')
    vi.resetModules()
    const client = await import('../src/api/oddEvenCheckClient.ts')
    fetchMock.mockImplementation(
      (_url, init) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () =>
            reject(init.signal?.reason),
          )
        }),
    )

    await expect(client.checkOddOrEven('8')).resolves.toEqual({
      kind: 'failed',
    })
  })
})
