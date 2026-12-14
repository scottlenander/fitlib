import { describe, expect, it } from 'vitest'
import type { FitnessDay, Ftp } from '../api/trends'
import { DASH } from '../shared/format'
import { formBand, ftpPair, signed, trendSummary, weeklyNote, weeklyTss } from './summary'
import { addDays } from './trendsQuery'

const day = (
  d: string,
  fitness: number,
  fatigue: number,
  form: number,
  tss: number,
): FitnessDay => ({ day: d, fitness, fatigue, form, tss })
const point = (d: string, ftp: number | null, estimated: number | null): Ftp['points'][number] => ({
  day: d,
  ftp,
  estimated,
})

const values = (stats: { label: string; value: string }[]) =>
  Object.fromEntries(stats.map((s) => [s.label, s.value]))

const UNTIL = '2025-08-31'

// The 35 days up to UNTIL, each with the given TSS.
const recentDays = (tss: (i: number) => number): FitnessDay[] =>
  Array.from({ length: 35 }, (_, i) => day(addDays(UNTIL, i - 34), 0, 0, 0, tss(i)))

describe('trendSummary', () => {
  it('says how each figure is worked out, and explains each in its popover', () => {
    const stats = trendSummary([], [], [], UNTIL)

    expect(Object.fromEntries(stats.map((s) => [s.label, s.hint]))).toEqual({
      Fitness: 'Daily TSS averaged over 42 days',
      Fatigue: 'Daily TSS averaged over 7 days',
      Form: "Yesterday's fitness minus fatigue",
      'TSS, last 7 days': 'The last 7 days against the weeks before',
      FTP: 'Set by you, and estimated from your rides',
    })
    for (const stat of stats) expect(stat.about?.title).toBeTruthy()
  })

  it('takes fitness, fatigue and form from the last day, banding form as shown (-10)', () => {
    const days = [day('2025-08-01', 40, 50, -5, 80), day('2025-08-02', 42.4, 47.6, -10.2, 60)]
    const stats = trendSummary(days, [], [], '2025-08-02')

    expect(values(stats)).toMatchObject({ Fitness: '42', Fatigue: '48', Form: '-10' })
    expect(stats.find((s) => s.label === 'Form')?.note).toBe('TSB · neutral')
  })

  it('marks where fitness, fatigue and form fall in their popovers', () => {
    const recent = recentDays(() => 50).map((d, i) => ({ ...d, fitness: 40 + i * 0.5 }))
    const last = day(UNTIL, 57, 70, -12, 50)
    const about = Object.fromEntries(
      trendSummary([last], recent, [], UNTIL).map((s) => [s.label, s.about]),
    )

    const marked = (label: string) => about[label]?.rows?.[about[label]?.current ?? -1]?.meaning
    expect(marked('Fitness')).toBe('Riding regularly')
    expect(about.Fitness?.worked).toBe('Ramp: +3.5 in the last 7 days')
    expect(marked('Fatigue')).toBe('Building, and carrying fatigue')
    expect(marked('Form')).toBe('Productive training')
  })

  it('shows the set and estimated FTP at the end of the range as one card', () => {
    const ftp = [point('2025-08-03', 240, 231), point('2025-08-10', 250, null)]

    expect(values(trendSummary([], [], ftp, UNTIL)).FTP).toBe(`250 / ${DASH} W`)
  })

  it('shows dashes with no data yet', () => {
    const shown = values(trendSummary([], [], [], UNTIL))

    expect([shown.Fitness, shown.Fatigue, shown.Form, shown.FTP]).toEqual([DASH, DASH, DASH, DASH])
    expect(shown['TSS, last 7 days']).toBe('0')
  })
})

describe('formBand', () => {
  it('names each band, a value on a bound in the higher one', () => {
    expect([-31, -30, -10, 0, 5, 25].map(formBand)).toEqual([
      'overreaching',
      'training',
      'neutral',
      'neutral',
      'fresh',
      'very fresh',
    ])
    expect(formBand(undefined)).toBeNull()
  })
})

describe('weeklyTss', () => {
  it('compares the last 7 days with the 4 weeks before', () => {
    // 4 earlier weeks at 50 a day (350 a week), then 60 a day (420).
    const w = weeklyTss(
      recentDays((i) => (i >= 28 ? 60 : 50)),
      UNTIL,
    )

    expect(w.blocks.map((b) => b.tss)).toEqual([350, 350, 350, 350, 420])
    expect(w.blocks[4]).toMatchObject({ since: '2025-08-25', until: UNTIL })
    expect([w.last, w.average, w.direction]).toEqual([420, 350, 'up'])
    expect(weeklyNote(w)).toBe('↑ 20 % above 4-wk avg (350)')
  })

  it('calls a change within 10 % steady, and a fall down', () => {
    expect(
      weeklyNote(
        weeklyTss(
          recentDays((i) => (i >= 28 ? 54 : 50)),
          UNTIL,
        ),
      ),
    ).toBe('steady: 4-wk avg (350)')
    expect(
      weeklyNote(
        weeklyTss(
          recentDays((i) => (i >= 28 ? 25 : 50)),
          UNTIL,
        ),
      ),
    ).toBe('↓ 50 % below 4-wk avg (350)')
  })

  it('leaves out weeks before the first day, rather than counting them as zero', () => {
    const w = weeklyTss(recentDays(() => 10).slice(20), UNTIL)

    expect(w.blocks).toHaveLength(2)
    expect(weeklyNote(w)).toBe('steady: 1-wk avg (70)')
  })

  it('has nothing to compare with in the first week, or without rides', () => {
    expect(weeklyNote(weeklyTss(recentDays(() => 10).slice(30), UNTIL))).toBe(
      'no earlier weeks yet',
    )
    const none = weeklyTss([], UNTIL)
    expect([none.last, none.direction]).toEqual([0, null])
  })
})

describe('ftpPair', () => {
  it('shows the set FTP and the estimate, a dash for either missing', () => {
    expect(ftpPair(point('2025-08-31', 179, 178))).toBe('179 / 178 W')
    expect(ftpPair(point('2025-08-31', null, 217))).toBe(`${DASH} / 217 W`)
    expect(ftpPair(point('2025-08-31', null, null))).toBe(DASH)
    expect(ftpPair(undefined)).toBe(DASH)
  })
})

describe('signed', () => {
  it('puts a plus on fresh form and keeps the minus on tired', () => {
    expect([signed(12.3), signed(-4.6), signed(0)]).toEqual(['+12', '-5', '0'])
  })
})
