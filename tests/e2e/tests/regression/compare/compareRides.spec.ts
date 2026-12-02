import { test, expect } from '@playwright/test'
import { ComparePage } from '../../../pageObjects/comparePage'
import { LibraryPage } from '../../../pageObjects/libraryPage'
import { RIDES } from '../../../libs/constants'
import { TestData } from '../../../libs/testData'

// Read-only: rides are compared, never changed. Two outdoor rides on the Nord loop, the Zwift
// ride (Watopia) and the indoor ride (no positions), plus an id no ride has, standing for a
// ride deleted since. The 2-to-4 rule and missing rides are also API checks
// (rides/test_compare.py).
const { INTERVALS, HR_ONLY, ZWIFT, INDOOR, EXPORT_A } = RIDES
const GONE = '00000000-0000-4000-8000-0000000000aa'

test('compare rides: pick them, line them up, and trim the comparison', async ({
  page,
  request,
}) => {
  const library = new LibraryPage(page)
  const compare = new ComparePage(page)
  const picked = [INTERVALS, HR_ONLY, ZWIFT, INDOOR]

  await test.step('Pick four rides in the library; one is not enough', async () => {
    await library.goto()
    await expect(library.compareButton, {
      message: 'Compare should wait until 2 rides are picked',
    }).toBeDisabled()
    await library.pick(INTERVALS.name).check()
    await expect(library.compareButton, { message: 'One ride is not enough' }).toBeDisabled()
    for (const ride of picked.slice(1)) await library.pick(ride.name).check()
    await expect(library.compareButton).toHaveText('Compare (4)')
  })

  await test.step('A fifth ride can be selected (to edit), but not compared', async () => {
    await library.pick(EXPORT_A.name).check()
    await expect(library.selectionStatus).toHaveText('5 rides selected. Compare takes 2 to 4.')
    await expect(library.compareButton, {
      message: 'Compare should be off with more than 4 rides selected',
    }).toBeDisabled()
    await library.pick(EXPORT_A.name).uncheck()
  })

  await test.step('Picks stay when the list is filtered', async () => {
    await library.source.selectOption('zwift')
    await expect(library.rows).toHaveCount(1)
    await expect(library.compareButton).toHaveText('Compare (4)')
  })

  await test.step('Compare them: the outdoor routes share a map, the others are listed', async () => {
    await library.compareButton.click()
    await expect(compare.columnHeads()).toHaveText(picked.map((r) => r.name))
    await expect(compare.map.map).toHaveAttribute('data-routes', '2')
    await expect(compare.map.note).toHaveText(
      `Not on this map (somewhere else): ${ZWIFT.name}. No positions recorded: ${INDOOR.name}.`,
    )
  })

  await test.step('Line up by time and turn smoothing off, kept in the address', async () => {
    await expect(compare.smoothing).toHaveValue('10')
    await compare.alignTime.check()
    await expect(page).toHaveURL(/align=time/)
    await expect(compare.traces).toHaveAttribute('aria-label', /lined up by time$/)
    await expect(compare.gapChart, {
      message: 'The time gap needs the rides lined up by distance',
    }).toBeHidden()
    await compare.smoothing.selectOption('Off')
    await expect(page).toHaveURL(/smooth=0/)
    await expect(compare.alignTime, {
      message: 'Changing smoothing should keep the rides lined up by time',
    }).toBeChecked()
  })

  await test.step('Remove the Zwift and indoor rides: the outdoor two, side by side', async () => {
    await compare.remove(ZWIFT.name).click()
    // Each removal changes the address and reloads the comparison: wait for it.
    await expect(compare.rides).toHaveCount(3)
    await compare.remove(INDOOR.name).click()
    await expect(compare.columnHeads()).toHaveText([INTERVALS.name, HR_ONLY.name])
    await expect(compare.figure('Distance', 0)).toHaveText('19.9 mi')
    await expect(compare.figure('Distance', 1)).toHaveText('14.7 mi')
  })

  await test.step('By distance, with a time gap chart; zoom in and back out', async () => {
    await compare.alignDistance.check()
    await expect(compare.traces).toHaveAttribute('aria-label', /lined up by distance$/)
    await expect(compare.gapChart).toBeVisible()
    await compare.zoom.zoomIn(compare.traces)
    await compare.zoom.showWholeRide.click()
    await expect(compare.zoom.showWholeRide, {
      message: 'Once the whole ride shows there should be nothing to reset',
    }).toBeDisabled()
  })

  await test.step('Removing down to one ride asks for more', async () => {
    await compare.remove(HR_ONLY.name).click()
    await expect(compare.empty).toContainText('Pick at least 2 rides to compare')
  })

  await test.step('Back in the library the picks are kept, until cleared', async () => {
    await compare.header.libraryLink.click()
    await expect(library.pick(INTERVALS.name)).toBeChecked()
    await library.clearSelection.click()
    await expect(library.compareButton).toHaveText('Compare (0)')
  })

  await test.step('A link naming a ride gone since leaves it out, and says so', async () => {
    const testData = new TestData(request)
    const ids = [await testData.rideId(INTERVALS.file), GONE, await testData.rideId(HR_ONLY.file)]
    await page.goto(`/compare?ids=${ids.join(',')}`)
    await expect(compare.rides).toHaveCount(2)
    await expect(compare.leftOut).toHaveText('Left out 1 ride that is no longer in the library.')
    expect(page.url(), { message: 'The link should no longer name the ride' }).not.toContain(GONE)
  })
})
