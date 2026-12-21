import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import GoogleSignInButton from '@/components/GoogleSignInButton.vue'

function reply(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('GoogleSignInButton', () => {
  let fetchMock
  let googleId

  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
    // stands in for Google's script, which isn't loaded in tests
    googleId = { initialize: vi.fn(), renderButton: vi.fn() }
    window.google = { accounts: { id: googleId } }
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.unstubAllEnvs()
    delete window.google
  })

  async function mountButton() {
    const wrapper = mount(GoogleSignInButton)
    await flushPromises()
    return wrapper
  }

  /** what Google's script does when the user picks an account */
  const pickGoogleAccount = () =>
    googleId.initialize.mock.calls[0][0].callback({ credential: 'id-token' })

  it('is hidden when no Google client ID is set', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', '')
    const wrapper = await mountButton()

    expect(wrapper.find('.google-sign-in').exists()).toBe(false)
    expect(googleId.initialize).not.toHaveBeenCalled()
  })

  it("renders Google's button with the client ID", async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'client-1')
    const wrapper = await mountButton()

    expect(googleId.initialize).toHaveBeenCalledWith(
      expect.objectContaining({ client_id: 'client-1' }),
    )
    expect(googleId.renderButton).toHaveBeenCalledWith(
      wrapper.find('.google-sign-in div').element,
      expect.objectContaining({ text: 'signin_with' }),
    )
  })

  it('signs in with the token Google returns', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'client-1')
    fetchMock.mockResolvedValueOnce(
      reply(200, {
        status: 200,
        data: { user: { id: 8, username: 'ana' } },
        meta: { access_token: 'access-1', refresh_token: 'refresh-1' },
      }),
    )
    const wrapper = await mountButton()

    await pickGoogleAccount()
    await flushPromises()

    expect(JSON.parse(fetchMock.mock.calls[0][1].body).token.id_token).toBe('id-token')
    expect(wrapper.emitted('signed-in')).toHaveLength(1)
  })

  it('shows why sign-in failed', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'client-1')
    fetchMock.mockResolvedValueOnce(reply(401, { status: 401, data: {} }))
    const wrapper = await mountButton()

    await pickGoogleAccount()
    await flushPromises()

    expect(wrapper.text()).toContain('An account with this email already exists.')
    expect(wrapper.emitted('signed-in')).toBeUndefined()
  })
})
