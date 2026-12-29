/**
 * Create, edit and delete dialogs for one kind of room record.
 * @module composables/useRecordDialog
 */
import { reactive, ref } from 'vue'
import { useMutation, useQueryClient } from '@tanstack/vue-query'

import { refreshRoomData } from '@/api/rooms'

/**
 * @typedef {object} Dialog
 * @property {'create'|'edit'|'delete'} mode
 * @property {{id: number} | null} record the record being edited or deleted
 * @property {object} form the form's fields; unused when deleting
 */

/**
 * Opens one dialog at a time and saves it with a single mutation. Returns a reactive object. After a save, all room data
 * and searches are refetched so every page shows the change.
 * @param {{create: Function, update: Function, remove: Function}} api a resource from `api/rooms`
 * @param {object} options
 * @param {() => object} options.blank fields of an empty form
 * @param {(record: object) => object} [options.toForm] a record's fields for the edit form
 * @param {(form: object) => object} [options.toFields] the form as the API expects it
 * @param {(saved: object|null, mode: Dialog['mode']) => void} [options.onSaved] runs after a save
 */
export function useRecordDialog(
  api,
  { blank, toForm = (record) => ({ ...record }), toFields = (form) => ({ ...form }), onSaved },
) {
  const queryClient = useQueryClient()
  /** @type {import('vue').Ref<Dialog | null>} */
  const dialog = ref(null)

  const { mutate, isPending, error, reset } = useMutation({
    mutationFn: ({ mode, record, form }) => {
      if (mode === 'create') return api.create(toFields(form))
      if (mode === 'edit') return api.update(record.id, toFields(form))
      return api.remove(record.id)
    },
    onSuccess: async (saved, { mode }) => {
      dialog.value = null
      // leave a deleted record's page before its data disappears; otherwise wait for the
      // fresh data, e.g. so a new record's page can find it
      if (mode === 'delete') onSaved?.(saved, mode)
      await refreshRoomData(queryClient)
      if (mode !== 'delete') onSaved?.(saved, mode)
    },
  })

  function open(mode, record = null) {
    reset()
    dialog.value = { mode, record, form: record ? toForm(record) : blank() }
  }

  // reactive so templates can read e.g. `create.dialog.form` without `.value`
  return reactive({
    dialog,
    isPending,
    error,
    openCreate: () => open('create'),
    /** @param {object} record */
    openEdit: (record) => open('edit', record),
    /** @param {object} record */
    openDelete: (record) => open('delete', record),
    close: () => (dialog.value = null),
    submit: () => mutate(dialog.value),
  })
}
