/**
 * Where to go after logging in.
 * @module utils/redirect
 */

/**
 * Reads the page that asked for a login from the URL, only following paths within this site.
 * @param {Record<string, unknown>} query the route's query, e.g. `{redirect: '/search'}`
 * @returns {string | {name: string}} that page, or home
 */
export function loginRedirect({ redirect }) {
  const isLocal =
    typeof redirect === 'string' && redirect.startsWith('/') && !redirect.startsWith('//')
  return isLocal ? redirect : { name: 'home' }
}
