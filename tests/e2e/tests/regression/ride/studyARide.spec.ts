import { test, expect } from '@playwright/test'
import { ComparePage } from '../../../pageObjects/comparePage'
import { LibraryPage } from '../../../pageObjects/libraryPage'
import { RidePage } from '../../../pageObjects/ridePage'
import { RIDES } from '../../../libs/constants'
import { countTiles } from '../../../libs/tiles'

// Read-only: the 5 Aug interval ride, which every outdoor fixture ride shares a loop with.
// Checks only name rides no other spec changes (the 12 Aug ride is renamed and the 9 Aug ride
// re-imported elsewhere). No FTP is set, so its figures use an estimated FTP.
const { INTERVALS, ZWIFT, HR_ONLY, EXPORT_A, EXPORT_B } = RIDES

test('study a ride: its figures, records, charts, map, similar rides and progress', async ({
  page,
}) => {
  const library = new LibraryPage(page)
  const ride = new RidePage(page)
  const compare = new ComparePage(page)
  const { similar, progress, map, zoom } = ride
  const tiles = await countTiles(page)

  await test.step('Open the interval ride from the library', async () => {
    await library.goto()
    await library.rideLink(INTERVALS.name).click()
    await expect(ride.heading).toHaveText(INTERVALS.name)
    await expect(ride.subtitle).toHaveText(
      'Tue 05 Aug 2025, 19:00 · Garmin · Garmin Edge 540 · Outdoor',
    )
    await expect(ride.timeZoneNote, {
      message: 'The device gave the local time, so there should be no note about it',
    }).toBeHidden()
  })

  await test.step('Its summary and training figures, with an estimated FTP', async () => {
    await expect(ride.summary.value('Moving time')).toHaveText('1:00:00')
    await expect(ride.summary.value('Distance')).toHaveText('19.9 mi')
    await expect(ride.summary.value('NP')).toHaveText('230 W')
    await expect(ride.training.value('FTP')).toHaveText('217 W (estimated)')
    await expect(ride.training.value('TSS')).toHaveText('113')
    await expect(ride.training.value('TSS/hr'), {
      message: 'An hour long, so TSS per hour should equal its TSS',
    }).toHaveText('113')
    await expect(ride.training.value('Decoupling')).toHaveText('+3.6 %')
    await expect(ride.summary.label('NP')).toHaveAccessibleDescription('Normalized Power')
    await expect(ride.training.about('FTP')).toHaveAccessibleDescription(
      '95% of your best 20 min in 6 weeks',
    )
  })

  await test.step('IF explained in its popover, with this ride’s numbers', async () => {
    await ride.training.about('IF').click()
    const about = ride.training.popover('IF (Intensity Factor)')
    await expect(about).toBeVisible()
    await expect(about).toContainText('230 W ÷ 217 W = 1.06')
    await expect(ride.training.currentRange(about)).toHaveText(
      '1.05 and upA hard effort shorter than an hour (this one)',
    )
    await page.keyboard.press('Escape')
    await expect(about).toBeHidden()
    await expect(ride.training.about('IF'), {
      message: 'Closing with Escape should put the focus back on the button',
    }).toBeFocused()
  })

  await test.step('By keyboard: VI’s popover opens with Enter', async () => {
    await ride.training.about('VI').focus()
    await page.keyboard.press('Enter')
    const about = ride.training.popover('VI (Variability Index)')
    await expect(about).toBeVisible()
    await expect(about).toContainText('NP ÷ average power')
    await page.keyboard.press('Escape')
    await expect(about).toBeHidden()
  })

  await test.step('Zones, best efforts with their records marked, and laps', async () => {
    await expect(ride.zone(ride.powerZones, 'Z6')).toContainText('20:00')
    await expect(ride.hrZones, {
      message: 'Heart-rate zones need a max heart rate, which is not set',
    }).toBeHidden()
    await expect(ride.curveChart).toBeVisible()
    await expect(ride.effort('20 min')).toContainText('228 W')
    await expect(ride.efforts.getByRole('row', { name: '20 min' })).toContainText('Best ever')
    await expect(ride.laps, { message: 'Laps should be folded away until asked for' }).toBeHidden()
    await expect(ride.showLaps).toHaveText('Show laps (12)')
    await ride.showLaps.click()
    await expect(ride.lapRows()).toHaveCount(12)
  })

  await test.step('Four power records, each up from the Zwift ride, which is the longest', async () => {
    await expect(ride.recordLines).toHaveText([
      `Best ever 5 s power: 300 W, up from 200 W (${ZWIFT.name})`,
      `Best ever 1 min power: 300 W, up from 200 W (${ZWIFT.name})`,
      `Best ever 5 min power: 270 W, up from 200 W (${ZWIFT.name})`,
      `Best ever 20 min power: 228 W, up from 200 W (${ZWIFT.name})`,
    ])
    await ride.recordLines.first().getByRole('link', { name: ZWIFT.name }).click()
    await expect(ride.recordLines).toHaveText(['Longest ride ever: 20.8 mi'])
    await page.goBack()
    await expect(ride.heading).toHaveText(INTERVALS.name)
  })

  await test.step('Ride Stats: over time, then by distance, and back', async () => {
    await expect(ride.overTime).toBeChecked()
    await expect(ride.traceChart).toHaveAttribute('aria-label', /^Power, Heart rate, Cadence/)
    await ride.overDistance.check()
    await expect(ride.traceChart).toHaveAttribute('aria-label', /by distance$/)
    await ride.overTime.check()
    await expect(ride.traceChart).toHaveAttribute('aria-label', /by time$/)
  })

  await test.step('The map, on a plain background, follows the pointer on Ride Stats', async () => {
    await expect(map.map).toHaveAccessibleName(
      /^Route map: 19\.9 mi, starts and finishes .+ apart\./,
    )
    await expect(map.map).toHaveAttribute('data-street-map', 'off')
    await expect(map.note).toContainText('Drawn without a street map')
    await ride.traceChart.scrollIntoViewIfNeeded()
    const box = await ride.traceChart.boundingBox()
    expect(box, { message: 'Ride Stats should be drawn' }).not.toBeNull()
    // Inside the top chart (power), where Ride Stats shows a moment.
    await page.mouse.move(box!.x + box!.width * 0.4, box!.y + 80)
    await expect(map.map).toHaveAttribute('data-cursor', 'on')
    await page.mouse.move(0, 0)
    await expect(map.map).toHaveAttribute('data-cursor', 'off')
  })

  await test.step('Zooming Ride Stats highlights that stretch; Show whole ride resets both', async () => {
    await expect(zoom.showWholeRide, {
      message: 'Show whole ride should wait until the chart is zoomed in',
    }).toBeDisabled()
    await zoom.zoomIn(ride.traceChart)
    await expect(map.map).toHaveAttribute('data-span', 'on')
    await zoom.showWholeRide.click()
    await expect(map.map).toHaveAttribute('data-span', 'off')
    await expect(zoom.showWholeRide).toBeDisabled()
    expect(tiles.count, { message: 'No map images should load with the street map off' }).toBe(0)
  })

  await test.step('Similar rides: the loop, newest first, without the Zwift ride', async () => {
    await expect(similar.routeTab).toHaveAttribute('aria-selected', 'true')
    for (const other of [EXPORT_B, EXPORT_A, HR_ONLY]) {
      await expect(similar.row(other.name)).toContainText('Same')
    }
    await expect(similar.rows.first()).toContainText(EXPORT_B.name)
    await expect(similar.rideLink(ZWIFT.name), {
      message: 'The Zwift ride is in Watopia, not on this loop',
    }).toHaveCount(0)
  })

  await test.step('Similar efforts, reached with the arrow keys: the Zwift ride first', async () => {
    await similar.routeTab.focus()
    await page.keyboard.press('ArrowRight')
    await expect(similar.effortTab).toBeFocused()
    await expect(similar.rows.first()).toContainText(ZWIFT.name)
    await expect(similar.rideLink(HR_ONLY.name), {
      message: 'A ride without power should not be compared with one with power',
    }).toHaveCount(0)
  })

  await test.step('Progress on the route: oldest first, this ride marked, then power', async () => {
    await progress.showTable.click()
    await expect(progress.thisRide()).toContainText('2025-08-05')
    await expect(progress.rows.first()).toContainText(INTERVALS.name)
    await expect(progress.row(EXPORT_B.name)).toContainText('19.8 mph')
    await expect(progress.row(HR_ONLY.name), {
      message: 'The ride without power should have its TSS from heart rate',
    }).toContainText(/\d+ HR\*/)
    await progress.metric.selectOption({ label: 'Avg power' })
    await expect(progress.chart).toHaveAttribute(
      'aria-label',
      'Avg power of each ride on this route, by date',
    )
  })

  await test.step('Compare it with one ride on the route, then with its 3 closest', async () => {
    await similar.routeTab.click()
    await similar.compareWith(EXPORT_B.name).click()
    await expect(compare.columnHeads()).toHaveText([INTERVALS.name, EXPORT_B.name])
    await page.goBack()
    await similar.compareClosest(3).click()
    await expect(compare.rides).toHaveCount(4)
    await expect(compare.columnHeads().first(), {
      message: 'The ride itself should come first, as the one gaps are measured against',
    }).toHaveText(INTERVALS.name)
  })
})
