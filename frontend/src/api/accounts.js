/**
 * Account-related API calls.
 * @module api/accounts
 */
import { apiRequest } from '@/api/client'

/**
 * @typedef {object} Account
 * @property {{id: number, username: string, email: string, first_name: string, last_name: string}} user
 * @property {{phone_number: string|null, date_of_birth: string|null, address: string|null,
 *   city: string|null, state: string|null, postal_code: string|null, country: string|null} | null} profile
 *   null until first saved
 * @property {{preferences: Record<string, unknown>|null} | null} preferences null until first saved
 */

/**
 * TanStack Query key for a user's account.
 * @param {number} userId
 */
export const accountKey = (userId) => ['users', userId]

/**
 * Gets a user with their profile and preferences.
 * @param {number} userId
 * @returns {Promise<Account>}
 */
export function getAccount(userId) {
  return apiRequest(`/api/v1/accounts/users/${userId}/`)
}

/**
 * Updates any of a user's sections; only the fields sent change.
 * @param {number} userId
 * @param {{user?: object, profile?: object, preferences?: {preferences: object}}} sections
 * @returns {Promise<Account>} the whole updated account
 * @throws {ApiError} e.g. when the email is already in use
 */
export function updateAccount(userId, sections) {
  return apiRequest(`/api/v1/accounts/users/${userId}/`, { method: 'PATCH', body: sections })
}
