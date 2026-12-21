import { describe, it, expect } from 'vitest'
import { createPinia } from 'pinia'

import { mount } from '@vue/test-utils'
import App from '../App.vue'
import router from '../router'

describe('App', () => {
  it('shows the landing page and login links at /', async () => {
    const pinia = createPinia()
    const wrapper = mount(App, { global: { plugins: [pinia, router] } })
    router.push('/')
    await router.isReady()

    expect(wrapper.text()).toContain('Welcome to Hotel Reservations')
    expect(wrapper.text()).toContain('Log In')
  })
})
