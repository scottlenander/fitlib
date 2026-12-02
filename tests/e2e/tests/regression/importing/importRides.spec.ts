import path from 'node:path'
import { test, expect } from '@playwright/test'
import { ImportPage } from '../../../pageObjects/importPage'
import { LibraryPage } from '../../../pageObjects/libraryPage'
import { RidePage } from '../../../pageObjects/ridePage'
import { FIXTURES_DIR, RIDES, UPLOADS } from '../../../libs/constants'
import { TestData } from '../../../libs/testData'

// The 9 Aug ride: deleted, imported through the page with files that aren't new rides, deleted
// from its page, then imported again on purpose; claimed in libs/constants.ts. Each outcome's
// wording is also checked in the API tests (importing/test_uploads.py).
const RIDE = RIDES.PAUSE
const DAY = { since: RIDE.date, until: RIDE.date }

test('import rides, then delete one and bring it back on purpose', async ({ page, request }) => {
  const importPage = new ImportPage(page)
  const ride = new RidePage(page)
  const library = new LibraryPage(page)
  const dialog = ride.confirmDelete

  // Imported first if a run stopped after deleting it through the app (which remembers the
  // file), then deleted without remembering it.
  await test.step('Start without the 9 Aug ride', async () => {
    const testData = new TestData(request)
    const id =
      (await testData.findRideId(RIDE.file)) ??
      (await testData.importFile(path.join(FIXTURES_DIR, RIDE.file)))
    await testData.deleteRide(id)
  })

  await test.step('Import it with a copy, a run, an overlapping recording and a broken file', async () => {
    await importPage.goto()
    await importPage.fileInput.setInputFiles(
      [RIDE.file, UPLOADS.EXPORT_ZIP, UPLOADS.RUN, UPLOADS.OVERLAP, UPLOADS.CORRUPT].map((f) =>
        importPage.fixturePath(f),
      ),
    )
    await expect(importPage.chosen).toHaveText('5 files chosen')
    await importPage.importButton.click()
    await expect(importPage.summary).toHaveText(
      'Imported 1, already in library 2, skipped 2, failed 1.',
    )
  })

  await test.step('Each file is listed with why; the new ride is a new best', async () => {
    await expect(importPage.imported).toContainText(RIDE.file)
    await expect(importPage.duplicates).toContainText('garmin_export.zip:garmin_export_ride_a.fit')
    await expect(importPage.skipped).toContainText(`${UPLOADS.RUN}: not a ride (running)`)
    await expect(importPage.skipped).toContainText(`${UPLOADS.OVERLAP}: overlaps ride`)
    await expect(importPage.failed).toContainText(`${UPLOADS.CORRUPT}: not a readable FIT file`)
    await expect(importPage.newBests).toHaveText([`${RIDE.name}: fastest on its route 20.4 mph`])
  })

  await test.step('Open it from the results: its page says what it beat', async () => {
    await importPage.imported.getByRole('link', { name: RIDE.file }).click()
    await expect(ride.heading).toHaveText(RIDE.name)
    // The six rides on the shared Nord loop; the 5 Aug ride was the fastest before it.
    await expect(ride.recordLines).toHaveText([
      `Fastest of 6 rides on this route: 20.4 mph in 30:00, up from 19.9 mph (${RIDES.INTERVALS.name})`,
    ])
  })

  await test.step('Ask to delete it: Cancel has the focus; Cancel and Escape keep it', async () => {
    await ride.deleteButton.click()
    await expect(dialog.rides).toHaveText([RIDE.name])
    await expect(dialog.cancel, {
      message: 'Cancel should have the focus, so Enter never deletes by accident',
    }).toBeFocused()
    await dialog.cancel.click()
    await expect(dialog.root).toBeHidden()
    await ride.deleteButton.click()
    await page.keyboard.press('Escape')
    await expect(dialog.root).toBeHidden()
    await expect(ride.heading).toHaveText(RIDE.name)
  })

  await test.step('Delete it: back in the library, which says so once', async () => {
    await ride.deleteButton.click()
    await dialog.confirm.click()
    await expect(library.deletedNotice).toHaveText(`Deleted ${RIDE.name}.`)
    await page.reload()
    await expect(library.deletedNotice, {
      message: 'The notice should not come back on a reload',
    }).toBeHidden()
    await library.goto(DAY)
    await expect(library.count).toHaveText('No rides found.')
  })

  await test.step('Importing its file again leaves it out, until imported anyway', async () => {
    await importPage.goto()
    await importPage.importFixtures(RIDE.file)
    await expect(importPage.summary).toHaveText(
      'Imported 0, already in library 0, skipped 0, failed 0, deleted before 1.',
    )
    await expect(importPage.deleted).toContainText(`${RIDE.file}: You deleted this ride on`)
    await importPage.importAnyway.click()
    await expect(importPage.summary).toHaveText(
      'Imported 1, already in library 0, skipped 0, failed 0.',
    )
    await library.goto(DAY)
    await expect(library.rideNames()).toHaveText([RIDE.name])
  })
})
