import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { RouterView } from 'vue-router'

import App from '@/App.vue'
import router from '@/router'
import { useAuthStore } from '@/stores/auth'
import { addDays, todayISO } from '@/utils/roomSearch'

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

function reportRow(start, end, fields) {
  return {
    period_start: start,
    period_end: end,
    nights_booked: 0,
    nights_available: 2,
    occupancy: 0,
    revenue: '0.00',
    ...fields,
  }
}

function transaction(fields) {
  return {
    created_at: '2026-12-28T15:30:00Z',
    booking: 42,
    guest_username: 'ada',
    guest_name: 'Ada Lovelace',
    amount: '300.00',
    currency: 'USD',
    status: 'succeeded',
    refunded: '0.00',
    card_brand: 'visa',
    last_four: '4242',
    receipt_url: 'https://pay.stripe.com/receipts/1',
    stripe_payment_intent_id: 'pi_1',
    ...fields,
  }
}

describe('administrator dashboard', () => {
  let fetchMock
  let bookings
  let transactions
  let report
  let users
  // what a role change replies; a test can make it fail
  let roleReply
  // what the CSV export replies; a test can make it fail
  let exportReply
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
    transactions = [
      transaction({ id: 2, refunded: '300.00' }),
      transaction({
        id: 1,
        created_at: '2026-12-20T15:30:00Z',
        status: 'failed',
        card_brand: null,
        last_four: null,
        receipt_url: null,
      }),
    ]
    report = {
      rows: [
        reportRow('2026-03-01', '2026-03-01'),
        reportRow('2026-03-02', '2026-03-08', {
          nights_booked: 5,
          nights_available: 14,
          occupancy: 35.7,
          revenue: '450.00',
        }),
        reportRow('2026-03-09', '2026-03-10', { nights_available: 4, revenue: '-50.00' }),
      ],
      totals: { nights_booked: 5, nights_available: 20, occupancy: 25, revenue: '400.00' },
    }
    users = [
      {
        id: 1,
        username: 'admin',
        email: 'admin@example.com',
        first_name: '',
        last_name: '',
        groups: ['Administrator'],
      },
      {
        id: 7,
        username: 'ada',
        email: 'ada@example.com',
        first_name: 'Ada',
        last_name: 'Lovelace',
        groups: ['Guest'],
      },
    ]
    roleReply = (id, body) =>
      reply(200, { ...users.find((user) => user.id === id), groups: [body.role] })
    exportReply = () =>
      new Response('id,status\n2,succeeded\n', {
        status: 200,
        headers: { 'Content-Type': 'text/csv' },
      })
    fetchMock = vi.fn(async (url, options) => {
      if (url.startsWith('/api/v1/payments/transactions/export/?')) return exportReply()
      if (url.startsWith('/api/v1/reports/export/?')) return exportReply()
      if (url.startsWith('/api/v1/reports/?')) return reply(200, report)
      if (url.startsWith('/api/v1/accounts/users/?')) return reply(200, users)
      const role = url.match(/^\/api\/v1\/accounts\/users\/(\d+)\/role\/$/)
      if (role) return roleReply(Number(role[1]), JSON.parse(options.body))
      if (url.startsWith('/api/v1/payments/transactions/?')) return reply(200, transactions)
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

  describe('transactions', () => {
    const transactionRequests = () =>
      fetchMock.mock.calls
        .map(([url]) => url)
        .filter((url) => url.startsWith('/api/v1/payments/transactions/'))

    it('lists payments with totals, cards and receipts', async () => {
      const wrapper = await mountAt('/dashboard/transactions')
      const text = wrapper.text().replace(/\s+/g, ' ')

      expect(transactionRequests()).toEqual(['/api/v1/payments/transactions/?'])
      const stats = wrapper
        .findAll('.stat')
        .map((stat) => [stat.find('.stat-title').text(), stat.find('.stat-value').text()])
      expect(stats).toEqual([
        ['Collected', '$300.00'],
        ['Refunded', '$300.00'],
        ['Net', '$0.00'],
      ])
      expect(text).toContain('2 payments')
      const rows = wrapper.findAll('tbody tr')
      expect(rows[0].text()).toContain('Succeeded')
      expect(rows[0].text()).toContain('visa •••• 4242')
      expect(rows[0].find('a[href="/bookings/42"]').text()).toBe('#42')
      expect(rows[0].find('a[target="_blank"]').attributes('href')).toBe(
        'https://pay.stripe.com/receipts/1',
      )
      expect(rows[1].text()).toContain('Failed')
      expect(rows[1].find('a[target="_blank"]').exists()).toBe(false)
    })

    it('filters by status and date through the URL', async () => {
      const wrapper = await mountAt('/dashboard/transactions')

      await wrapper.find('select').setValue('failed')
      await wrapper.find('input[type="date"]').setValue('2026-12-01')
      await wrapper.find('form').trigger('submit')
      await settle()

      expect(router.currentRoute.value.query).toEqual({ status: 'failed', date_from: '2026-12-01' })
      expect(transactionRequests().at(-1)).toBe(
        '/api/v1/payments/transactions/?status=failed&date_from=2026-12-01',
      )
    })

    it('exports the filtered payments as a CSV file', async () => {
      URL.createObjectURL = vi.fn(() => 'blob:transactions')
      URL.revokeObjectURL = vi.fn()
      let saved
      const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function () {
        saved = { href: this.href, download: this.download }
      })
      const wrapper = await mountAt('/dashboard/transactions?status=succeeded')

      await wrapper
        .findAll('button')
        .find((button) => button.text() === 'Export CSV')
        .trigger('click')
      await settle()

      const [url, options] = fetchMock.mock.calls.at(-1)
      expect(url).toBe('/api/v1/payments/transactions/export/?status=succeeded')
      expect(options.headers.Authorization).toBe('Bearer access-1')
      expect(URL.createObjectURL.mock.calls[0][0]).toBeInstanceOf(Blob)
      expect(saved).toEqual({ href: 'blob:transactions', download: 'transactions.csv' })
      click.mockRestore()
    })

    it('explains when the export fails', async () => {
      exportReply = () =>
        reply(403, { detail: 'You do not have permission to perform this action.' })
      const wrapper = await mountAt('/dashboard/transactions')

      await wrapper
        .findAll('button')
        .find((button) => button.text() === 'Export CSV')
        .trigger('click')
      await settle()

      expect(wrapper.find('[role="alert"]').text()).toBe(
        'You do not have permission to perform this action.',
      )
    })
  })

  describe('reports', () => {
    const MARCH = '/dashboard/reports?start=2026-03-01&end=2026-03-10&period=week'
    const reportRequests = () =>
      fetchMock.mock.calls.map(([url]) => url).filter((url) => url.startsWith('/api/v1/reports/'))
    // date ranges are formatted with thin spaces around the dash
    const plain = (text) => text.replace(/\s+/g, ' ')

    it('shows occupancy and revenue as totals, charts and a table', async () => {
      const wrapper = await mountAt(MARCH)

      expect(reportRequests()).toEqual([
        '/api/v1/reports/?start=2026-03-01&end=2026-03-10&period=week',
      ])
      const stats = wrapper
        .findAll('.stat')
        .map((stat) => [stat.find('.stat-title').text(), stat.find('.stat-value').text()])
      expect(stats).toEqual([
        ['Occupancy', '25%'],
        ['Revenue', '$400.00'],
      ])
      expect(plain(wrapper.find('.stat-desc').text())).toBe('5 of 20 room nights')

      const [occupancy, revenue] = wrapper.findAll('[role="group"]')
      expect(occupancy.attributes('aria-label')).toBe('Occupancy')
      expect(
        occupancy.findAll('[tabindex="0"]').map((bar) => plain(bar.attributes('aria-label'))),
      ).toEqual(['Mar 1, 2026: 0%', 'Mar 2 – 8, 2026: 35.7%', 'Mar 9 – 10, 2026: 0%'])
      expect(occupancy.findAll('.bg-primary')[1].attributes('style')).toContain('height: 35.7%')

      // the top line is rounded up from the best week; the refund-only week draws no bar
      expect(revenue.attributes('aria-label')).toBe('Revenue')
      expect(wrapper.findAll('figure')[1].text()).toContain('$500')
      const revenueBars = revenue.findAll('[tabindex="0"]')
      expect(plain(revenueBars[1].attributes('data-tip'))).toBe('Mar 2 – 8, 2026: $450.00')
      expect(revenue.findAll('.bg-primary')[1].attributes('style')).toContain('height: 90%')
      expect(plain(revenueBars[2].attributes('aria-label'))).toBe('Mar 9 – 10, 2026: -$50.00')
      expect(revenue.findAll('.bg-primary')[2].attributes('style')).toContain('height: 0%')

      const cells = (row) => row.findAll('td, th').map((cell) => plain(cell.text()))
      const rows = wrapper.findAll('tbody tr')
      expect(rows).toHaveLength(3)
      expect(cells(rows[1])).toEqual(['Mar 2 – 8, 2026', '5', '14', '35.7%', '$450.00'])
      expect(cells(wrapper.find('tfoot tr'))).toEqual(['Total', '5', '20', '25%', '$400.00'])
    })

    it('names whole months', async () => {
      report.rows = [reportRow('2026-02-01', '2026-02-28'), reportRow('2026-03-01', '2026-03-10')]
      const wrapper = await mountAt(
        '/dashboard/reports?start=2026-02-01&end=2026-03-10&period=month',
      )

      expect(wrapper.findAll('tbody tr').map((row) => plain(row.find('td').text()))).toEqual([
        'February 2026',
        'Mar 1 – 10, 2026',
      ])
    })

    it('starts with the last 13 weeks', async () => {
      const today = todayISO()
      const wrapper = await mountAt('/dashboard/reports')

      expect(reportRequests()).toEqual([
        `/api/v1/reports/?start=${addDays(today, -90)}&end=${today}&period=week`,
      ])
      const [start, end] = wrapper.findAll('input[type="date"]')
      expect(start.element.value).toBe(addDays(today, -90))
      expect(end.element.value).toBe(today)
      expect(wrapper.find('select').element.value).toBe('week')
    })

    it('puts the dates and grouping in the URL', async () => {
      const wrapper = await mountAt(MARCH)

      await wrapper.find('select').setValue('month')
      await wrapper.find('form').trigger('submit')
      await settle()

      expect(router.currentRoute.value.query).toEqual({
        start: '2026-03-01',
        end: '2026-03-10',
        period: 'month',
      })
      expect(reportRequests().at(-1)).toBe(
        '/api/v1/reports/?start=2026-03-01&end=2026-03-10&period=month',
      )
    })

    it("shows the API's message for a bad range", async () => {
      fetchMock.mockImplementationOnce(async () =>
        reply(400, { detail: ['End date cannot be before start date.'] }),
      )
      const wrapper = await mountAt('/dashboard/reports?start=2026-03-10&end=2026-03-01')

      expect(wrapper.find('[role="alert"]').text()).toBe('End date cannot be before start date.')
    })

    it('exports the report as a CSV file', async () => {
      URL.createObjectURL = vi.fn(() => 'blob:report')
      URL.revokeObjectURL = vi.fn()
      let saved
      const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function () {
        saved = { href: this.href, download: this.download }
      })
      const wrapper = await mountAt(MARCH)

      await wrapper
        .findAll('button')
        .find((button) => button.text() === 'Export CSV')
        .trigger('click')
      await settle()

      expect(fetchMock.mock.calls.at(-1)[0]).toBe(
        '/api/v1/reports/export/?start=2026-03-01&end=2026-03-10&period=week',
      )
      expect(saved).toEqual({ href: 'blob:report', download: 'occupancy-and-revenue.csv' })
      click.mockRestore()
    })
  })

  describe('users', () => {
    const userRequests = () =>
      fetchMock.mock.calls
        .filter(([url]) => url.startsWith('/api/v1/accounts/users/'))
        .map(([url, options]) => [options?.method ?? 'GET', url, options?.body])
    const roleSelect = (wrapper, username) =>
      wrapper.find(`select[aria-label="Role for ${username}"]`)

    it('lists users with their roles and keeps your own role locked', async () => {
      const wrapper = await mountAt('/dashboard/users')

      expect(userRequests()).toEqual([['GET', '/api/v1/accounts/users/?', undefined]])
      expect(wrapper.text()).toContain('2 users')
      const [you, ada] = wrapper.findAll('tbody tr')
      expect(you.text()).toContain('You')
      expect(roleSelect(wrapper, 'admin').element.value).toBe('Administrator')
      expect(roleSelect(wrapper, 'admin').attributes('disabled')).toBeDefined()
      expect(ada.text()).toContain('Ada Lovelace')
      expect(roleSelect(wrapper, 'ada').element.value).toBe('Guest')
      expect(ada.find('button').attributes('disabled')).toBeDefined()
    })

    it('searches through the URL', async () => {
      const wrapper = await mountAt('/dashboard/users')

      await wrapper.find('input[type="search"]').setValue('ada')
      await wrapper.find('form').trigger('submit')
      await settle()

      expect(router.currentRoute.value.query).toEqual({ search: 'ada' })
      expect(userRequests().at(-1)[1]).toBe('/api/v1/accounts/users/?search=ada')
    })

    it("saves a user's new role", async () => {
      const wrapper = await mountAt('/dashboard/users')

      await roleSelect(wrapper, 'ada').setValue('Manager')
      const row = wrapper.findAll('tbody tr')[1]
      await row.find('button').trigger('click')
      await settle()

      expect(userRequests().at(-1)).toEqual([
        'PUT',
        '/api/v1/accounts/users/7/role/',
        JSON.stringify({ role: 'Manager' }),
      ])
      expect(roleSelect(wrapper, 'ada').element.value).toBe('Manager')
      expect(row.text()).toContain('Saved.')
      expect(row.find('button').attributes('disabled')).toBeDefined()
    })

    it("shows the API's message when a role can't be changed", async () => {
      roleReply = () => reply(400, { role: ["You can't remove your own Administrator role."] })
      const wrapper = await mountAt('/dashboard/users')

      await roleSelect(wrapper, 'ada').setValue('Administrator')
      await wrapper.findAll('tbody tr')[1].find('button').trigger('click')
      await settle()

      expect(wrapper.find('[role="alert"]').text()).toContain(
        "You can't remove your own Administrator role.",
      )
      expect(roleSelect(wrapper, 'ada').element.value).toBe('Administrator')
    })
  })
})
