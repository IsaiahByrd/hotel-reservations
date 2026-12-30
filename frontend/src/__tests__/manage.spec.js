import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { RouterView } from 'vue-router'

import App from '@/App.vue'
import router from '@/router'
import { useAuthStore } from '@/stores/auth'

function reply(status, body) {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

// longest paths first, so /types/amenities/ isn't read as a room type
const COLLECTIONS = [
  ['/api/v1/rooms/types/amenities/', 'assignments'],
  ['/api/v1/rooms/amenities/', 'amenities'],
  ['/api/v1/rooms/types/', 'types'],
  ['/api/v1/rooms/', 'rooms'],
]

// write-only *_id fields come back without the suffix, as from the API
const fromBody = (body) =>
  Object.fromEntries(Object.entries(body).map(([key, value]) => [key.replace(/_id$/, ''), value]))

describe('manager pages', () => {
  let db
  let nextId
  // `${method} ${url}` -> a reply that replaces the fake API's, e.g. to test errors
  let overrides
  let fetchMock
  // unmounted after each test, so old pages don't react to the shared router
  let mounted

  /** A tiny in-memory rooms API. */
  async function fakeApi(url, { method = 'GET', body } = {}) {
    const override = overrides[`${method} ${url}`]
    if (override) return override()
    for (const [path, name] of COLLECTIONS) {
      if (!url.startsWith(path)) continue
      const id = url.slice(path.length).match(/^(\d+)\/$/)?.[1]
      if (url !== path && !id) continue
      const records = db[name]
      if (!id && method === 'GET') return reply(200, records)
      if (!id && method === 'POST') {
        const created = { id: nextId++, ...fromBody(JSON.parse(body)) }
        records.push(created)
        return reply(201, created)
      }
      const index = records.findIndex((record) => record.id === Number(id))
      if (method === 'PATCH') {
        records[index] = { ...records[index], ...fromBody(JSON.parse(body)) }
        return reply(200, records[index])
      }
      if (method === 'DELETE') {
        records.splice(index, 1)
        return reply(204)
      }
    }
    return reply(404, { detail: 'Not found.' })
  }

  beforeEach(async () => {
    localStorage.clear()
    setActivePinia(createPinia())
    const auth = useAuthStore()
    auth.user = { id: 8, username: 'manager' }
    auth.roles = ['Manager']
    auth.accessToken = 'access-1'
    nextId = 100
    overrides = {}
    db = {
      types: [
        { id: 3, name: 'Deluxe', description: 'Sea view', max_guests: 2, base_price: '150.00' },
        { id: 4, name: 'Suite', description: 'Big', max_guests: 4, base_price: '300.00' },
      ],
      rooms: [
        { id: 1, room_number: '101', room_type: 3, available: true },
        { id: 2, room_number: '102', room_type: 3, available: true },
        { id: 3, room_number: '201', room_type: 4, available: true },
      ],
      amenities: [
        { id: 10, name: 'Wi-Fi', description: 'Fast' },
        { id: 11, name: 'Balcony', description: 'Outside' },
      ],
      assignments: [{ id: 20, room_type: 3, amenity: 10 }],
    }
    fetchMock = vi.fn(fakeApi)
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

  async function mountAt(url) {
    await router.push(url)
    const wrapper = mount(RouterView, {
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

  /** the non-GET requests, as [method, url, parsed body] */
  const writes = () =>
    fetchMock.mock.calls
      .filter(([, options]) => options?.method && options.method !== 'GET')
      .map(([url, options]) => [
        options.method,
        url,
        options.body ? JSON.parse(options.body) : null,
      ])

  const button = (wrapper, text) =>
    wrapper.findAll('button').find((candidate) => candidate.text() === text)

  it('shows the Manage link to managers only', async () => {
    await router.push('/')
    const wrapper = mount(App, {
      global: { plugins: [router, [VueQueryPlugin, { queryClient: new QueryClient() }]] },
    })
    mounted.push(wrapper)
    await settle()
    expect(wrapper.find('a[href="/manage"]').text()).toBe('Manage')

    useAuthStore().roles = ['Guest']
    await flushPromises()
    expect(wrapper.find('a[href="/manage"]').exists()).toBe(false)
  })

  it('lists room types with their room counts', async () => {
    const wrapper = await mountAt('/manage')

    expect(router.currentRoute.value.name).toBe('manage-room-types')
    const rows = wrapper
      .findAll('tbody tr')
      .map((row) => row.findAll('td').map((cell) => cell.text()))
    expect(rows).toEqual([
      ['Deluxe', '2', '$150.00', '2'],
      ['Suite', '4', '$300.00', '1'],
    ])
  })

  it('adds a room type and opens its page', async () => {
    const wrapper = await mountAt('/manage/room-types')

    await button(wrapper, 'Add Room Type').trigger('click')
    const dialog = wrapper.find('[role="dialog"]')
    const inputs = dialog.findAll('input')
    await inputs[0].setValue('Family')
    await dialog.find('textarea').setValue('Two bedrooms')
    await inputs[1].setValue(5)
    await inputs[2].setValue(220)
    await dialog.find('form').trigger('submit')
    await settle()

    expect(writes()).toEqual([
      [
        'POST',
        '/api/v1/rooms/types/',
        { name: 'Family', description: 'Two bedrooms', max_guests: 5, base_price: 220 },
      ],
    ])
    expect(router.currentRoute.value.fullPath).toBe('/manage/room-types/100')
    expect(wrapper.find('h2').text()).toBe('Family')
  })

  it("saves a room type's details only once something changed", async () => {
    const wrapper = await mountAt('/manage/room-types/3')
    const save = () => button(wrapper, 'Save Changes')

    expect(save().attributes('disabled')).toBeDefined()
    await wrapper.find('input').setValue('Deluxe King')
    await save().trigger('submit')
    await settle()

    expect(writes()).toEqual([
      [
        'PATCH',
        '/api/v1/rooms/types/3/',
        { name: 'Deluxe King', description: 'Sea view', max_guests: 2, base_price: '150.00' },
      ],
    ])
    expect(wrapper.text()).toContain('Saved.')
  })

  it('adds and removes only the amenities that changed', async () => {
    const wrapper = await mountAt('/manage/room-types/3')
    const [wifi, balcony] = wrapper.findAll('input[type="checkbox"]')

    expect(wifi.element.checked).toBe(true)
    await wifi.setValue(false)
    await balcony.setValue(true)
    await button(wrapper, 'Save Amenities').trigger('submit')
    await settle()

    expect(writes()).toEqual([
      ['POST', '/api/v1/rooms/types/amenities/', { room_type_id: 3, amenity_id: 11 }],
      ['DELETE', '/api/v1/rooms/types/amenities/20/', null],
    ])
    expect(db.assignments).toEqual([{ id: 100, room_type: 3, amenity: 11 }])
  })

  it("explains why a room type that's in use can't be deleted", async () => {
    overrides['DELETE /api/v1/rooms/types/3/'] = () =>
      reply(409, { detail: 'This record is still referenced and cannot be deleted.' })
    const wrapper = await mountAt('/manage/room-types/3')

    await button(wrapper, 'Delete Room Type').trigger('click')
    await wrapper.find('[role="dialog"] form').trigger('submit')
    await settle()

    expect(wrapper.find('[role="dialog"] [role="alert"]').text()).toBe(
      'This record is still referenced and cannot be deleted.',
    )
    expect(router.currentRoute.value.fullPath).toBe('/manage/room-types/3')
  })

  it('filters rooms by type from the URL and turns availability off', async () => {
    const wrapper = await mountAt('/manage/rooms?type=3')

    expect(wrapper.findAll('tbody tr').map((row) => row.find('td').text())).toEqual(['101', '102'])
    await wrapper.find('input[aria-label="Room 101 available"]').setValue(false)
    await settle()

    expect(writes()).toEqual([['PATCH', '/api/v1/rooms/1/', { available: false }]])
    expect(wrapper.find('input[aria-label="Room 101 available"]').element.checked).toBe(false)
  })

  it('adds a room with a number of your choosing', async () => {
    const wrapper = await mountAt('/manage/rooms?type=4')

    await button(wrapper, 'Add Rooms').trigger('click')
    await wrapper.find('[role="dialog"] input[placeholder="Next free number"]').setValue('250')
    // the typed number decides the floor
    const floor = wrapper.findAll('[role="dialog"] input[type="number"]')[1]
    expect(floor.attributes('disabled')).toBeDefined()
    await wrapper.find('[role="dialog"] form').trigger('submit')
    await settle()

    expect(writes()).toEqual([
      ['POST', '/api/v1/rooms/', { room_number: '250', room_type_id: 4, available: true }],
    ])
    expect(wrapper.findAll('tbody tr').map((row) => row.find('td').text())).toEqual(['201', '250'])
    expect(wrapper.find('.alert-success').text()).toBe('Added room 250.')
  })

  it("adds several rooms with the floor's next free numbers", async () => {
    overrides['POST /api/v1/rooms/bulk/'] = () => {
      const added = [
        { id: nextId++, room_number: '202', room_type: 4, available: true },
        { id: nextId++, room_number: '203', room_type: 4, available: true },
      ]
      db.rooms.push(...added)
      return reply(201, added)
    }
    const wrapper = await mountAt('/manage/rooms?type=4')

    await button(wrapper, 'Add Rooms').trigger('click')
    const [count, floor] = wrapper.findAll('[role="dialog"] input[type="number"]')
    await wrapper.find('input[placeholder="Next free number"]').setValue('250')
    await count.setValue('2')
    await floor.setValue('2')
    // a typed number only makes sense for one room, so it's cleared and locked
    const number = wrapper.find('input[placeholder="Only for one room"]')
    expect(number.element.value).toBe('')
    expect(number.attributes('disabled')).toBeDefined()
    expect(floor.attributes('disabled')).toBeUndefined()
    await wrapper.find('[role="dialog"] form').trigger('submit')
    await settle()

    expect(writes()).toEqual([
      ['POST', '/api/v1/rooms/bulk/', { room_type_id: 4, floor: 2, count: 2, available: true }],
    ])
    expect(wrapper.findAll('tbody tr').map((row) => row.find('td').text())).toEqual([
      '201',
      '202',
      '203',
    ])
    expect(wrapper.find('.alert-success').text()).toBe('Added rooms 202, 203.')
  })

  it("shows the API's message when a floor is full", async () => {
    overrides['POST /api/v1/rooms/bulk/'] = () =>
      reply(400, { count: ['Floor 1 only has 2 free room numbers.'] })
    const wrapper = await mountAt('/manage/rooms?type=3')

    await button(wrapper, 'Add Rooms').trigger('click')
    await wrapper.find('[role="dialog"] input[type="number"]').setValue('5')
    await wrapper.find('[role="dialog"] form').trigger('submit')
    await settle()

    expect(wrapper.find('[role="dialog"]').text()).toContain(
      'Floor 1 only has 2 free room numbers.',
    )
    expect(db.rooms).toHaveLength(3)
  })

  it("changes a room's number", async () => {
    const wrapper = await mountAt('/manage/rooms')

    await wrapper.findAll('tbody tr')[0].findAll('button')[0].trigger('click')
    await wrapper.find('[role="dialog"] input').setValue('105')
    await wrapper.find('[role="dialog"] form').trigger('submit')
    await settle()

    expect(writes()).toEqual([
      ['PATCH', '/api/v1/rooms/1/', { room_number: '105', room_type_id: 3, available: true }],
    ])
    expect(wrapper.findAll('tbody tr')[1].find('td').text()).toBe('105')
  })

  it('edits an amenity', async () => {
    const wrapper = await mountAt('/manage/amenities')

    await wrapper.findAll('tbody tr')[0].findAll('button')[0].trigger('click')
    await wrapper.find('[role="dialog"] input').setValue('Free Wi-Fi')
    await wrapper.find('[role="dialog"] form').trigger('submit')
    await settle()

    expect(writes()).toEqual([
      ['PATCH', '/api/v1/rooms/amenities/10/', { name: 'Free Wi-Fi', description: 'Fast' }],
    ])
    expect(wrapper.find('tbody td').text()).toBe('Free Wi-Fi')
  })
})
