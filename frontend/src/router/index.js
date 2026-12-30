import { createRouter, createWebHistory } from 'vue-router'

import { ROLES, useAuthStore } from '@/stores/auth'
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
      path: '/bookings',
      name: 'my-bookings',
      component: () => import('@/views/MyBookingsView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/bookings/:id(\\d+)',
      name: 'booking',
      component: () => import('@/views/BookingView.vue'),
      props: true,
      meta: { requiresAuth: true },
    },
    {
      path: '/bookings/:id(\\d+)/change',
      name: 'change-booking',
      component: () => import('@/views/ChangeBookingView.vue'),
      props: true,
      meta: { requiresAuth: true },
    },
    {
      path: '/manage',
      component: () => import('@/views/manage/ManageLayout.vue'),
      // children inherit this meta
      meta: { requiresAuth: true, roles: [ROLES.MANAGER, ROLES.ADMINISTRATOR] },
      children: [
        { path: '', name: 'manage', redirect: { name: 'manage-room-types' } },
        {
          path: 'room-types',
          name: 'manage-room-types',
          component: () => import('@/views/manage/RoomTypesView.vue'),
        },
        {
          path: 'room-types/:id(\\d+)',
          name: 'manage-room-type',
          component: () => import('@/views/manage/RoomTypeView.vue'),
          props: true,
          meta: { tab: 'manage-room-types' },
        },
        {
          path: 'rooms',
          name: 'manage-rooms',
          component: () => import('@/views/manage/RoomsView.vue'),
        },
        {
          path: 'amenities',
          name: 'manage-amenities',
          component: () => import('@/views/manage/AmenitiesView.vue'),
        },
      ],
    },
    {
      path: '/dashboard',
      component: () => import('@/views/dashboard/DashboardLayout.vue'),
      meta: { requiresAuth: true, roles: [ROLES.ADMINISTRATOR] },
      children: [
        { path: '', name: 'dashboard', redirect: { name: 'dashboard-bookings' } },
        {
          path: 'bookings',
          name: 'dashboard-bookings',
          component: () => import('@/views/dashboard/BookingsView.vue'),
        },
        {
          path: 'transactions',
          name: 'dashboard-transactions',
          component: () => import('@/views/dashboard/TransactionsView.vue'),
        },
        {
          path: 'reports',
          name: 'dashboard-reports',
          component: () => import('@/views/dashboard/ReportsView.vue'),
        },
        {
          path: 'users',
          name: 'dashboard-users',
          component: () => import('@/views/dashboard/UsersView.vue'),
        },
      ],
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
  // staff pages list the roles that may open them, e.g. meta: { roles: ['Manager'] }
  if (to.meta.roles && !auth.hasRole(to.meta.roles)) {
    return { name: 'home' }
  }
})

export default router
