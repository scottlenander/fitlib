import { describe, expect, it } from 'vitest'
import type { RideDetail } from '../api/rides'
import { rideSummary, rideTraining } from './summary'

type Training = RideDetail['training']

// Only the fields the summary and training figures read.
function ride(over: Partial<RideDetail> = {}, training: Partial<Training> = {}): RideDetail {
  return {
    moving_s: 3600,
    elapsed_s: 3700,
    distance_m: 32000,
    ascent_m: 150,
    avg_speed_mps: 8.9,
    max_speed_mps: 14,
    has_power: true,
    avg_power: 200,
    max_power: 600,
    np: 230,
    kj: 720,
    vi: 1.15,
    has_hr: true,
    avg_hr: 140,
    max_hr: 175,
    avg_cadence: 88,
    decoupling_pct: 3.6,
    training: {
      ftp: 250,
      ftp_estimated: false,
      intensity_factor: 0.92,
      tss: 85,
      tss_source: 'power',
      tss_per_hour: 85,
      threshold_hr: null,
      threshold_hr_source: null,
      watts_per_kg: 2.7,
      ...training,
    } as Training,
    ...over,
  } as RideDetail
}

const labels = (groups: { label: string }[][]) => groups.map((g) => g.map((s) => s.label))

describe('rideSummary', () => {
  it('groups time and distance, speed and power, heart rate and cadence', () => {
    expect(labels(rideSummary(ride(), 'metric'))).toEqual([
      ['Moving time', 'Elapsed time', 'Distance', 'Climbing'],
      ['Avg speed', 'Max speed', 'Avg power', 'Max power', 'NP', 'Work'],
      ['Avg heart rate', 'Max heart rate', 'Cadence'],
    ])
  })

  it('leaves out a set with nothing in it', () => {
    const bare = ride({ has_power: false, has_hr: false, avg_cadence: null })
    expect(labels(rideSummary(bare, 'metric'))).toEqual([
      ['Moving time', 'Elapsed time', 'Distance', 'Climbing'],
      ['Avg speed', 'Max speed'],
    ])
  })

  it('gives every figure a hint', () => {
    for (const stat of rideSummary(ride(), 'metric').flat()) expect(stat.hint).toBeTruthy()
  })
})

describe('rideTraining', () => {
  it('gives every figure a hint', () => {
    const stats = rideTraining(ride())
    expect(stats.map((s) => s.label)).toEqual([
      'FTP',
      'IF',
      'TSS',
      'TSS/hr',
      'VI',
      'W/kg',
      'Decoupling',
    ])
    for (const stat of stats) expect(stat.hint).toBeTruthy()
  })

  it('explains the training figures in their popovers, with the ride’s numbers', () => {
    const stats = rideTraining(ride())
    const about = Object.fromEntries(stats.map((s) => [s.label, s.about]))

    expect(Object.keys(about).filter((label) => about[label])).toEqual([
      'FTP',
      'IF',
      'TSS',
      'TSS/hr',
      'VI',
      'Decoupling',
    ])
    expect(about.IF?.worked).toBe('230 W ÷ 250 W = 0.92')
    expect(about['TSS/hr']?.worked).toBe('85 ÷ 1.00 h = 85')
    expect(about.VI?.worked).toBe('230 W ÷ 200 W = 1.15')
  })

  it('leaves TSS/hr out without a TSS', () => {
    const stats = rideTraining(ride({}, { ftp: null, tss: null, tss_per_hour: null }))
    expect(stats.map((s) => s.label)).not.toContain('TSS/hr')
  })

  it('says where the FTP came from', () => {
    const hint = (estimated: boolean) =>
      rideTraining(ride({}, { ftp_estimated: estimated })).find((s) => s.label === 'FTP')?.hint
    expect(hint(false)).toBe('Set by you in Settings')
    expect(hint(true)).toBe('95% of your best 20 min in 6 weeks')
  })

  it('measures TSS from heart rate without power', () => {
    const hrOnly = ride(
      { has_power: false, decoupling_pct: null },
      {
        tss: 48,
        tss_source: 'hr',
        tss_per_hour: 64,
        threshold_hr: 160,
        threshold_hr_source: 'rides',
        watts_per_kg: null,
      },
    )
    const stats = rideTraining(hrOnly)
    expect(stats.map((s) => s.label)).toEqual(['TSS', 'TSS/hr', 'Threshold HR'])
    expect(stats[0]?.hint).toBe('Training load from heart rate')
    expect(stats[0]?.about?.formula).toMatch(/heart rate ÷ threshold heart rate/)
  })
})
