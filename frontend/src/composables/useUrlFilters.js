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
 * @param {Record<string, string>} [defaults] values for filters missing from the URL
 * @returns {{applied: import('vue').ComputedRef<Record<string, string>>,
 *   form: Record<string, string>, apply: () => void, clear: () => void}}
 *   `applied` is what the URL holds, or the default ('' if none); `form` is what the user is
 *   typing; `clear` goes back to the defaults
 */
export function useUrlFilters(names, defaults = {}) {
  const route = useRoute()
  const router = useRouter()

  const applied = computed(() =>
    Object.fromEntries(
      names.map((name) => [name, String(route.query[name] ?? defaults[name] ?? '')]),
    ),
  )
  const form = reactive({ ...applied.value })
  // the back button changes the URL, so refill the form from it
  watch(applied, (filters) => Object.assign(form, filters))

  return {
    applied,
    form,
    apply: () =>
      router.push({ query: Object.fromEntries(Object.entries(form).filter(([, value]) => value)) }),
    clear: () => {
      // reset the form too, in case the URL already has no filters
      Object.assign(form, Object.fromEntries(names.map((name) => [name, defaults[name] ?? ''])))
      return router.push({ query: {} })
    },
  }
}
