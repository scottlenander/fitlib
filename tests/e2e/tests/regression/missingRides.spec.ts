import { test, expect } from '@playwright/test'
import { ComparePage } from '../../pageObjects/comparePage'
import { RIDES } from '../../libs/constants'
import { TestData } from '../../libs/testData'

// Read-only: two rides, and an id no ride has, standing for a ride deleted since (in another
// tab or from the command line). Nothing is changed.
const RIDE = RIDES.INTERVALS
const OTHER = RIDES.HR_ONLY
const GONE = { id: '00000000-0000-4000-8000-0000000000aa', name: 'A ride deleted since' }

test('a compare link with a ride that is gone leaves it out', async ({ page, request }) => {
  const compare = new ComparePage(page)
  const testData = new TestData(request)
  const ids = [await testData.rideId(RIDE.file), GONE.id, await testData.rideId(OTHER.file)]

  await test.step('Open the link', async () => {
    await page.goto(`/compare?ids=${ids.join(',')}`)
  })

  await test.step('The other two are compared, and the page says one was left out', async () => {
    await expect(compare.rides).toHaveCount(2)
    await expect(compare.leftOut).toHaveText('Left out 1 ride that is no longer in the library.')
    await expect(compare.error, {
      message: 'No error should show once the ride is left out',
    }).toBeHidden()
    expect(page.url(), { message: 'The link should no longer name the ride' }).not.toContain(
      GONE.id,
    )
  })

  await test.step('With only one ride left, the page asks for more', async () => {
    await page.goto(`/compare?ids=${ids[0]},${GONE.id}`)
    await expect(compare.empty).toContainText('Pick at least 2 rides to compare')
    await expect(compare.leftOut).toHaveText('Left out 1 ride that is no longer in the library.')
  })
})
