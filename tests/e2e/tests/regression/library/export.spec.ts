import { test, expect } from '@playwright/test'
import { LibraryPage } from '../../../pageObjects/libraryPage'
import { SettingsPage } from '../../../pageObjects/settingsPage'
import { RIDES } from '../../../libs/constants'

// Read-only. 18 to 31 Aug 2025 holds the indoor ride (19 Aug) and the two export rides (23
// and 24 Aug); other specs may set the indoor ride's bike but never its name or date.
const RANGE = { since: '2025-08-18', until: '2025-08-31' }
const { INDOOR, EXPORT_A, EXPORT_B } = RIDES
const FILE_NAME = /^fitlib-rides-\d{4}-\d{2}-\d{2}\.csv$/

test('Export CSV downloads every ride matching the filters, in the list’s order', async ({
  page,
}) => {
  const library = new LibraryPage(page)

  await test.step('Narrow the library to 18–31 Aug', async () => {
    await library.goto(RANGE)
    await expect(library.rideNames()).toHaveText([EXPORT_B.name, EXPORT_A.name, INDOOR.name])
  })

  await test.step('Export CSV: those three rides, newest first, in miles', async () => {
    const { name, rows } = await library.download(library.exportLink)
    expect(name).toMatch(FILE_NAME)
    expect(rows.map((r) => r['Name'])).toEqual([EXPORT_B.name, EXPORT_A.name, INDOOR.name])
    expect(rows.map((r) => r['Date'])).toEqual([EXPORT_B.date, EXPORT_A.date, INDOOR.date])
    expect(Object.keys(rows[0]), {
      message: 'Distances should be in the display units, named in the header',
    }).toContain('Distance (mi)')
  })

  await test.step('In metric, two rides a page: still all three, in km', async () => {
    const settings = new SettingsPage(page)
    await settings.goto()
    await settings.metricUnits.click()
    await expect(settings.metricUnits).toBeChecked()
    await library.goto({ ...RANGE, limit: '2' })
    await expect(library.rideNames()).toHaveCount(2)
    const { rows } = await library.download(library.exportLink)
    expect(rows).toHaveLength(3)
    expect(Object.keys(rows[0])).toContain('Distance (km)')
  })
})
