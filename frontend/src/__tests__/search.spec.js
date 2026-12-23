import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'

import router from '@/router'
import { useAuthStore } from '@/stores/auth'
import { nightsBetween, parseSearchQuery } from '@/utils/roomSearch'
import SearchView from '@/views/SearchView.vue'

describe('parseSearchQuery', () => {
  it('reads a complete search', () => {
    expect(
      parseSearchQuery({ check_in: '2027-01-10', check_out: '2027-01-12', guests: '2' }),
    ).toEqual({ checkIn: '2027-01-10', checkOut: '2027-01-12', guests: 2 })
  })

  it('ignores missing or malformed values', () => {
    expect(parseSearchQuery({})).toBeNull()
    expect(parseSearchQuery({ check_in: 'soon', check_out: '2027-01-12', guests: '2' })).toBeNull()
    expect(
      parseSearchQuery({ check_in: '2027-01-10', check_out: '2027-01-12', guests: '0' }),
    ).toBeNull()
    expect(
      parseSearchQuery({ check_in: '2027-01-10', check_out: '2027-01-12', guests: '1.5' }),
    ).toBeNull()
  })
})

describe('nightsBetween', () => {
  it('counts nights across a month end', () => {
    expect(nightsBetween('2027-01-30', '2027-02-02')).toBe(3)
  })
})

describe('SearchView', () => {
  let fetchMock

  beforeEach(() => {
    localStorage.clear()
    const pinia = createPinia()
    setActivePinia(pinia)
    const auth = useAuthStore()
    auth.user = { id: 7, username: 'guest' }
    auth.accessToken = 'access-1'
    fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  async function mountAt(url) {
    await router.push(url)
    const wrapper = mount(SearchView, {
      global: {
        plugins: [router, [VueQueryPlugin, { queryClient: new QueryClient() }]],
      },
    })
    await flushPromises()
    return wrapper
  }

  it('searches with the dates in the URL and lists the results', async () => {
    fetchMock.mockResolvedValue(
      new Response(
        JSON.stringify([
          {
            id: 1,
            name: 'Deluxe',
            description: 'Sea view',
            base_price: '150.00',
            max_guests: 2,
            total_price: '300.00',
          },
        ]),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    const wrapper = await mountAt('/search?check_in=2027-01-10&check_out=2027-01-12&guests=2')
    await vi.waitFor(() => expect(wrapper.text()).toContain('Deluxe'))

    expect(fetchMock.mock.calls[0][0]).toBe(
      '/api/v1/bookings/search/?check_in=2027-01-10&check_out=2027-01-12&num_guests=2',
    )
    expect(wrapper.text()).toContain('$300.00 for 2 nights')
    expect(wrapper.text()).toContain('$150.00 per night')
    expect(wrapper.find('input[type="date"]').element.value).toBe('2027-01-10')
    expect(wrapper.find('a.btn').attributes('href')).toBe(
      '/book?check_in=2027-01-10&check_out=2027-01-12&guests=2&room_type=1',
    )
  })

  it("doesn't search until dates are chosen", async () => {
    const wrapper = await mountAt('/search')

    expect(fetchMock).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('Choose your dates')
  })

  it('rejects a check-out before check-in without searching', async () => {
    const wrapper = await mountAt('/search')
    const [checkIn, checkOut] = wrapper.findAll('input[type="date"]')
    await checkIn.setValue('2027-01-12')
    await checkOut.setValue('2027-01-10')
    await wrapper.find('form').trigger('submit')

    expect(wrapper.text()).toContain('Check-out must be after check-in.')
    expect(router.currentRoute.value.query).toEqual({})
    expect(fetchMock).not.toHaveBeenCalled()
  })
})
