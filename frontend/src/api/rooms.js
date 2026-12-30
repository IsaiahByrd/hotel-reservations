/**
 * Room-related API calls: room types, rooms and amenities.
 * @module api/rooms
 */
import { apiRequest } from '@/api/client'

/**
 * @typedef {object} RoomType
 * @property {number} id
 * @property {string} name
 * @property {string} description
 * @property {number} max_guests
 * @property {string} [base_price] nightly price, e.g. "150.00"; only managers and administrators get it
 */

/**
 * @typedef {object} Room
 * @property {number} id
 * @property {string} room_number
 * @property {number} room_type room type id
 * @property {boolean} available false hides the room from guests and from searches
 */

/**
 * @typedef {object} Amenity
 * @property {number} id
 * @property {string} name
 * @property {string} description
 */

/**
 * @typedef {object} RoomTypeAmenity an amenity assigned to a room type
 * @property {number} id
 * @property {number} room_type
 * @property {number} amenity
 */

/**
 * Gets a room type's name, description and capacity. Guests don't see its base price.
 * @param {number} id
 * @returns {Promise<RoomType>}
 */
export function getRoomType(id) {
  return apiRequest(`/api/v1/rooms/types/${id}/`)
}

/**
 * Lists every room type, e.g. to look up names by id.
 * @returns {Promise<RoomType[]>}
 */
export function listRoomTypes() {
  return apiRequest('/api/v1/rooms/types/')
}

/**
 * List, create, update and delete calls for one kind of record. Writes need a manager or
 * administrator; the API refuses them for anyone else.
 * @param {string} path collection path ending in a slash, e.g. `/api/v1/rooms/amenities/`
 */
function resource(path) {
  return {
    /** @returns {Promise<object[]>} */
    list: () => apiRequest(path),
    /**
     * @param {object} fields
     * @returns {Promise<object>}
     */
    create: (fields) => apiRequest(path, { method: 'POST', body: fields }),
    /**
     * Changes only the fields sent.
     * @param {number} id
     * @param {object} fields
     * @returns {Promise<object>}
     */
    update: (id, fields) => apiRequest(`${path}${id}/`, { method: 'PATCH', body: fields }),
    /**
     * @param {number} id
     * @returns {Promise<null>}
     * @throws {ApiError} 409 when bookings or rooms still use the record
     */
    remove: (id) => apiRequest(`${path}${id}/`, { method: 'DELETE' }),
  }
}

/** Room types. Create and update take `{name, description, max_guests, base_price}`. */
export const roomTypes = resource('/api/v1/rooms/types/')

/** Rooms. Create and update take `{room_number, room_type_id, available}`. */
export const rooms = resource('/api/v1/rooms/')

/**
 * Adds rooms on a floor. The API gives them the floor's lowest free numbers (floor 2 uses
 * 201–299), so a deleted room's number is used again.
 * @param {{room_type_id: number, floor: number, count: number, available: boolean}} fields
 * @returns {Promise<Room[]>} the new rooms
 * @throws {ApiError} e.g. when the floor doesn't have that many free numbers
 */
export function addRooms(fields) {
  return apiRequest('/api/v1/rooms/bulk/', { method: 'POST', body: fields })
}

/** Amenities. Create and update take `{name, description}`. */
export const amenities = resource('/api/v1/rooms/amenities/')

/** Amenities assigned to room types. Create takes `{room_type_id, amenity_id}`. */
export const roomTypeAmenities = resource('/api/v1/rooms/types/amenities/')

/** TanStack Query keys for room data. Room types keep the key the guest pages already use. */
export const roomKeys = Object.freeze({
  roomTypes: ['room-types'],
  rooms: ['rooms'],
  amenities: ['amenities'],
  roomTypeAmenities: ['room-type-amenities'],
})

/**
 * Refetches all room data and room searches after a manager changes something, so every page,
 * including the guests' search, shows the change right away.
 * @param {import('@tanstack/vue-query').QueryClient} queryClient
 * @returns {Promise<void>}
 */
export async function refreshRoomData(queryClient) {
  await Promise.all(
    [...Object.values(roomKeys), ['room-search']].map((queryKey) =>
      queryClient.invalidateQueries({ queryKey }),
    ),
  )
}
