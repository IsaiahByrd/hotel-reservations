import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import App from '@/App.vue'
import router from '@/router'
import { useAuthStore } from '@/stores/auth'

const reply = (status, body) => new Response(JSON.stringify(body), { status })

beforeEach(() => {
  localStorage.clear()
  vi.stubEnv('VITE_GOOGLE_CLIENT_ID', '')
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

it('goes from login to the code page and on to the page that asked for a login', async () => {
  const pinia = createPinia()
  setActivePinia(pinia)
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(
      reply(401, {
        status: 401,
        data: { flows: [{ id: 'verify_email', is_pending: true }] },
        meta: { session_token: 'session-1' },
      }),
    )
    .mockResolvedValueOnce(
      reply(400, { status: 400, errors: [{ message: 'Incorrect code.', param: 'key' }] }),
    )
    .mockResolvedValueOnce(
      reply(200, {
        status: 200,
        data: { user: { id: 7, username: 'guest' } },
        meta: { access_token: 'access-1', refresh_token: 'refresh-1' },
      }),
    )
  vi.stubGlobal('fetch', fetchMock)
  await router.push('/login?redirect=/?from=login')
  const wrapper = mount(App, { global: { plugins: [pinia, router] } })
  await flushPromises()

  const [identifier, password] = wrapper.findAll('input')
  await identifier.setValue('guest')
  await password.setValue('secret')
  await wrapper.find('form').trigger('submit')
  await vi.waitFor(() => expect(wrapper.text()).toContain('Verify your email'))

  await wrapper.find('input').setValue('WRONG')
  await wrapper.find('form').trigger('submit')
  await flushPromises()
  expect(wrapper.find('[role="alert"]').text()).toBe('Incorrect code.')

  await wrapper.find('input').setValue(' ABC-123 ')
  await wrapper.find('form').trigger('submit')
  await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe('/?from=login'))
  expect(JSON.parse(fetchMock.mock.calls[2][1].body)).toEqual({ key: 'ABC-123' })
  expect(useAuthStore().isLoggedIn).toBe(true)
})
