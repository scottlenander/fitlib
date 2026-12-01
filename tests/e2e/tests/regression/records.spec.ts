import { test, expect } from '@playwright/test'
import { RidePage } from '../../pageObjects/ridePage'
import { RIDES } from '../../libs/constants'
import { TestData } from '../../libs/testData'

// Read-only. The 5 Aug intervals ride has the library's best power; the Zwift ride (2 Aug) is
// the longest. Other specs add rides without power, all shorter, so these stay the bests.
// The route record (the 9 Aug ride) is checked by import.spec.ts, which owns that ride.
const POWER = RIDES.INTERVALS
const LONGEST = RIDES.ZWIFT
// Slower, shorter and without power: holds nothing.
const NONE = RIDES.HR_ONLY

test('a ride with the best power lists its records and what they beat', async ({
  page,
  request,
}) => {
  const ride = new RidePage(page)

  await test.step('Open the 5 Aug intervals ride', async () => {
    await page.goto(`/rides/${await new TestData(request).rideId(POWER.file)}`)
    await expect(ride.heading).toHaveText(POWER.name)
  })

  await test.step('Four power records, each up from the Zwift ride', async () => {
    await expect(ride.recordLines).toHaveText([
      `Best ever 5 s power: 300 W, up from 200 W (${LONGEST.name})`,
      `Best ever 1 min power: 300 W, up from 200 W (${LONGEST.name})`,
      `Best ever 5 min power: 270 W, up from 200 W (${LONGEST.name})`,
      `Best ever 20 min power: 228 W, up from 200 W (${LONGEST.name})`,
    ])
  })

  await test.step('Best efforts marks the record durations', async () => {
    await expect(ride.efforts.getByRole('row', { name: '5 s' })).toContainText('Best ever')
    await expect(ride.efforts.getByRole('row', { name: '20 min' })).toContainText('Best ever')
  })

  await test.step('A record links to the ride it beat', async () => {
    await ride.recordLines.first().getByRole('link', { name: LONGEST.name }).click()
    await expect(ride.heading).toHaveText(LONGEST.name)
  })

  await test.step('That ride is the longest', async () => {
    await expect(ride.recordLines).toHaveText(['Longest ride ever: 20.8 mi'])
  })
})

test('a ride holding no records has no Records section', async ({ page, request }) => {
  const ride = new RidePage(page)

  await test.step('Open the 16 Aug ride', async () => {
    const id = await new TestData(request).rideId(NONE.file)
    // The records come in their own request; wait for it, so "hidden" means none.
    const records = page.waitForResponse((r) => r.url().endsWith(`/api/rides/${id}/records`))
    await page.goto(`/rides/${id}`)
    await records
    await expect(ride.heading).toHaveText(NONE.name)
  })

  await test.step('No Records section', async () => {
    await expect(ride.records, {
      message: 'It is slower and shorter than earlier rides, and has no power',
    }).toBeHidden()
  })
})
