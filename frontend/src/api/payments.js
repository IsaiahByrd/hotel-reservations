/**
 * Payment-related API calls.
 * @module api/payments
 */
import { apiDownload, apiRequest, queryString } from '@/api/client'

/**
 * @typedef {object} Transaction one payment in the transaction history
 * @property {number} id
 * @property {string} created_at ISO date and time the payment started
 * @property {number|null} booking booking id; null if the booking was deleted
 * @property {string|null} guest_username null if the account was deleted
 * @property {string|null} guest_name full name; empty if the guest never gave one
 * @property {string} amount e.g. "300.00"
 * @property {string} currency e.g. "USD"
 * @property {string} status a Stripe PaymentIntent status, e.g. "succeeded" or "failed"
 * @property {string} refunded amount refunded so far, e.g. "0.00"
 * @property {string|null} card_brand e.g. "visa"; null until a card was used
 * @property {string|null} last_four
 * @property {string|null} receipt_url Stripe's receipt page; null unless the payment succeeded
 * @property {string|null} stripe_payment_intent_id to look the payment up in Stripe
 */

/** The filters the transaction history accepts, named like the API's query parameters. */
export const TRANSACTION_FILTERS = Object.freeze(['status', 'date_from', 'date_to'])

const pick = (filters) =>
  queryString(Object.fromEntries(TRANSACTION_FILTERS.map((name) => [name, filters[name]])))

/**
 * Lists every payment, newest first. Administrators only.
 * @param {{status?: string, date_from?: string, date_to?: string}} filters YYYY-MM-DD dates match
 *   the day a payment started; empty filters are left out
 * @returns {Promise<Transaction[]>}
 */
export function listTransactions(filters) {
  return apiRequest(`/api/v1/payments/transactions/?${pick(filters)}`)
}

/**
 * Downloads the same transactions as a CSV file. Administrators only.
 * @param {{status?: string, date_from?: string, date_to?: string}} filters
 * @returns {Promise<void>}
 */
export function exportTransactions(filters) {
  return apiDownload(`/api/v1/payments/transactions/export/?${pick(filters)}`, 'transactions.csv')
}
