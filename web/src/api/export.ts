// Exporting rides as CSV: the library's filtered list (a plain download link) or a selection.
import { useMutation } from '@tanstack/react-query'
import { json, queryString, requestFile } from './client'
import type { RideQuery } from './rides'
import type { Units } from '../shared/format'

// The address of the CSV of every ride a list query matches: its filters and sort, no paging.
export function exportUrl(query: RideQuery, units: Units): string {
  const filters: RideQuery = { ...query }
  delete filters.offset
  delete filters.limit
  return `/api/rides/export${queryString({ ...filters, units })}`
}

// Saves a file the browser was handed, as a download.
function save({ blob, name }: { blob: Blob; name: string }) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  // Released once the download has started.
  setTimeout(() => URL.revokeObjectURL(url), 0)
}

// Exports picked rides, in the order picked, and saves the file.
export function useExportSelected() {
  return useMutation({
    mutationFn: async ({ ids, units }: { ids: string[]; units: Units }) =>
      save(await requestFile('/api/rides/export', json('POST', { ids, units }))),
  })
}
