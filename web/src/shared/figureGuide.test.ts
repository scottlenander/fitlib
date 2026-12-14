import { describe, expect, it } from 'vitest'
import {
  DECOUPLING_BANDS,
  IF_BANDS,
  TSS_PER_HOUR_BANDS,
  bandIndex,
  decouplingGuide,
  ftpGuide,
  intensityGuide,
  tssGuide,
  tssPerHourGuide,
  variabilityGuide,
} from './figureGuide'

describe('bandIndex', () => {
  it('puts a value on a bound in the higher band', () => {
    expect(bandIndex(IF_BANDS, 0.74)).toBe(0)
    expect(bandIndex(IF_BANDS, 0.75)).toBe(1)
    expect(bandIndex(IF_BANDS, 1.05)).toBe(4)
    expect(bandIndex(IF_BANDS, 3)).toBe(4)
  })

  it('places negative decoupling in its own band', () => {
    expect(bandIndex(DECOUPLING_BANDS, -2)).toBe(0)
    expect(bandIndex(DECOUPLING_BANDS, 0)).toBe(1)
    expect(bandIndex(DECOUPLING_BANDS, 12)).toBe(3)
  })

  it('marks nothing without a value', () => {
    expect(bandIndex(TSS_PER_HOUR_BANDS, null)).toBeNull()
    expect(bandIndex(TSS_PER_HOUR_BANDS, undefined)).toBeNull()
    expect(bandIndex(TSS_PER_HOUR_BANDS, Number.NaN)).toBeNull()
  })
})

describe('ride guides', () => {
  it('works out IF with the ride’s numbers and marks its range', () => {
    const guide = intensityGuide(230, 217, 1.06)

    expect(guide.worked).toBe('230 W ÷ 217 W = 1.06')
    expect(guide.rows?.[guide.current ?? -1]?.meaning).toBe('A hard effort shorter than an hour')
  })

  it('leaves the worked formula out when a number is missing', () => {
    expect(intensityGuide(230, null, null).worked).toBeUndefined()
    expect(intensityGuide(230, null, null).current).toBeNull()
  })

  it('works out power TSS from hours and IF', () => {
    const guide = tssGuide({
      tss: 113,
      source: 'power',
      movingS: 3600,
      np: 230,
      ftp: 217,
      intensity: 1.06,
      thresholdHr: null,
    })

    expect(guide.formula).toMatch(/^Moving hours × IF² × 100/)
    expect(guide.worked).toBe('1.00 h × 1.06² × 100 = 113')
    expect(guide.rows?.[guide.current ?? -1]?.range).toBe('Under 150')
  })

  it('gives the heart-rate formula for TSS from heart rate', () => {
    const guide = tssGuide({
      tss: 48,
      source: 'hr',
      movingS: 2700,
      np: null,
      ftp: null,
      intensity: null,
      thresholdHr: 165,
    })

    expect(guide.what).toMatch(/from heart rate/)
    expect(guide.formula).toMatch(/heart rate ÷ threshold heart rate/)
    expect(guide.worked).toBe('Threshold heart rate 165 bpm → 48')
  })

  it('works out TSS/hr and marks its range', () => {
    const guide = tssPerHourGuide(48, 2700, 64)

    expect(guide.worked).toBe('48 ÷ 0.75 h = 64')
    expect(guide.rows?.[guide.current ?? -1]?.meaning).toBe('Endurance')
  })

  it('works out VI', () => {
    const guide = variabilityGuide(230, 187, 1.23)

    expect(guide.worked).toBe('230 W ÷ 187 W = 1.23')
    expect(guide.rows?.[guide.current ?? -1]?.meaning).toMatch(/^Surgy/)
  })

  it('gives decoupling with its sign', () => {
    expect(decouplingGuide(3.6).worked).toBe('This ride: +3.6 %')
    expect(decouplingGuide(null).worked).toBeUndefined()
  })

  it('says how an estimated FTP is found', () => {
    expect(ftpGuide(217, true).formula).toMatch(/^Estimated: 0.95 × your best 20 minutes/)
    expect(ftpGuide(217, true).worked).toBe('This ride: 217 W (estimated)')
    expect(ftpGuide(250, false).formula).toMatch(/^Set by you in Settings/)
  })
})
