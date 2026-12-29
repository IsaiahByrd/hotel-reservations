import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import router from '@/router'
import { useAuthStore } from '@/stores/auth'

function reply(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

/** GET /api/v1/accounts/users/<id>/ for a user in the given groups */
function account(groups) {
  return { user: { id: 7, username: 'guest', groups }, profile: null, preferences: null }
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
    fetchMock
      .mockResolvedValueOnce(
        reply(200, {
          status: 200,
          data: { user: { id: 7, username: 'guest' } },
          meta: { access_token: 'access-1', refresh_token: 'refresh-1' },
        }),
      )
      .mockResolvedValueOnce(reply(200, account(['Guest'])))

    await auth.login('guest@example.com', 'secret')

    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      email: 'guest@example.com',
      password: 'secret',
    })
    expect(auth.user.username).toBe('guest')
    expect(localStorage.getItem('refreshToken')).toBe('refresh-1')
  })

  it("loads the user's roles after logging in", async () => {
    fetchMock
      .mockResolvedValueOnce(
        reply(200, {
          status: 200,
          data: { user: { id: 7, username: 'staff' } },
          meta: { access_token: 'access-1', refresh_token: 'refresh-1' },
        }),
      )
      .mockResolvedValueOnce(reply(200, account(['Manager'])))

    await auth.login('staff', 'secret')

    const [url, options] = fetchMock.mock.calls[1]
    expect(url).toBe('/api/v1/accounts/users/7/')
    expect(options.headers.Authorization).toBe('Bearer access-1')
    expect(auth.roles).toEqual(['Manager'])
    expect(auth.isManager).toBe(true)
    expect(auth.isAdmin).toBe(false)
  })

  it('counts administrators as managers', async () => {
    auth.roles = ['Administrator']
    expect(auth.isManager).toBe(true)
    expect(auth.isAdmin).toBe(true)
  })

  it('stays logged in with no roles if they cannot be loaded', async () => {
    fetchMock
      .mockResolvedValueOnce(
        reply(200, {
          status: 200,
          data: { user: { id: 7, username: 'guest' } },
          meta: { access_token: 'access-1', refresh_token: 'refresh-1' },
        }),
      )
      .mockResolvedValueOnce(reply(500, null))

    await auth.login('guest', 'secret')

    expect(auth.isLoggedIn).toBe(true)
    expect(auth.roles).toEqual([])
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
      .mockResolvedValueOnce(reply(200, account(['Administrator'])))

    await auth.restore()

    expect(fetchMock.mock.calls[1][1].headers.Authorization).toBe('Bearer access-2')
    expect(auth.user.username).toBe('guest')
    expect(auth.isAdmin).toBe(true)
  })

  it('ends the server session on logout and forgets the user', async () => {
    auth.refreshToken = 'refresh-1'
    auth.user = { id: 7, username: 'guest' }
    auth.roles = ['Manager']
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
    expect(auth.roles).toEqual([])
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

  it('keeps logged-in users off the login page', async () => {
    useAuthStore().user = { id: 7, username: 'guest' }
    await router.push('/login')
    expect(router.currentRoute.value.name).toBe('home')
  })

  describe('staff pages', () => {
    beforeAll(() => {
      router.addRoute({
        path: '/test-staff-page',
        name: 'test-staff-page',
        component: { template: '<p>staff</p>' },
        meta: { requiresAuth: true, roles: ['Manager', 'Administrator'] },
      })
    })
    afterAll(() => router.removeRoute('test-staff-page'))

    it('sends users without the role home', async () => {
      const auth = useAuthStore()
      auth.user = { id: 7, username: 'guest' }
      auth.roles = ['Guest']
      await router.push('/test-staff-page')
      expect(router.currentRoute.value.name).toBe('home')
    })

    it('lets users with the role in', async () => {
      const auth = useAuthStore()
      auth.user = { id: 8, username: 'staff' }
      auth.roles = ['Administrator']
      await router.push('/test-staff-page')
      expect(router.currentRoute.value.name).toBe('test-staff-page')
    })
  })
})
