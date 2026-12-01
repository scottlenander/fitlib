// Records: what one ride holds (best power, longest ride, fastest on its route), and the new
// library bests among rides just imported.
import { useQuery } from '@tanstack/react-query'
import { json, request, type Schemas } from './client'

export type RecordOut = Schemas['RecordOut']
export type RecordRide = Schemas['RecordRide']
export type RideRecords = Schemas['RideRecordsOut']
export type NewRecords = Schemas['NewRecordsOut']
export type RideNewRecords = Schemas['RideNewRecords']

export function useRideRecords(rideId: string) {
  return useQuery({
    queryKey: ['records', rideId],
    queryFn: () => request<RideRecords>(`/api/rides/${encodeURIComponent(rideId)}/records`),
  })
}

// The bests some rides hold now. A read, sent as a POST because the list of ids can be long;
// not fetched for an empty list.
export function useNewRecords(rideIds: string[]) {
  return useQuery({
    queryKey: ['new-records', ...rideIds],
    queryFn: () => request<NewRecords>('/api/records/new', json('POST', { ids: rideIds })),
    enabled: rideIds.length > 0,
  })
}
