/**
 * Sends requests to the Django API and turns its errors into readable messages.
 * @module api/client
 */
import { useAuthStore } from '@/stores/auth'

// empty in development (the Vite proxy forwards to Django); the API's address on AWS
const API_URL = import.meta.env.VITE_API_URL ?? ''

/** An API request that failed, with a message that is safe to show to users. */
export class ApiError extends Error {
  /**
   * @param {string} message readable message for the user
   * @param {number} status HTTP status, or 0 when the server couldn't be reached
   * @param {unknown} [data] parsed response body, if any
   */
  constructor(message, status, data = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.data = data
  }
}

/**
 * Sends one request and parses the JSON reply. Never throws for HTTP error statuses.
 * @param {string} path API path such as `/api/v1/bookings/`
 * @param {{method?: string, body?: unknown, token?: string|null, as?: 'json'|'blob'}} [options]
 *   `as: 'blob'` reads a successful reply as a file, e.g. a CSV export
 * @returns {Promise<{response: Response, data: any}>}
 */
export async function send(path, { method = 'GET', body, token, as = 'json' } = {}) {
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`

  let response
  try {
    response = await fetch(API_URL + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError('Could not reach the server. Check your connection and try again.', 0)
  }

  // error replies are JSON even for downloads; non-JSON ones (e.g. an HTML error page) become null
  const data =
    as === 'blob' && response.ok ? await response.blob() : await response.json().catch(() => null)
  return { response, data }
}

/**
 * Builds a query string from filters, leaving out empty ones.
 * @param {Record<string, unknown>} values e.g. `{status: 'failed', date_from: ''}`
 * @returns {string} e.g. `status=failed`
 */
export function queryString(values) {
  const params = new URLSearchParams()
  for (const [name, value] of Object.entries(values)) {
    if (value !== '' && value !== null && value !== undefined) params.set(name, String(value))
  }
  return params.toString()
}

/**
 * Sends a request without logging in, throwing an {@link ApiError} if it fails.
 * @param {string} path
 * @param {{method?: string, body?: unknown}} [options]
 * @returns {Promise<any>} the parsed reply
 */
export async function publicRequest(path, options = {}) {
  const { response, data } = await send(path, options)
  if (!response.ok) throw new ApiError(errorMessage(data, response.status), response.status, data)
  return data
}

/**
 * Sends a request as the logged-in user. If the access token has expired, gets a new
 * one and tries once more; if that fails too, the user is logged out.
 * @param {string} path
 * @param {{method?: string, body?: unknown}} [options]
 * @returns {Promise<any>} the parsed reply
 */
export async function apiRequest(path, options = {}) {
  return sendAsUser(path, options)
}

/**
 * Downloads a file from the API as the logged-in user, e.g. a CSV export. A plain link can't
 * be used because the request needs the access token.
 * @param {string} path
 * @param {string} filename name the browser saves the file as
 * @returns {Promise<void>}
 * @throws {ApiError} if the server refuses, with its message
 */
export async function apiDownload(path, filename) {
  const file = await sendAsUser(path, { as: 'blob' })
  const url = URL.createObjectURL(file)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}

/**
 * Sends a request with the access token, refreshing it once if it has expired.
 * @param {string} path
 * @param {{method?: string, body?: unknown, as?: 'json'|'blob'}} options
 * @returns {Promise<any>} the parsed reply
 */
async function sendAsUser(path, options) {
  const auth = useAuthStore()
  let { response, data } = await send(path, { ...options, token: auth.accessToken })

  if (response.status === 401 && auth.refreshToken) {
    if (await auth.refresh()) {
      ;({ response, data } = await send(path, { ...options, token: auth.accessToken }))
    }
  }
  if (response.status === 401) auth.clear()

  if (!response.ok) throw new ApiError(errorMessage(data, response.status), response.status, data)
  return data
}

/**
 * Builds one readable message from any of the API's error formats: DRF's
 * `{"detail": ...}`, per-field lists like `{"email": ["..."]}`, or allauth's `{"errors": [...]}`.
 * @param {unknown} data parsed error reply
 * @param {number} status HTTP status
 * @returns {string}
 */
export function errorMessage(data, status) {
  const messages = collectMessages(data)
  if (messages.length) return messages.join(' ')
  if (status === 401) return 'Please log in to continue.'
  if (status === 403) return 'You do not have permission to do that.'
  if (status === 404) return 'That item could not be found.'
  if (status >= 500) return 'Something went wrong on our side. Please try again.'
  return 'Something went wrong. Please try again.'
}

/**
 * @param {unknown} value
 * @param {string} [label] field name to put in front of each message
 * @returns {string[]}
 */
function collectMessages(value, label = '') {
  if (typeof value === 'string') return [label ? `${label}: ${value}` : value]
  if (Array.isArray(value)) return value.flatMap((item) => collectMessages(item, label))
  if (!value || typeof value !== 'object') return []

  // allauth: {"status": 400, "errors": [{"message": "..."}]}; other allauth replies hold no messages
  if ('status' in value)
    return Array.isArray(value.errors) ? value.errors.map((e) => e.message) : []

  return Object.entries(value).flatMap(([key, item]) =>
    collectMessages(item, key === 'detail' || key === 'non_field_errors' ? label : toLabel(key)),
  )
}

/** `first_name` -> `First name` */
function toLabel(field) {
  const words = field.replaceAll('_', ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}
