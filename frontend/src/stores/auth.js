/**
 * Who is logged in, and their tokens.
 * @module stores/auth
 */
import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { ApiError, publicRequest, send } from '@/api/client'
import { queryClient } from '@/api/queryClient'

const REFRESH_TOKEN_KEY = 'refreshToken'
const AUTH_URL = '/_allauth/app/v1'

/**
 * Login state backed by django-allauth's JWTs. The 5-minute access token is kept only
 * in memory; the 1-day refresh token is kept in localStorage so a page reload doesn't
 * log the user out.
 */
export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref(null)
  const refreshToken = ref(localStorage.getItem(REFRESH_TOKEN_KEY))
  /** allauth's user: `{id, username, email, display}` */
  const user = ref(null)
  /** allauth's token for a login waiting for its emailed code; only in memory */
  const verificationToken = ref(null)
  const isLoggedIn = computed(() => user.value !== null)

  // shared so simultaneous expired requests trigger one refresh (each refresh token works once)
  let pendingRefresh = null
  let pendingRestore = null

  function setTokens(access, refresh) {
    accessToken.value = access
    if (refresh) {
      refreshToken.value = refresh
      localStorage.setItem(REFRESH_TOKEN_KEY, refresh)
    }
  }

  /** Stores the tokens and user from a completed login. */
  function finishLogin(reply) {
    setTokens(reply.meta.access_token, reply.meta.refresh_token)
    user.value = reply.data.user
    verificationToken.value = null
  }

  /** Forgets the user and their tokens, and drops any data fetched for them. */
  function clear() {
    accessToken.value = null
    refreshToken.value = null
    user.value = null
    verificationToken.value = null
    localStorage.removeItem(REFRESH_TOKEN_KEY)
    queryClient.clear()
  }

  /**
   * Logs in with a username or email address. If the email isn't verified yet, allauth
   * sends a code to it and the login waits for {@link verifyEmail}.
   * @param {string} identifier username or email
   * @param {string} password
   * @returns {Promise<boolean>} false if the emailed code is needed to finish
   * @throws {ApiError} with allauth's message, e.g. wrong password
   */
  async function login(identifier, password) {
    const field = identifier.includes('@') ? 'email' : 'username'
    try {
      const reply = await publicRequest(`${AUTH_URL}/auth/login`, {
        method: 'POST',
        body: { [field]: identifier, password },
      })
      finishLogin(reply)
      return true
    } catch (error) {
      const needsCode =
        error instanceof ApiError &&
        error.status === 401 &&
        error.data?.data?.flows?.some((flow) => flow.id === 'verify_email' && flow.is_pending)
      if (!needsCode) throw error
      verificationToken.value = error.data.meta.session_token
      return false
    }
  }

  /**
   * Finishes a login by proving the email address with the code sent to it.
   * @param {string} code
   * @throws {ApiError} when the code is wrong or no longer works
   */
  async function verifyEmail(code) {
    let reply
    try {
      reply = await publicRequest(`${AUTH_URL}/auth/email/verify`, {
        method: 'POST',
        body: { key: code },
        sessionToken: verificationToken.value,
      })
    } catch (error) {
      // expired, or too many wrong codes
      if (error instanceof ApiError && [409, 410].includes(error.status)) {
        throw new ApiError(
          'This code no longer works. Log in again to get a new one.',
          error.status,
          error.data,
        )
      }
      throw error
    }
    finishLogin(reply)
  }

  /**
   * Logs in with the ID token from Google's sign-in button. A first-time Google user gets
   * a new account; a Google email that matches a password account is refused, not linked.
   * @param {string} idToken the `credential` Google's button returns
   * @throws {ApiError} e.g. when the email already belongs to a password account
   */
  async function loginWithGoogle(idToken) {
    let reply
    try {
      reply = await publicRequest(`${AUTH_URL}/auth/provider/token`, {
        method: 'POST',
        body: {
          provider: 'google',
          process: 'login',
          token: { client_id: import.meta.env.VITE_GOOGLE_CLIENT_ID, id_token: idToken },
        },
      })
    } catch (error) {
      // allauth answers 401 when it won't sign up the Google account automatically
      if (error instanceof ApiError && error.status === 401) {
        throw new ApiError(
          'An account with this email already exists. Log in with your username and password.',
          401,
          error.data,
        )
      }
      throw error
    }
    finishLogin(reply)
  }

  /**
   * Creates an account, then logs in with it.
   * @param {{username: string, email: string, first_name: string, last_name: string, password: string}} details
   * @returns {Promise<boolean>} false if the emailed code is needed to finish
   * @throws {ApiError} with the backend's validation messages
   */
  async function register(details) {
    await publicRequest('/api/v1/accounts/register/', { method: 'POST', body: details })
    try {
      return await login(details.username, details.password)
    } catch (error) {
      // e.g. the email couldn't be sent; registering again would only say the username is taken
      if (!(error instanceof ApiError)) throw error
      throw new ApiError(
        'Your account was created, but we could not log you in. Try logging in.',
        error.status,
        error.data,
      )
    }
  }

  /**
   * Swaps the refresh token for a new access token (and a new refresh token).
   * @returns {Promise<boolean>} false if the login has ended; the user is then logged out
   */
  function refresh() {
    if (!refreshToken.value) return Promise.resolve(false)
    pendingRefresh ??= (async () => {
      try {
        const reply = await publicRequest(`${AUTH_URL}/tokens/refresh`, {
          method: 'POST',
          body: { refresh_token: refreshToken.value },
        })
        setTokens(reply.data.access_token, reply.data.refresh_token)
        return true
      } catch (error) {
        // a network error isn't a reason to log out
        if (!(error instanceof ApiError) || error.status !== 0) clear()
        return false
      } finally {
        pendingRefresh = null
      }
    })()
    return pendingRefresh
  }

  /**
   * After a page reload, uses the saved refresh token to find out who is logged in.
   * Only does the work once; later calls wait for the same result.
   * @returns {Promise<void>}
   */
  function restore() {
    pendingRestore ??= (async () => {
      if (user.value || !(await refresh())) return
      try {
        const { response, data } = await send(`${AUTH_URL}/auth/session`, {
          token: accessToken.value,
        })
        if (response.ok) user.value = data.data.user
        else clear()
      } catch {
        // server unreachable: stay logged out for now without dropping the saved token
      }
    })()
    return pendingRestore
  }

  /** Ends the login session on the server, then forgets the user locally. */
  async function logout() {
    // a fresh access token tells allauth which session to end
    if (await refresh()) {
      // allauth answers a successful logout with 401, so the reply is ignored
      await send(`${AUTH_URL}/auth/session`, { method: 'DELETE', token: accessToken.value }).catch(
        () => {},
      )
    }
    clear()
  }

  return {
    accessToken,
    refreshToken,
    user,
    verificationToken,
    isLoggedIn,
    clear,
    login,
    verifyEmail,
    loginWithGoogle,
    register,
    refresh,
    restore,
    logout,
  }
})
