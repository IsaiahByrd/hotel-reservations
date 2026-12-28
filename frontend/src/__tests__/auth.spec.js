import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import router from '@/router'
import { useAuthStore } from '@/stores/auth'

function reply(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('auth store', () => {
  let auth
  let fetchMock

  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    auth = useAuthStore()
    fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('logs in by email when the name contains @, and saves the refresh token', async () => {
    fetchMock.mockResolvedValueOnce(
      reply(200, {
        status: 200,
        data: { user: { id: 7, username: 'guest' } },
        meta: { access_token: 'access-1', refresh_token: 'refresh-1' },
      }),
    )

    await auth.login('guest@example.com', 'secret')

    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      email: 'guest@example.com',
      password: 'secret',
    })
    expect(auth.user.username).toBe('guest')
    expect(localStorage.getItem('refreshToken')).toBe('refresh-1')
  })

  const codeNeeded = () =>
    reply(401, {
      status: 401,
      data: { flows: [{ id: 'login' }, { id: 'verify_email', is_pending: true }] },
      meta: { is_authenticated: false, session_token: 'session-1' },
    })

  it('finishes an unverified login with the emailed code', async () => {
    fetchMock.mockResolvedValueOnce(codeNeeded()).mockResolvedValueOnce(
      reply(200, {
        status: 200,
        data: { user: { id: 7, username: 'guest' } },
        meta: { access_token: 'access-1', refresh_token: 'refresh-1' },
      }),
    )

    expect(await auth.login('guest', 'secret')).toBe(false)
    expect(auth.isLoggedIn).toBe(false)
    await auth.verifyEmail('ABC-123')

    const [url, options] = fetchMock.mock.calls[1]
    expect(url).toBe('/_allauth/app/v1/auth/email/verify')
    expect(options.headers['X-Session-Token']).toBe('session-1')
    expect(JSON.parse(options.body)).toEqual({ key: 'ABC-123' })
    expect(auth.user.username).toBe('guest')
    expect(auth.verificationToken).toBeNull()
  })

  it('says to log in again when the code no longer works', async () => {
    fetchMock.mockResolvedValueOnce(codeNeeded()).mockResolvedValueOnce(reply(409, { status: 409 }))
    await auth.login('guest', 'secret')

    await expect(auth.verifyEmail('ABC-123')).rejects.toThrow(
      'This code no longer works. Log in again to get a new one.',
    )
  })

  it('says the account exists when the login after registering fails', async () => {
    fetchMock
      .mockResolvedValueOnce(reply(201, { id: 7 }))
      .mockResolvedValueOnce(new Response('error', { status: 500 }))

    await expect(auth.register({ username: 'guest', password: 'secret' })).rejects.toThrow(
      'Your account was created',
    )
  })

  it('logs in with a Google ID token', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'client-1')
    fetchMock.mockResolvedValueOnce(
      reply(200, {
        status: 200,
        data: { user: { id: 8, username: 'ana' } },
        meta: { access_token: 'access-1', refresh_token: 'refresh-1' },
      }),
    )

    await auth.loginWithGoogle('google-id-token')

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/_allauth/app/v1/auth/provider/token')
    expect(JSON.parse(options.body)).toEqual({
      provider: 'google',
      process: 'login',
      token: { client_id: 'client-1', id_token: 'google-id-token' },
    })
    expect(auth.user.username).toBe('ana')
    expect(localStorage.getItem('refreshToken')).toBe('refresh-1')
    vi.unstubAllEnvs()
  })

  it('explains when a Google email already has a password account', async () => {
    fetchMock.mockResolvedValueOnce(
      reply(401, { status: 401, data: { flows: [{ id: 'provider_signup', is_pending: true }] } }),
    )

    await expect(auth.loginWithGoogle('google-id-token')).rejects.toThrow(
      'An account with this email already exists. Log in with your username and password.',
    )
    expect(auth.isLoggedIn).toBe(false)
  })

  it('restores the user after a page reload', async () => {
    localStorage.setItem('refreshToken', 'refresh-1')
    setActivePinia(createPinia())
    auth = useAuthStore()
    fetchMock
      .mockResolvedValueOnce(
        reply(200, { status: 200, data: { access_token: 'access-2', refresh_token: 'refresh-2' } }),
      )
      .mockResolvedValueOnce(
        reply(200, { status: 200, data: { user: { id: 7, username: 'guest' } } }),
      )

    await auth.restore()

    expect(fetchMock.mock.calls[1][1].headers.Authorization).toBe('Bearer access-2')
    expect(auth.user.username).toBe('guest')
  })

  it('ends the server session on logout and forgets the user', async () => {
    auth.refreshToken = 'refresh-1'
    auth.user = { id: 7, username: 'guest' }
    fetchMock
      .mockResolvedValueOnce(
        reply(200, { status: 200, data: { access_token: 'access-2', refresh_token: 'refresh-2' } }),
      )
      .mockResolvedValueOnce(reply(401, { status: 401, meta: { is_authenticated: false } }))

    await auth.logout()

    const [url, options] = fetchMock.mock.calls[1]
    expect(url).toBe('/_allauth/app/v1/auth/session')
    expect(options.method).toBe('DELETE')
    expect(options.headers.Authorization).toBe('Bearer access-2')
    expect(auth.isLoggedIn).toBe(false)
    expect(localStorage.getItem('refreshToken')).toBeNull()
  })
})

describe('route guard', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
  })

  it('sends logged-out users to the login page', async () => {
    await router.push('/account')
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.redirect).toBe('/account')
  })

  it('sends users without a pending login from the code page to login', async () => {
    await router.push('/verify-email?redirect=/search')
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.redirect).toBe('/search')
  })

  it('keeps logged-in users off the login page', async () => {
    useAuthStore().user = { id: 7, username: 'guest' }
    await router.push('/login')
    expect(router.currentRoute.value.name).toBe('home')
  })
})
