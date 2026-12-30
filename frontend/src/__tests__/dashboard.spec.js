import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { RouterView } from 'vue-router'

import App from '@/App.vue'
import router from '@/router'
import { useAuthStore } from '@/stores/auth'

function reply(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function booking(fields) {
  return {
    guest: 7,
    guest_username: 'ada',
    guest_name: 'Ada Lovelace',
    room_number: '101',
    room_type: 3,
    room_type_name: 'Deluxe',
    check_in: '2027-01-10',
    check_out: '2027-01-12',
    num_guests: 2,
    total_price: '300.00',
    status: 'confirmed',
    refundable: true,
    ...fields,
  }
}

describe('administrator dashboard', () => {
  let fetchMock
  let bookings
  let mounted

  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    const auth = useAuthStore()
    auth.user = { id: 1, username: 'admin' }
    auth.roles = ['Administrator']
    auth.accessToken = 'access-1'
    bookings = [
      booking({ id: 42 }),
      booking({ id: 43, guest: 8, guest_username: 'bob', guest_name: '', room_number: '201' }),
    ]
    fetchMock = vi.fn(async (url) => {
      if (url.startsWith('/api/v1/bookings/?')) return reply(200, bookings)
      if (url === '/api/v1/bookings/42/') return reply(200, bookings[0])
      if (url === '/api/v1/rooms/types/3/') return reply(200, { id: 3, name: 'Deluxe' })
      return reply(404, { detail: 'Not found.' })
    })
    vi.stubGlobal('fetch', fetchMock)
    mounted = []
  })

  afterEach(() => {
    mounted.forEach((wrapper) => wrapper.unmount())
    vi.unstubAllGlobals()
  })

  async function settle() {
    await flushPromises()
    await vi.dynamicImportSettled()
    await flushPromises()
  }

  async function mountAt(url, component = RouterView) {
    await router.push(url)
    const wrapper = mount(component, {
      global: {
        plugins: [
          router,
          [
            VueQueryPlugin,
            { queryClient: new QueryClient({ defaultOptions: { queries: { retry: false } } }) },
          ],
        ],
      },
    })
    mounted.push(wrapper)
    await settle()
    return wrapper
  }

  const listRequests = () =>
    fetchMock.mock.calls.map(([url]) => url).filter((url) => url.startsWith('/api/v1/bookings/?'))

  it('shows the Dashboard link to administrators only', async () => {
    const wrapper = await mountAt('/', App)
    expect(wrapper.find('a[href="/dashboard"]').text()).toBe('Dashboard')

    useAuthStore().roles = ['Manager']
    await flushPromises()
    expect(wrapper.find('a[href="/dashboard"]').exists()).toBe(false)
  })

  it('keeps managers out of the dashboard', async () => {
    useAuthStore().roles = ['Manager']
    await router.push('/dashboard/bookings')
    expect(router.currentRoute.value.name).toBe('home')
  })

  it("lists every guest's bookings with names and rooms", async () => {
    const wrapper = await mountAt('/dashboard')

    expect(router.currentRoute.value.name).toBe('dashboard-bookings')
    expect(listRequests()).toEqual(['/api/v1/bookings/?'])
    expect(wrapper.text()).toContain('2 bookings')
    const rows = wrapper.findAll('tbody tr')
    expect(rows[0].text()).toContain('#42')
    expect(rows[0].text()).toContain('Ada Lovelace')
    expect(rows[0].text()).toContain('ada')
    expect(rows[0].text()).toContain('Deluxe')
    expect(rows[0].text()).toContain('Confirmed')
    expect(rows[1].text()).toContain('bob')
    expect(rows[1].find('a').attributes('href')).toBe('/bookings/43')
  })

  it('puts the filters in the URL and sends them to the API', async () => {
    const wrapper = await mountAt('/dashboard/bookings')

    await wrapper.find('input[type="search"]').setValue('ada')
    await wrapper.findAll('select')[0].setValue('cancelled')
    await wrapper.find('input[type="date"]').setValue('2027-01-01')
    await wrapper.findAll('select')[1].setValue('-total_price')
    await wrapper.find('form').trigger('submit')
    await settle()

    expect(router.currentRoute.value.query).toEqual({
      search: 'ada',
      status: 'cancelled',
      date_from: '2027-01-01',
      sort: '-total_price',
    })
    expect(listRequests().at(-1)).toBe(
      '/api/v1/bookings/?search=ada&status=cancelled&date_from=2027-01-01&sort=-total_price',
    )
  })

  it('fills the filters from a bookmarked URL and clears them', async () => {
    const wrapper = await mountAt('/dashboard/bookings?room_number=101&status=pending')

    expect(listRequests()).toEqual(['/api/v1/bookings/?room_number=101&status=pending'])
    expect(wrapper.findAll('input')[1].element.value).toBe('101')

    await wrapper
      .findAll('button')
      .find((button) => button.text() === 'Clear')
      .trigger('click')
    await settle()

    expect(router.currentRoute.value.query).toEqual({})
    expect(wrapper.findAll('input')[1].element.value).toBe('')
  })

  it('says when nothing matches', async () => {
    bookings = []
    const wrapper = await mountAt('/dashboard/bookings?search=nobody')

    expect(wrapper.text()).toContain('No bookings match these filters.')
  })

  it("shows whose booking it is when an administrator opens a guest's booking", async () => {
    const wrapper = await mountAt('/bookings/42')
    const text = wrapper.text().replace(/\s+/g, ' ')

    expect(text).toContain('Guest')
    expect(text).toContain('Ada Lovelace (ada)')
    expect(text).toContain('Deluxe · Room 101')
    expect(wrapper.find('a[href="/dashboard/bookings"]').text()).toBe('All Bookings')
    expect(wrapper.find('a[href="/bookings"]').exists()).toBe(false)
  })
})
