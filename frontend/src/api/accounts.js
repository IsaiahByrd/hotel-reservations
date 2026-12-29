/**
 * Account-related API calls.
 * @module api/accounts
 */
import { apiRequest, queryString } from '@/api/client'

/**
 * @typedef {object} Account
 * @property {{id: number, username: string, email: string, first_name: string, last_name: string}} user
 * @property {{phone_number: string|null, date_of_birth: string|null, address: string|null,
 *   city: string|null, state: string|null, postal_code: string|null, country: string|null} | null} profile
 *   null until first saved
 * @property {{preferences: Record<string, unknown>|null} | null} preferences null until first saved
 */

/**
 * @typedef {object} UserSummary a user in the administrators' user list
 * @property {number} id
 * @property {string} username
 * @property {string} email
 * @property {string} first_name
 * @property {string} last_name
 * @property {string[]} groups role names; normally exactly one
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

/**
 * Lists users with their roles, by username. Administrators only.
 * @param {string} search words that must all appear in the username, email or name
 * @returns {Promise<UserSummary[]>}
 */
export function searchUsers(search) {
  return apiRequest(`/api/v1/accounts/users/?${queryString({ search })}`)
}

/**
 * Makes a role the user's only role. Administrators only.
 * @param {number} userId
 * @param {string} role 'Guest', 'Manager' or 'Administrator'
 * @returns {Promise<UserSummary>}
 * @throws {ApiError} e.g. when administrators try to remove their own Administrator role
 */
export function setUserRole(userId, role) {
  return apiRequest(`/api/v1/accounts/users/${userId}/role/`, { method: 'PUT', body: { role } })
}
