// Records in words, as `fitlib show` and `fitlib import` print them.
import type { RecordOut, RecordRide, RideNewRecords } from '../api/records'
import * as f from './format'

type Kind = RecordOut['kind']

export function recordValue(kind: Kind, value: number, units: f.Units): string {
  if (kind === 'power') return f.watts(value)
  if (kind === 'distance') return f.distance(value, units)
  return f.speed(value, units)
}

// "5 min power", "longest ride", "fastest on its route".
export function recordShort(record: RecordOut): string {
  if (record.kind === 'power') return `${f.shortDuration(record.duration_s ?? 0)} power`
  if (record.kind === 'distance') return 'longest ride'
  return 'fastest on its route'
}

// "Best ever 5 min power", "Longest ride at the time", "Fastest of 6 rides on this route".
export function recordTitle(record: RecordOut): string {
  const ever = record.best_ever
  if (record.kind === 'power') {
    const name = recordShort(record)
    return ever ? `Best ever ${name}` : `Best ${name} at the time`
  }
  if (record.kind === 'distance') return ever ? 'Longest ride ever' : 'Longest ride at the time'
  return ever
    ? `Fastest of ${record.rides} rides on this route`
    : 'Fastest on this route at the time'
}

// What the record beat ("up from 305 W") or what beat it since ("since beaten by 274 W"),
// with that ride; null for a first best.
export function recordDetail(
  record: RecordOut,
  units: f.Units,
): { text: string; ride: RecordRide } | null {
  const other = record.beaten_by ?? record.previous
  if (!other) return null
  const value = recordValue(record.kind, other.value, units)
  return { text: record.beaten_by ? `since beaten by ${value}` : `up from ${value}`, ride: other }
}

// The mark in the Best efforts table.
export function recordMark(record: RecordOut): string {
  return record.best_ever ? 'Best ever' : 'Best at the time'
}

// "New best: 5 min power, 20 min power." for one ride; "New bests in 2 rides." for more.
export function newBestsText(rides: RideNewRecords[]): string | null {
  if (rides.length === 0) return null
  if (rides.length > 1) return `New bests in ${rides.length} rides.`
  const items = rides[0]!.items
  return `New best${items.length > 1 ? 's' : ''}: ${items.map(recordShort).join(', ')}.`
}

// "5 min power 312 W, longest ride 50.0 mi": one ride's new bests with their values.
export function bestsList(items: RecordOut[], units: f.Units): string {
  return items.map((r) => `${recordShort(r)} ${recordValue(r.kind, r.value, units)}`).join(', ')
}
