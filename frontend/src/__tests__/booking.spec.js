import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'

import router from '@/router'
import { useAuthStore } from '@/stores/auth'
import { parseBookingQuery } from '@/utils/roomSearch'
import BookView from '@/views/BookView.vue'
import BookingView from '@/views/BookingView.vue'

const DELUXE = {
  id: 3,
  name: 'Deluxe',
  description: 'Sea view',
  base_price: '150.00',
  max_guests: 2,
  total_price: '300.00',
}
const BOOK_URL = '/book?check_in=2027-01-10&check_out=2027-01-12&guests=2&room_type=3'

function reply(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('parseBookingQuery', () => {
  it('needs a room type as well as a search', () => {
    const search = { check_in: '2027-01-10', check_out: '2027-01-12', guests: '2' }
    expect(parseBookingQuery({ ...search, room_type: '3' })).toEqual({
      checkIn: '2027-01-10',
      checkOut: '2027-01-12',
      guests: 2,
      roomTypeId: 3,
    })
    expect(parseBookingQuery(search)).toBeNull()
    expect(parseBookingQuery({ ...search, room_type: 'deluxe' })).toBeNull()
  })
})

describe('booking pages', () => {
  let fetchMock
  // POST /api/v1/bookings/ replies with this unless a test changes it
  let createReply

  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    const auth = useAuthStore()
    auth.user = { id: 7, username: 'guest' }
    auth.accessToken = 'access-1'
    createReply = () => reply(201, { id: 42, status: 'pending' })
    fetchMock = vi.fn(async (url, options) => {
      if (url.startsWith('/api/v1/bookings/search/')) return reply(200, [DELUXE])
      if (url === '/api/v1/bookings/' && options.method === 'POST') return createReply()
      if (url === '/api/v1/bookings/42/') {
        return reply(200, {
          id: 42,
          room_type: 3,
          check_in: '2027-01-10',
          check_out: '2027-01-12',
          num_guests: 2,
          total_price: '300.00',
          status: 'pending',
        })
      }
      if (url === '/api/v1/rooms/types/3/') return reply(200, DELUXE)
      return reply(404, { detail: 'Not found.' })
    })
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  async function mountAt(url, component, props = {}) {
    await router.push(url)
    const wrapper = mount(component, {
      props,
      global: { plugins: [router, [VueQueryPlugin, { queryClient: new QueryClient() }]] },
    })
    await flushPromises()
    return wrapper
  }

  const posts = () => fetchMock.mock.calls.filter(([, options]) => options.method === 'POST')

  it('shows the chosen room with its price for the stay', async () => {
    const wrapper = await mountAt(BOOK_URL, BookView)

    expect(wrapper.text()).toContain('Deluxe')
    expect(wrapper.text()).toContain('Sun, Jan 10, 2027')
    expect(wrapper.text()).toContain('$300.00 for 2 nights')
  })

  it('books the room once, then opens the new booking', async () => {
    let finish
    createReply = () => new Promise((resolve) => (finish = resolve))
    const wrapper = await mountAt(BOOK_URL, BookView)
    const button = wrapper.find('button')

    await button.trigger('click')
    await button.trigger('click')
    expect(button.text()).toBe('Booking…')
    expect(posts()).toHaveLength(1)
    expect(JSON.parse(posts()[0][1].body)).toEqual({
      room_type: 3,
      check_in: '2027-01-10',
      check_out: '2027-01-12',
      num_guests: 2,
    })

    finish(reply(201, { id: 42, status: 'pending' }))
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe('/bookings/42'))
  })

  it('explains when the room was taken before confirming', async () => {
    createReply = () => reply(400, { detail: ['No Deluxe rooms are available for those dates.'] })
    const wrapper = await mountAt(BOOK_URL, BookView)

    await wrapper.find('button').trigger('click')
    await vi.waitFor(() =>
      expect(wrapper.text()).toContain('No Deluxe rooms are available for those dates.'),
    )
  })

  it('says so when the room is no longer in the search results', async () => {
    const wrapper = await mountAt(BOOK_URL.replace('room_type=3', 'room_type=9'), BookView)

    expect(wrapper.text()).toContain('no longer available')
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('shows a booking with its room type name and status', async () => {
    const wrapper = await mountAt('/bookings/42', BookingView, { id: '42' })
    await vi.waitFor(() => expect(wrapper.text()).toContain('Deluxe'))

    expect(wrapper.text()).toContain('Booking #42')
    expect(wrapper.text()).toContain('Awaiting payment')
    expect(wrapper.text()).toContain('$300.00')
  })
})
