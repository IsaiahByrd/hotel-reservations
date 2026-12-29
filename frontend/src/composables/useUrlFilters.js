/**
 * A filter form whose applied values live in the page's URL.
 * @module composables/useUrlFilters
 */
import { computed, reactive, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

/**
 * Keeps filters in the URL query so a filtered page can be bookmarked or shared and the back
 * button works. The form is edited freely; `apply` copies it into the URL.
 * @param {readonly string[]} names the filters, named like the URL's query parameters
 * @returns {{applied: import('vue').ComputedRef<Record<string, string>>,
 *   form: Record<string, string>, apply: () => void, clear: () => void}}
 *   `applied` is what the URL holds (missing filters are ''), `form` is what the user is typing
 */
export function useUrlFilters(names) {
  const route = useRoute()
  const router = useRouter()

  const applied = computed(() =>
    Object.fromEntries(names.map((name) => [name, String(route.query[name] ?? '')])),
  )
  const form = reactive({ ...applied.value })
  // the back button changes the URL, so refill the form from it
  watch(applied, (filters) => Object.assign(form, filters))

  return {
    applied,
    form,
    apply: () =>
      router.push({ query: Object.fromEntries(Object.entries(form).filter(([, value]) => value)) }),
    clear: () => router.push({ query: {} }),
  }
}
