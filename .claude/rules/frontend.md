---
paths:
  - "frontend/**"
---

# Frontend

Requirements come from `Hotel Reservation System Project.md`.

- Write components with the Composition API and `<script setup>`.
- Keep client state in Pinia. Fetch API data with TanStack Query (`@tanstack/vue-query`), not in hand-written stores.
- Style with Tailwind CSS and daisyUI classes (theme set in `src/assets/main.css`). Ask before adding another UI library.
- Put API calls in `src/api/`, one file per backend app. Use `apiRequest` from `src/api/client.js` for logged-in requests and `publicRequest` for the rest; don't call `fetch` elsewhere. They add the Bearer token, refresh it, and turn API errors into an `ApiError` with a readable message.
- Tokens live in `src/stores/auth.js`. Don't use cookies. Token details are in the root `README.md`.
- Protect routes with `meta.requiresAuth` or `meta.loggedOutOnly` in `src/router/index.js`. Pages for one role also list the allowed roles in `meta.roles` (role names from the auth store's `ROLES`). The API still enforces every permission.
- Business rules stay in the API. Simple form checks are fine, but show the API's error message for everything else.
- Put Vitest specs in `src/__tests__/`, named `*.spec.js`.
