// Records in words.
import { describe, expect, test } from 'vitest'
import type { RecordOut, RecordRide, RideNewRecords } from '../api/records'
import {
  bestsList,
  newBestsText,
  recordDetail,
  recordMark,
  recordShort,
  recordTitle,
  recordValue,
} from './records'

const OTHER: RecordRide = {
  id: 'r1',
  name: 'Morning ride',
  start: '2025-08-12T06:00:00Z',
  local_start: '2025-08-12T08:00:00',
  value: 305,
}

function record(overrides: Partial<RecordOut> = {}): RecordOut {
  return {
    kind: 'power',
    duration_s: 300,
    value: 312,
    best_ever: true,
    at_the_time: true,
    rides: 7,
    previous: null,
    beaten_by: null,
    ...overrides,
  }
}

describe('recordTitle', () => {
  test.each([
    [record(), 'Best ever 5 min power'],
    [record({ best_ever: false, duration_s: 1200 }), 'Best 20 min power at the time'],
    [record({ kind: 'distance', duration_s: null }), 'Longest ride ever'],
    [record({ kind: 'distance', duration_s: null, best_ever: false }), 'Longest ride at the time'],
    [
      record({ kind: 'route_speed', duration_s: null, rides: 6 }),
      'Fastest of 6 rides on this route',
    ],
    [
      record({ kind: 'route_speed', duration_s: null, best_ever: false }),
      'Fastest on this route at the time',
    ],
  ])('%#: %s', (r, title) => {
    expect(recordTitle(r)).toBe(title)
  })
})

test('values in the record’s unit', () => {
  expect(recordValue('power', 312.4, 'imperial')).toBe('312 W')
  expect(recordValue('distance', 80_467.2, 'imperial')).toBe('50.0 mi')
  expect(recordValue('distance', 80_000, 'metric')).toBe('80.0 km')
  expect(recordValue('route_speed', 10, 'metric')).toBe('36.0 km/h')
})

test('detail: up from the previous best, or beaten since', () => {
  expect(recordDetail(record(), 'imperial')).toBeNull()
  expect(recordDetail(record({ previous: OTHER }), 'imperial')).toEqual({
    text: 'up from 305 W',
    ride: OTHER,
  })
  const beaten = { ...OTHER, value: 330 }
  expect(
    recordDetail(record({ best_ever: false, previous: OTHER, beaten_by: beaten }), 'imperial'),
  ).toEqual({ text: 'since beaten by 330 W', ride: beaten })
})

test('marks and short names', () => {
  expect(recordMark(record())).toBe('Best ever')
  expect(recordMark(record({ best_ever: false }))).toBe('Best at the time')
  expect(recordShort(record({ duration_s: 5 }))).toBe('5 s power')
  expect(recordShort(record({ kind: 'route_speed' }))).toBe('fastest on its route')
})

describe('newBestsText', () => {
  const ride = (items: RecordOut[]): RideNewRecords => ({ ride_id: 'x', name: 'Ride', items })

  test('nothing new', () => {
    expect(newBestsText([])).toBeNull()
  })

  test('one ride, one best', () => {
    expect(newBestsText([ride([record()])])).toBe('New best: 5 min power.')
  })

  test('one ride, several bests', () => {
    const items = [record(), record({ kind: 'distance', duration_s: null })]
    expect(newBestsText([ride(items)])).toBe('New bests: 5 min power, longest ride.')
  })

  test('several rides', () => {
    expect(newBestsText([ride([record()]), ride([record()])])).toBe('New bests in 2 rides.')
  })
})

test('a ride’s new bests with their values', () => {
  const items = [record(), record({ kind: 'distance', duration_s: null, value: 80_000 })]
  expect(bestsList(items, 'metric')).toBe('5 min power 312 W, longest ride 80.0 km')
})
