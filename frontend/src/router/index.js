import { createRouter, createWebHistory } from 'vue-router'

import { useAuthStore } from '@/stores/auth'
import HomeView from '@/views/HomeView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'home', component: HomeView },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { loggedOutOnly: true },
    },
    {
      path: '/register',
      name: 'register',
      component: () => import('@/views/RegisterView.vue'),
      meta: { loggedOutOnly: true },
    },
    {
      path: '/verify-email',
      name: 'verify-email',
      component: () => import('@/views/VerifyEmailView.vue'),
      meta: { loggedOutOnly: true },
      // the pending login is lost on a reload; logging in again sends a new code
      beforeEnter: (to) =>
        useAuthStore().verificationToken ? true : { name: 'login', query: to.query },
    },
    {
      path: '/account',
      name: 'account',
      component: () => import('@/views/AccountView.vue'),
      meta: { requiresAuth: true },
    },
    {
      // the search endpoint requires a login
      path: '/search',
      name: 'search',
      component: () => import('@/views/SearchView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/book',
      name: 'book',
      component: () => import('@/views/BookView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/bookings/:id(\\d+)',
      name: 'booking',
      component: () => import('@/views/BookingView.vue'),
      props: true,
      meta: { requiresAuth: true },
    },
  ],
})

// this only decides which pages to show; the API still checks every request
router.beforeEach(async (to) => {
  const auth = useAuthStore()
  await auth.restore()

  if (to.meta.requiresAuth && !auth.isLoggedIn) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.meta.loggedOutOnly && auth.isLoggedIn) {
    return { name: 'home' }
  }
})

export default router
