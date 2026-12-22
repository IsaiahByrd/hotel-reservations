import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'

import router from '@/router'
import { useAuthStore } from '@/stores/auth'
import MyBookingsView from '@/views/MyBookingsView.vue'

function reply(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function booking(fields) {
  return {
    guest: 7,
    room_type: 3,
    check_in: '2027-01-10',
    check_out: '2027-01-12',
    num_guests: 2,
    total_price: '300.00',
    status: 'pending',
    refundable: false,
    ...fields,
  }
}

describe('MyBookingsView', () => {
  let fetchMock
  // what the list endpoint returns for each tab
  let lists

  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    const auth = useAuthStore()
    auth.user = { id: 7, username: 'guest' }
    auth.accessToken = 'access-1'
    lists = {
      upcoming: [booking({ id: 42 })],
      past: [
        booking({ id: 41, check_in: '2026-11-01', check_out: '2026-11-03', status: 'cancelled' }),
      ],
    }
    fetchMock = vi.fn(async (url) => {
      if (url === '/api/v1/bookings/?when=upcoming') return reply(200, lists.upcoming)
      if (url === '/api/v1/bookings/?when=past') return reply(200, lists.past)
      if (url === '/api/v1/rooms/types/') return reply(200, [{ id: 3, name: 'Deluxe' }])
      return reply(404, { detail: 'Not found.' })
    })
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  async function mountAt(url) {
    await router.push(url)
    const wrapper = mount(MyBookingsView, {
      global: { plugins: [router, [VueQueryPlugin, { queryClient: new QueryClient() }]] },
    })
    await flushPromises()
    return wrapper
  }

  const requested = () => fetchMock.mock.calls.map(([url]) => url)

  it('lists upcoming bookings by default with their room names', async () => {
    const wrapper = await mountAt('/bookings')

    expect(requested()).toContain('/api/v1/bookings/?when=upcoming')
    expect(wrapper.text()).toContain('Deluxe')
    expect(wrapper.text()).toContain('Sun, Jan 10, 2027 → Tue, Jan 12, 2027')
    expect(wrapper.text()).toContain('Awaiting payment')
    expect(wrapper.find('a[href="/bookings/42"]').text()).toBe('View Booking')
  })

  it('switches to past bookings and keeps the tab in the URL', async () => {
    const wrapper = await mountAt('/bookings')

    await wrapper.findAll('[role="tab"]')[1].trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.fullPath).toBe('/bookings?when=past')
    expect(requested()).toContain('/api/v1/bookings/?when=past')
    expect(wrapper.text()).toContain('Cancelled')
    expect(wrapper.find('a[href="/bookings/41"]').exists()).toBe(true)
  })

  it('points to the search when there are no upcoming bookings', async () => {
    lists.upcoming = []
    const wrapper = await mountAt('/bookings')

    expect(wrapper.text()).toContain('You have no upcoming bookings.')
    expect(wrapper.find('a[href="/search"]').text()).toBe('Find a Room')
  })

  it("leaves out other guests' bookings that administrators receive", async () => {
    lists.upcoming = [booking({ id: 42 }), booking({ id: 43, guest: 8 })]
    const wrapper = await mountAt('/bookings')

    expect(wrapper.find('a[href="/bookings/42"]').exists()).toBe(true)
    expect(wrapper.find('a[href="/bookings/43"]').exists()).toBe(false)
  })
})
