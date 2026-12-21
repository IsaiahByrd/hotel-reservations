import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { ApiError, apiRequest, errorMessage } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

function reply(status, body) {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const refreshReply = (access, refresh) =>
  reply(200, { status: 200, data: { access_token: access, refresh_token: refresh } })

function sentAuthHeader(call) {
  return call[1].headers.Authorization
}

describe('apiRequest', () => {
  let auth
  let fetchMock

  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    auth = useAuthStore()
    auth.accessToken = 'access-1'
    auth.refreshToken = 'refresh-1'
    fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('sends the access token and returns the reply', async () => {
    fetchMock.mockResolvedValueOnce(reply(200, { id: 1 }))

    await expect(apiRequest('/api/v1/bookings/')).resolves.toEqual({ id: 1 })
    expect(sentAuthHeader(fetchMock.mock.calls[0])).toBe('Bearer access-1')
  })

  it('gets a new token and retries once when the token has expired', async () => {
    fetchMock
      .mockResolvedValueOnce(reply(401, { detail: 'Invalid token.' }))
      .mockResolvedValueOnce(refreshReply('access-2', 'refresh-2'))
      .mockResolvedValueOnce(reply(200, { id: 1 }))

    await expect(apiRequest('/api/v1/bookings/')).resolves.toEqual({ id: 1 })
    expect(fetchMock.mock.calls[1][0]).toBe('/_allauth/app/v1/tokens/refresh')
    expect(sentAuthHeader(fetchMock.mock.calls[2])).toBe('Bearer access-2')
    expect(localStorage.getItem('refreshToken')).toBe('refresh-2')
  })

  it('refreshes only once when several requests expire together', async () => {
    let refreshes = 0
    fetchMock.mockImplementation(async (url, options) => {
      if (url.endsWith('/tokens/refresh')) {
        refreshes += 1
        return refreshReply('access-2', 'refresh-2')
      }
      return options.headers.Authorization === 'Bearer access-2'
        ? reply(200, { ok: true })
        : reply(401, { detail: 'Invalid token.' })
    })

    await Promise.all([apiRequest('/api/v1/a/'), apiRequest('/api/v1/b/')])
    expect(refreshes).toBe(1)
  })

  it('logs the user out when the login has ended', async () => {
    auth.user = { id: 1, username: 'guest' }
    fetchMock
      .mockResolvedValueOnce(reply(401, { detail: 'Invalid token.' }))
      .mockResolvedValueOnce(reply(400, { status: 400, errors: [{ message: 'Invalid token.' }] }))

    await expect(apiRequest('/api/v1/bookings/')).rejects.toMatchObject({ status: 401 })
    expect(auth.isLoggedIn).toBe(false)
    expect(localStorage.getItem('refreshToken')).toBeNull()
  })

  it('explains when the server cannot be reached', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))

    const error = await apiRequest('/api/v1/bookings/').catch((e) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(0)
    expect(error.message).toMatch(/could not reach the server/i)
  })
})

describe('errorMessage', () => {
  it('reads DRF field errors with readable field names', () => {
    const data = { first_name: ['This field may not be blank.'], password: ['Too short.'] }
    expect(errorMessage(data, 400)).toBe(
      'First name: This field may not be blank. Password: Too short.',
    )
  })

  it('reads DRF detail messages without a label', () => {
    expect(errorMessage({ detail: ['No Deluxe rooms are available for those dates.'] }, 400)).toBe(
      'No Deluxe rooms are available for those dates.',
    )
    expect(errorMessage(['Username or email already exists.'], 400)).toBe(
      'Username or email already exists.',
    )
  })

  it("reads allauth's error list", () => {
    const data = { status: 400, errors: [{ message: 'Wrong password.', param: 'password' }] }
    expect(errorMessage(data, 400)).toBe('Wrong password.')
  })

  it('falls back to a plain message when the reply has none', () => {
    expect(errorMessage(null, 500)).toBe('Something went wrong on our side. Please try again.')
    expect(errorMessage({ status: 401, data: { flows: [{ id: 'login' }] } }, 401)).toBe(
      'Please log in to continue.',
    )
  })
})
