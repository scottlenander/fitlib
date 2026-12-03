// Goals in words, and targets as typed.
import { describe, expect, test } from 'vitest'
import type { Goal } from '../api/goals'
import { goalAmount, goalName, goalPhrase, progressText, recordText, targetValue } from './goalText'

function goal(overrides: Partial<Goal> = {}): Goal {
  return {
    period: 'week',
    measure: 'time',
    target: 8 * 3600,
    since: '2025-07-07',
    start: '2025-08-18',
    amount: 5 * 3600 + 20 * 60,
    met: false,
    history: [],
    streak: 0,
    ...overrides,
  }
}

const week = (start: string, met: boolean) => ({ start, amount: 0, met })

test('names', () => {
  expect(goalName(goal())).toBe('Weekly riding time')
  expect(goalName(goal({ period: 'month', measure: 'tss' }))).toBe('Monthly TSS')
  expect(goalPhrase(goal({ period: 'month', measure: 'tss' }))).toBe('monthly TSS')
})

test.each([
  ['time', 45 * 60, 'imperial', '45 min'],
  ['time', 8 * 3600, 'imperial', '8 h'],
  ['time', 5 * 3600 + 20 * 60, 'imperial', '5 h 20 min'],
  ['distance', 150_000, 'metric', '150.0 km'],
  ['distance', 160_934.4, 'imperial', '100.0 mi'],
  ['climbing', 1000, 'imperial', '3,281 ft'],
  ['tss', 449.6, 'metric', '450 TSS'],
  ['rides', 1, 'metric', '1 ride'],
  ['rides', 3, 'metric', '3 rides'],
] as const)('%s %d in %s: %s', (measure, value, units, text) => {
  expect(goalAmount(measure, value, units)).toBe(text)
})

test('progress this period', () => {
  expect(progressText(goal(), 'imperial')).toBe('5 h 20 min of 8 h this week')
  expect(
    progressText(goal({ period: 'month', measure: 'rides', amount: 2, target: 12 }), 'metric'),
  ).toBe('2 of 12 rides this month')
  expect(progressText(goal({ measure: 'tss', amount: 120.4, target: 450 }), 'metric')).toBe(
    '120 of 450 TSS this week',
  )
})

describe('record', () => {
  test('nothing yet', () => {
    expect(recordText(goal())).toBe('')
  })

  test('one finished period', () => {
    expect(recordText(goal({ history: [week('2025-08-11', false)] }))).toBe('Missed last week.')
    expect(recordText(goal({ history: [week('2025-08-11', true)], streak: 1 }))).toBe(
      'Met 1 week in a row. Met last week.',
    )
  })

  test('a streak and a count', () => {
    const history = [week('2025-07-28', true), week('2025-08-04', false), week('2025-08-11', true)]
    expect(recordText(goal({ history, streak: 2 }))).toBe(
      'Met 2 weeks in a row. Met 2 of the last 3 weeks.',
    )
  })
})

describe('targets as typed', () => {
  test.each([
    ['time', '8', 'imperial', 28_800],
    ['time', '1.5', 'imperial', 5_400],
    ['distance', '100', 'imperial', 160_934.4],
    ['distance', '100', 'metric', 100_000],
    ['climbing', '1000', 'metric', 1000],
    ['tss', '450', 'metric', 450],
    ['rides', '4', 'metric', 4],
  ] as const)('%s %s (%s)', (measure, text, units, target) => {
    const found = targetValue(measure, text, units)
    expect('target' in found && found.target).toBeCloseTo(target)
  })

  test.each([
    ['time', ''],
    ['time', '0'],
    ['distance', '-5'],
    ['tss', 'lots'],
  ] as const)('%s %j refused', (measure, text) => {
    expect(targetValue(measure, text, 'metric')).toEqual({ error: 'Give a target above 0.' })
  })

  test('rides are whole', () => {
    expect(targetValue('rides', '2.5', 'metric')).toEqual({
      error: 'Give a whole number of rides.',
    })
  })
})
