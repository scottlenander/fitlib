import { test, expect } from '@playwright/test'
import { ComparePage } from '../../pageObjects/comparePage'
import { ImportPage } from '../../pageObjects/importPage'
import { LibraryPage } from '../../pageObjects/libraryPage'
import { RidePage } from '../../pageObjects/ridePage'
import { TrendsPage } from '../../pageObjects/trendsPage'
import { RIDES } from '../../libs/constants'

// Read-only: a quick pass through the main pages, the first signal that the app works. The
// interval ride is opened, then compared with the newest ride.
const NEWEST = RIDES.EXPORT_B.name
const RIDE = RIDES.INTERVALS

test('a rider opens the app on Trends, finds a ride, compares it and finds Import', async ({
  page,
}) => {
  const trends = new TrendsPage(page)
  const library = new LibraryPage(page)
  const ride = new RidePage(page)
  const compare = new ComparePage(page)
  const importPage = new ImportPage(page)

  await test.step('Open the app: Trends, with charts over every ride', async () => {
    await page.goto('/')
    await expect(trends.heading).toBeVisible()
    await trends.preset('All').check()
    await expect(trends.rangeText).toContainText('Sat 02 Aug 2025 to')
    await expect(trends.fitnessChart, {
      message: 'The fitness chart should be drawn',
    }).toBeVisible()
  })

  await test.step('Open the library: the newest ride first', async () => {
    await trends.header.libraryLink.click()
    await expect(library.rideNames().first()).toHaveText(NEWEST)
  })

  await test.step('Open a ride: its figures and charts', async () => {
    await library.rideLink(RIDE.name).click()
    await expect(ride.heading).toHaveText(RIDE.name)
    await expect(ride.training.value('TSS')).toHaveText('113')
    await expect(ride.traceChart, {
      message: 'The chart of the ride should be drawn',
    }).toBeVisible()
  })

  await test.step('Compare it with the newest ride', async () => {
    await ride.header.libraryLink.click()
    await library.pick(RIDE.name).check()
    await library.pick(NEWEST).check()
    await library.compareButton.click()
    await expect(compare.rides).toHaveCount(2)
    await expect(compare.traces, { message: 'The overlaid charts should be drawn' }).toBeVisible()
  })

  await test.step('Find the Import page', async () => {
    await compare.header.importLink.click()
    await expect(importPage.heading).toBeVisible()
    await expect(importPage.importButton, {
      message: 'Import should wait until files are chosen',
    }).toBeDisabled()
  })
})
