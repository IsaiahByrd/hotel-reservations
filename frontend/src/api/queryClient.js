/**
 * The app's single TanStack Query client, shared so logging out can clear cached data.
 * @module api/queryClient
 */
import { QueryClient } from '@tanstack/vue-query'

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // retrying won't fix a 4xx (not logged in, not allowed, bad input), so only retry server errors
      retry: (failureCount, error) =>
        !(error?.status >= 400 && error.status < 500) && failureCount < 2,
    },
  },
})
