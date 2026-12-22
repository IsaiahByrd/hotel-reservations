import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'

import router from '@/router'
import { useAuthStore } from '@/stores/auth'
import ChangeBookingView from '@/views/ChangeBookingView.vue'

const DELUXE = {
  id: 3,
  name: 'Deluxe',
  description: 'Sea view',
  base_price: '150.00',
  max_guests: 2,
  total_price: '300.00',
}
const SUITE = { ...DELUXE, id: 5, name: 'Suite', base_price: '225.00', total_price: '450.00' }

function reply(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('ChangeBookingView', () => {
  let fetchMock
  let savedBooking
  // PATCH /api/v1/bookings/42/ replies with this unless a test changes it
  let changeReply

  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    const auth = useAuthStore()
    auth.user = { id: 7, username: 'guest' }
    auth.accessToken = 'access-1'
    savedBooking = {
      id: 42,
      guest: 7,
      room_type: 3,
      check_in: '2027-01-10',
      check_out: '2027-01-12',
      num_guests: 2,
      total_price: '300.00',
      status: 'pending',
      refundable: false,
    }
    changeReply = () => reply(200, { ...savedBooking, room_type: 5, total_price: '450.00' })
    fetchMock = vi.fn(async (url, options) => {
      if (url.startsWith('/api/v1/bookings/search/')) return reply(200, [DELUXE, SUITE])
      if (url === '/api/v1/bookings/42/' && options.method === 'PATCH') return changeReply()
      if (url === '/api/v1/bookings/42/') return reply(200, savedBooking)
      if (url === '/api/v1/rooms/types/3/') return reply(200, DELUXE)
      return reply(404, { detail: 'Not found.' })
    })
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  async function mountAt(url) {
    await router.push(url)
    const wrapper = mount(ChangeBookingView, {
      props: { id: '42' },
      global: { plugins: [router, [VueQueryPlugin, { queryClient: new QueryClient() }]] },
    })
    await flushPromises()
    return wrapper
  }

  const searches = () =>
    fetchMock.mock.calls.map(([url]) => url).filter((url) => url.includes('/search/'))
  const patches = () => fetchMock.mock.calls.filter(([, options]) => options.method === 'PATCH')
  const buttonNamed = (wrapper, name) =>
    wrapper.findAll('button').find((button) => button.text() === name)

  it("starts from the booking's stay and compares prices", async () => {
    const wrapper = await mountAt('/bookings/42/change')

    expect(wrapper.find('input[type="date"]').element.value).toBe('2027-01-10')
    expect(searches()).toEqual([
      '/api/v1/bookings/search/?check_in=2027-01-10&check_out=2027-01-12&num_guests=2&booking=42',
    ])
    expect(wrapper.text()).toContain('Current room')
    expect(wrapper.text()).toContain('Same price')
    expect(wrapper.text()).toContain('$150.00 more')
    expect(buttonNamed(wrapper, 'Your Current Booking').attributes('disabled')).toBeDefined()
  })

  it('searches new dates and keeps them in the URL', async () => {
    const wrapper = await mountAt('/bookings/42/change')
    const [checkIn, checkOut] = wrapper.findAll('input[type="date"]')

    await checkIn.setValue('2027-01-11')
    await checkOut.setValue('2027-01-13')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({
      check_in: '2027-01-11',
      check_out: '2027-01-13',
      guests: '2',
    })
    expect(searches()).toContain(
      '/api/v1/bookings/search/?check_in=2027-01-11&check_out=2027-01-13&num_guests=2&booking=42',
    )
  })

  it('saves the chosen room once, then opens the booking', async () => {
    let finish
    changeReply = () => new Promise((resolve) => (finish = resolve))
    const wrapper = await mountAt('/bookings/42/change')

    await buttonNamed(wrapper, 'Choose This Room').trigger('click')
    expect(wrapper.find('[role="dialog"]').text()).toContain('Suite')
    expect(wrapper.find('[role="dialog"]').text()).toContain('$450.00')

    await buttonNamed(wrapper, 'Save Changes').trigger('click')
    await buttonNamed(wrapper, 'Saving…').trigger('click')
    expect(patches()).toHaveLength(1)
    expect(JSON.parse(patches()[0][1].body)).toEqual({
      room_type: 5,
      check_in: '2027-01-10',
      check_out: '2027-01-12',
      num_guests: 2,
    })

    finish(reply(200, { ...savedBooking, room_type: 5, total_price: '450.00' }))
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe('/bookings/42'))
  })

  it('shows why the server refused the change', async () => {
    changeReply = () => reply(400, { detail: ['No Suite rooms are available for those dates.'] })
    const wrapper = await mountAt('/bookings/42/change')

    await buttonNamed(wrapper, 'Choose This Room').trigger('click')
    await buttonNamed(wrapper, 'Save Changes').trigger('click')
    await flushPromises()

    expect(wrapper.find('[role="dialog"]').text()).toContain(
      'No Suite rooms are available for those dates.',
    )
  })

  it("says so when the booking can't be changed any more", async () => {
    savedBooking = { ...savedBooking, status: 'cancelled' }
    const wrapper = await mountAt('/bookings/42/change')

    expect(wrapper.text()).toContain('This booking can no longer be changed.')
    expect(searches()).toEqual([])
  })
})
