import { test, expect, type Page } from '@playwright/test'
import { RidePage } from '../../../pageObjects/ridePage'
import { RIDES } from '../../../libs/constants'
import { TestData } from '../../../libs/testData'

// Read-only: rides that lack something, each showing only what it has.
const { HR_ONLY, ZWIFT, INDOOR } = RIDES

// Opens a ride and waits for its records, which come in their own request, so a hidden
// Records section means it has none.
async function openRide(page: Page, ride: RidePage, rideId: string) {
  const records = page.waitForResponse((r) => r.url().endsWith(`/api/rides/${rideId}/records`))
  await ride.goto(rideId)
  await records
}

test('rides without power, real places or GPS show only what they have', async ({
  page,
  request,
}) => {
  const ride = new RidePage(page)
  const testData = new TestData(request)

  // Its TSS comes from heart rate, with a threshold worked out from the rides with power
  // before it; the value moves while importRides re-imports one of those, so only where it
  // came from is checked.
  await test.step('A ride without power: heart rate, TSS from it, no power figures', async () => {
    await openRide(page, ride, await testData.rideId(HR_ONLY.file))
    await expect(ride.heading).toHaveText(HR_ONLY.name)
    await expect(ride.summary.value('Avg heart rate')).toHaveText('132 bpm')
    await expect(ride.summary.labels).not.toContainText(['NP'])
    await expect(ride.training.labels).toHaveText(['TSS', 'TSS/hr', 'Threshold HR'])
    await expect(ride.training.value('TSS')).toContainText('(from heart rate)')
    await ride.training.about('TSS').click()
    await expect(ride.training.popover('TSS (Training Stress Score)'), {
      message: 'The TSS popover should give the heart-rate formula',
    }).toContainText('heart rate ÷ threshold heart rate')
    await page.keyboard.press('Escape')
    await expect(ride.training.value('Threshold HR')).toContainText('(from your rides)')
    await expect(ride.powerZones, { message: 'No power, so no power zones' }).toBeHidden()
    await expect(ride.effort('20 min')).toContainText('132 bpm')
    await expect(ride.records, {
      message: 'It is slower and shorter than earlier rides, and has no power',
    }).toBeHidden()
  })

  // Zwift writes 1989-12-31 (the FIT epoch) as its local time, which must be ignored; it
  // names the file after the local start instead (2025-08-02-08-29-42.fit, in CEST).
  await test.step('A Zwift ride: dated by its file name, in Watopia, alone on its route', async () => {
    await openRide(page, ride, await testData.rideId(ZWIFT.file))
    await expect(ride.subtitle).toHaveText(
      'Sat 02 Aug 2025, 08:30 · Zwift · Watopia · Zwift · Indoor',
    )
    await expect(ride.timeZoneNote, {
      message: 'The file name gave the local time, so there should be no note about it',
    }).toBeHidden()
    // Zwift writes the odometer on only a few records; distance is added up from speed.
    await expect(ride.summary.value('Distance')).toHaveText('20.8 mi')
    await expect(ride.map.map).toHaveAttribute('data-routes', '1')
    await expect(ride.map.map).toHaveAttribute('data-street-map', 'off')
    await expect(ride.similar.empty).toHaveText("No other rides share this ride's route.")
    await expect(ride.progress.root, {
      message: 'The Zwift ride is the only one in Watopia, so there is no progress',
    }).toBeHidden()
  })

  await test.step('An indoor ride without GPS: no map and no route to match', async () => {
    await openRide(page, ride, await testData.rideId(INDOOR.file))
    await expect(ride.traceChart).toBeVisible()
    await expect(ride.map.heading, { message: 'No positions, so no map section' }).toBeHidden()
    await expect(ride.similar.empty).toHaveText(
      'This ride has no GPS positions, so it has no route to match.',
    )
  })

  await test.step('A ride that does not exist says so, with a way back', async () => {
    await ride.goto('does-not-exist')
    await expect(ride.notFound).toBeVisible()
    await ride.backToLibrary.click()
    await expect(page).toHaveURL(/\/library$/)
  })
})
