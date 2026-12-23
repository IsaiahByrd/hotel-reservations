/**
 * Room-related API calls.
 * @module api/rooms
 */
import { apiRequest } from '@/api/client'

/**
 * Gets a room type's name, description and capacity. Guests don't see its base price.
 * @param {number} id
 * @returns {Promise<{id: number, name: string, description: string, max_guests: number}>}
 */
export function getRoomType(id) {
  return apiRequest(`/api/v1/rooms/types/${id}/`)
}

/**
 * Lists every room type, e.g. to look up names by id.
 * @returns {Promise<Array<{id: number, name: string, description: string, max_guests: number}>>}
 */
export function listRoomTypes() {
  return apiRequest('/api/v1/rooms/types/')
}
