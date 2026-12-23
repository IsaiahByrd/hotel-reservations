import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'

import { useAuthStore } from '@/stores/auth'
import AccountView from '@/views/AccountView.vue'

function reply(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('AccountView', () => {
  let fetchMock
  let account
  // PATCH replies with this unless a test changes it
  let patchReply

  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    const auth = useAuthStore()
    auth.user = { id: 7, username: 'guest' }
    auth.accessToken = 'access-1'
    account = {
      user: {
        id: 7,
        username: 'guest',
        email: 'guest@example.com',
        first_name: 'Ada',
        last_name: 'Lee',
      },
      profile: null,
      preferences: { user: 7, preferences: { newsletter: true } },
    }
    patchReply = (body) => reply(200, { ...account, ...body })
    fetchMock = vi.fn(async (url, options) => {
      if (url === '/api/v1/accounts/users/7/' && options.method === 'PATCH') {
        return patchReply(JSON.parse(options.body))
      }
      if (url === '/api/v1/accounts/users/7/') return reply(200, account)
      if (url === '/api/v1/rooms/types/') return reply(200, [{ id: 3, name: 'Deluxe' }])
      return reply(404, { detail: 'Not found.' })
    })
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  async function mountPage() {
    const wrapper = mount(AccountView, {
      global: { plugins: [[VueQueryPlugin, { queryClient: new QueryClient() }]] },
    })
    await flushPromises()
    return wrapper
  }

  const patches = () =>
    fetchMock.mock.calls
      .filter(([, options]) => options.method === 'PATCH')
      .map(([, options]) => JSON.parse(options.body))
  const card = (wrapper, title) =>
    wrapper.findAll('form').find((form) => form.find('h2').text() === title)

  it('fills the forms from the account and shows the username read-only', async () => {
    const wrapper = await mountPage()
    const personal = card(wrapper, 'Personal details')

    expect(personal.text()).toContain('Username: guest')
    expect(personal.find('input[autocomplete="email"]').element.value).toBe('guest@example.com')
    expect(personal.find('input[autocomplete="given-name"]').element.value).toBe('Ada')
    expect(wrapper.find('input[autocomplete="username"]').exists()).toBe(false)
  })

  it('only allows saving a card once something in it changed', async () => {
    const wrapper = await mountPage()
    const button = card(wrapper, 'Personal details').find('button')

    expect(button.attributes('disabled')).toBeDefined()
    await card(wrapper, 'Personal details').find('input[type="tel"]').setValue('555-0100')
    expect(button.attributes('disabled')).toBeUndefined()
  })

  it('saves personal details, sending blank optional fields as null', async () => {
    const wrapper = await mountPage()
    const personal = card(wrapper, 'Personal details')

    await personal.find('input[autocomplete="family-name"]').setValue('  Lovelace ')
    await personal.find('input[type="tel"]').setValue('555-0100')
    await personal.trigger('submit')
    await flushPromises()

    expect(patches()).toEqual([
      {
        user: { first_name: 'Ada', last_name: 'Lovelace', email: 'guest@example.com' },
        profile: { phone_number: '555-0100', date_of_birth: null },
      },
    ])
    expect(card(wrapper, 'Personal details').text()).toContain('Saved.')
  })

  it('shows why the server refused a change on that card', async () => {
    patchReply = () => reply(400, { email: ["Email 'taken@example.com' is already in use."] })
    const wrapper = await mountPage()
    const personal = card(wrapper, 'Personal details')

    await personal.find('input[type="email"]').setValue('taken@example.com')
    await personal.trigger('submit')
    await flushPromises()

    expect(card(wrapper, 'Personal details').find('[role="alert"]').text()).toContain(
      "Email 'taken@example.com' is already in use.",
    )
    expect(card(wrapper, 'Address').find('[role="alert"]').exists()).toBe(false)
  })

  it("keeps preferences the page doesn't manage", async () => {
    const wrapper = await mountPage()
    const prefs = card(wrapper, 'Preferences')

    await prefs.findAll('select')[0].setValue(3)
    await prefs.find('textarea').setValue('Quiet room')
    await prefs.trigger('submit')
    await flushPromises()

    expect(patches()).toEqual([
      {
        preferences: {
          preferences: {
            newsletter: true,
            preferred_room_type: 3,
            floor: 'any',
            special_requests: 'Quiet room',
          },
        },
      },
    ])
  })
})
