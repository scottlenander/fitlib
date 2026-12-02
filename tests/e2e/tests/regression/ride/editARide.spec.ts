import { test, expect } from '@playwright/test'
import { BikesPage } from '../../../pageObjects/bikesPage'
import { LibraryPage } from '../../../pageObjects/libraryPage'
import { RidePage } from '../../../pageObjects/ridePage'
import { RIDES } from '../../../libs/constants'
import { TestData } from '../../../libs/testData'

// Renamed, tagged, rated and given a bike; claimed in libs/constants.ts and reset first. A bad
// change refused by the server (a too-long tag) is checked in the API tests
// (rides/test_edits.py).
const RIDE = RIDES.SMART
// Bikes can't be deleted, so each run adds its own.
const BIKE = `Edit test bike ${Date.now().toString(36)}`
const NEW_NAME = 'Tempo along the canal'

test("edit a ride's details, find it by them, then clear some and cancel a change", async ({
  page,
  request,
}) => {
  const ride = new RidePage(page)
  const library = new LibraryPage(page)
  const bikes = new BikesPage(page)
  let rideId = ''

  await test.step('Start with no edits, and a bike to choose', async () => {
    const testData = new TestData(request)
    rideId = await testData.rideId(RIDE.file)
    await testData.resetMeta(rideId)
    await bikes.goto()
    await bikes.addBike(BIKE)
    await expect(bikes.addNotice).toHaveText(`Added ${BIKE}.`)
  })

  await test.step('Edit every detail and save', async () => {
    await ride.goto(rideId)
    await expect(ride.noDetails).toBeVisible()
    await ride.editButton.click()
    await ride.editName.fill(NEW_NAME)
    await ride.editEffort.selectOption({ label: '7/10' })
    await ride.editBike.selectOption({ label: BIKE })
    await ride.editTags.fill('Tempo, base , tempo')
    await ride.editNotes.fill('Windy on the way back.')
    await ride.saveButton.click()
    await expect(ride.saved).toHaveText('Saved.')
  })

  await test.step('The ride shows them, after a reload too', async () => {
    await page.reload()
    await expect(ride.heading).toHaveText(NEW_NAME)
    await expect(ride.details.value('Bike'), {
      message: 'A bike chosen by hand should not be marked as a default',
    }).toHaveText(BIKE)
    await expect(ride.details.value('Effort')).toHaveText('7/10')
    await expect(ride.details.value('Tags')).toHaveText('base, tempo')
    await expect(ride.notes).toHaveText('Windy on the way back.')
  })

  await test.step('The library finds it by name, tag, bike and effort', async () => {
    await library.goto()
    await library.searchFor('canal')
    await expect(library.rideNames()).toHaveText([NEW_NAME])
    await expect(library.row(NEW_NAME)).toContainText(BIKE)
    await library.clearFilters.click()
    await library.tag.selectOption('tempo')
    await library.bike.selectOption({ label: BIKE })
    await library.effortFrom.selectOption('7')
    await library.effortTo.selectOption('7')
    await expect(library.rideNames()).toHaveText([NEW_NAME])
  })

  await test.step('Clear its effort and tags', async () => {
    await library.rideLink(NEW_NAME).click()
    await ride.editButton.click()
    await ride.editEffort.selectOption({ label: 'Not set' })
    await ride.editTags.fill('')
    await ride.saveButton.click()
    await expect(ride.saved).toHaveText('Saved.')
    await expect(ride.details.value('Effort'), {
      message: 'The effort should be cleared',
    }).toBeHidden()
    await expect(ride.details.value('Tags'), { message: 'The tags should be cleared' }).toBeHidden()
    await expect(ride.details.value('Bike')).toHaveText(BIKE)
  })

  await test.step('Cancel throws away a change', async () => {
    await ride.editButton.click()
    await ride.editName.fill('Not saved')
    await ride.cancelButton.click()
    await expect(ride.heading).toHaveText(NEW_NAME)
    await page.reload()
    await expect(ride.heading).toHaveText(NEW_NAME)
  })
})
