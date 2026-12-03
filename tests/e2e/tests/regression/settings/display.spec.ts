import { test, expect } from '@playwright/test'
import { LibraryPage } from '../../../pageObjects/libraryPage'
import { RidePage } from '../../../pageObjects/ridePage'
import { SettingsPage } from '../../../pageObjects/settingsPage'
import { RIDES } from '../../../libs/constants'
import { TestData } from '../../../libs/testData'
import { countTiles } from '../../../libs/tiles'

// Read-only for the library: the theme, units and street map are kept in this browser, and
// each test starts with a fresh one.
const { INDOOR, EXPORT_B, INTERVALS, ZWIFT } = RIDES

test('choose how fitlib looks: the theme, metric units and the street map', async ({
  page,
  request,
}) => {
  const settings = new SettingsPage(page)
  const library = new LibraryPage(page)
  const ride = new RidePage(page)
  const { header } = settings
  const testData = new TestData(request)
  const tiles = await countTiles(page)
  // The theme is set on the page's root element as data-theme.
  const root = page.locator('html')

  await test.step('The theme follows the system: the moon when dark, the sun when light', async () => {
    await page.emulateMedia({ colorScheme: 'dark' })
    await settings.goto()
    await expect(header.theme).toHaveAccessibleName('Dark mode')
    await expect(settings.theme, {
      message: 'The Settings toggle should match the header',
    }).toHaveAccessibleName('Dark mode')
    await page.emulateMedia({ colorScheme: 'light' })
    await expect(header.theme).toHaveAccessibleName('Light mode')
    await expect(header.themeHint, { message: 'The hint should only show on hover' }).toBeHidden()
    await header.theme.hover()
    await expect(header.themeHint).toHaveText('Light mode')
  })

  await test.step('Choose dark: kept after a reload and on other pages', async () => {
    await header.theme.click()
    await expect(root).toHaveAttribute('data-theme', 'dark')
    await expect(settings.theme).toHaveAccessibleName('Dark mode')
    await page.reload()
    await expect(header.theme).toHaveAccessibleName('Dark mode')
    await header.libraryLink.click()
    await expect(root).toHaveAttribute('data-theme', 'dark')
  })

  await test.step('Choose light on a dark system: the choice wins', async () => {
    await header.theme.click()
    await page.emulateMedia({ colorScheme: 'dark' })
    await expect(root).toHaveAttribute('data-theme', 'light')
    await expect(header.theme).toHaveAccessibleName('Light mode')
  })

  await test.step('Units are switched in Settings only: metric for a ride, after a reload too', async () => {
    await expect(library.header.root.getByRole('switch', { name: 'Metric units' }), {
      message: 'Units should be switched in Settings only',
    }).toHaveCount(0)
    await library.header.settingsLink.click()
    await expect(settings.metricUnits, {
      message: 'Metric units should be off: the config says imperial',
    }).not.toBeChecked()
    await settings.metricUnits.click()
    await ride.goto(await testData.rideId(INDOOR.file))
    await expect(ride.summary.value('Distance')).toHaveText('17.0 km')
    await expect(ride.summary.value('Climbing')).toHaveText('70 m')
    await page.reload()
    await expect(ride.summary.value('Distance')).toHaveText('17.0 km')
  })

  await test.step('… and in the library; back to imperial', async () => {
    await ride.header.libraryLink.click()
    await expect(library.row(EXPORT_B.name)).toContainText('13.3 km')
    await library.header.settingsLink.click()
    await settings.metricUnits.click()
    await settings.header.libraryLink.click()
    await expect(library.row(EXPORT_B.name)).toContainText('8.3 mi')
  })

  await test.step('Turn on the street map: under outdoor routes, with its credit', async () => {
    await settings.goto()
    await expect(settings.streetMap).toHaveAttribute('aria-checked', 'false')
    await expect(settings.streetMap).toHaveAccessibleDescription('Map images from OpenStreetMap')
    await settings.streetMap.hover()
    await expect(settings.streetMapHint, {
      message: 'Hovering the switch should show where the map images come from',
    }).toBeVisible()
    await settings.streetMap.click()
    await ride.goto(await testData.rideId(INTERVALS.file))
    await expect(ride.map.map).toHaveAttribute('data-street-map', 'on')
    await expect(ride.map.credit).toBeVisible()
    await expect(ride.map.note).toHaveText('Street map © OpenStreetMap contributors.')
    await expect.poll(() => tiles.count, { message: 'Map images should load' }).toBeGreaterThan(0)
  })

  await test.step('Not under Zwift routes, as their positions are not real places', async () => {
    const before = tiles.count
    await ride.goto(await testData.rideId(ZWIFT.file))
    await expect(ride.map.map).toHaveAttribute('data-street-map', 'off')
    await expect(ride.map.note).toHaveText(
      "Zwift · Watopia: Zwift's positions aren't real places, so the route is drawn on a plain background.",
    )
    expect(tiles.count, { message: 'No map images should load for a Zwift ride' }).toBe(before)
  })

  await test.step('Turn it off again: kept across a reload', async () => {
    await settings.goto()
    await settings.streetMap.click()
    await page.reload()
    await expect(settings.streetMap).toHaveAttribute('aria-checked', 'false')
  })
})
