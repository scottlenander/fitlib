import { test, expect } from '@playwright/test'
import { BikesPage } from '../../../pageObjects/bikesPage'
import { RidePage } from '../../../pageObjects/ridePage'
import { SettingsPage } from '../../../pageObjects/settingsPage'
import { RIDES } from '../../../libs/constants'
import { TestData } from '../../../libs/testData'

// Refusals (no values, a year before 1900, a bike name that's taken) are checked in Vitest
// (athleteForm.test.ts) and the API tests (training/test_athlete.py, settings/test_bikes.py).
// Entries dated 2026, after every fixture ride, so no ride's FTP changes. They are this
// spec's own (claimed in libs/constants.ts) and removed first if an earlier run left them.
const MARCH = '2026-03-01'
const JUNE = '2026-06-01'
// The year of birth estimates threshold heart rate from age, for rides without power from
// that year on. This year's leaves every fixture ride (2025) without an estimate, so no
// other spec's TSS or fitness changes.
const THIS_YEAR = new Date().getFullYear()
// 90 % of the age-predicted max (208 - 0.7 x age) at age 0.
const ESTIMATE_AT_0 = '187 bpm'
// Bikes can't be deleted, so each run adds its own.
const RUN = Date.now().toString(36)
// The only ride the "indoor" default affects; claimed in libs/constants.ts, as is the slot.
const INDOOR_RIDE = RIDES.INDOOR
const INDOOR = 'Indoor (not Zwift)'

test('set up the athlete: values over time, and a year of birth', async ({ page }) => {
  const settings = new SettingsPage(page)

  await test.step("Start without this spec's entries", async () => {
    await settings.goto()
    await expect(settings.today.value('FTP')).toBeVisible()
    for (const date of [MARCH, JUNE]) {
      if (await settings.removeButton(date).count()) await settings.removeEntry(date)
    }
  })

  await test.step('Save FTP, weight (in lb), max and threshold heart rate from March', async () => {
    await settings.saveValues({
      from: MARCH,
      ftp: '250',
      weight: '165',
      maxHr: '188',
      thresholdHr: '165',
    })
    await expect(settings.notice).toHaveText(`Saved values from ${MARCH}.`)
    await expect(settings.entry(MARCH)).toContainText('250 W')
    await expect(settings.entry(MARCH)).toContainText('165.0 lb')
    await expect(settings.entry(MARCH)).toContainText('188 bpm')
    await expect(settings.entry(MARCH)).toContainText('165 bpm')
    await expect(settings.today.value('FTP')).toHaveText('250 W')
    await expect(settings.today.value('Threshold heart rate')).toHaveText('165 bpm')
  })

  await test.step('A new FTP from June; weight carries forward', async () => {
    await settings.saveValues({ from: JUNE, ftp: '260' })
    await expect(settings.today.value('FTP')).toHaveText('260 W')
    await expect(settings.today.value('Weight')).toHaveText('165.0 lb')
  })

  await test.step('Saving June again replaces it', async () => {
    await settings.saveValues({ from: JUNE, ftp: '265' })
    await expect(settings.entry(JUNE)).toHaveCount(1)
    await expect(settings.entry(JUNE)).toContainText('265 W')
  })

  await test.step('In metric, the weight is shown in kg', async () => {
    await settings.metricUnits.click()
    await expect(settings.entry(MARCH)).toContainText('74.8 kg')
    await expect(settings.weight, { message: 'The form should ask for kg too' }).toBeVisible()
    await expect(settings.form.getByText('Weight (kg)')).toBeVisible()
  })

  await test.step('Remove June: March applies again', async () => {
    await settings.removeEntry(JUNE)
    await expect(settings.today.value('FTP')).toHaveText('250 W')
  })

  await test.step('Start without a year of birth', async () => {
    await settings.setBirthYear('')
    await expect(settings.birthYearNotice).toHaveText('Year of birth cleared.')
  })

  await test.step('Born this year: the estimate is for age 0', async () => {
    await settings.setBirthYear(String(THIS_YEAR))
    await expect(settings.birthYearNotice).toHaveText(
      `Saved: born ${THIS_YEAR}. Estimated threshold heart rate today: ${ESTIMATE_AT_0}.`,
    )
    await expect(settings.birthYear, {
      message: 'The saved year should stay in the field',
    }).toHaveValue(String(THIS_YEAR))
  })

  await test.step('Clear it again', async () => {
    await settings.setBirthYear('')
    await expect(settings.birthYearNotice).toHaveText('Year of birth cleared.')
  })
})

test('set up a bike: add, rename, retire, bring back, and make it a default', async ({
  page,
  request,
}) => {
  const bikes = new BikesPage(page)
  const name = `Tarmac ${RUN}`
  const renamed = `Tarmac SL7 ${RUN}`

  await test.step('Add a road bike', async () => {
    await bikes.goto()
    await bikes.addBike(name, 'Road')
    await expect(bikes.addNotice).toHaveText(`Added ${name}.`)
    await expect(bikes.row(name)).toContainText('Road')
  })

  await test.step('Rename it and change its kind', async () => {
    await bikes.editButton(name).click()
    const form = bikes.editForm(name)
    await form.getByLabel('Name').fill(renamed)
    await form.getByLabel('Kind').selectOption({ label: 'Gravel' })
    await form.getByRole('button', { name: 'Save' }).click()
    await expect(bikes.row(renamed)).toContainText('Gravel')
    await expect(bikes.row(name), { message: 'The old name should be gone' }).toHaveCount(0)
  })

  await test.step('Retire it: hidden until retired bikes are shown', async () => {
    await bikes.retireButton(renamed).click()
    await expect(bikes.row(renamed), { message: 'Retired bikes are hidden' }).toHaveCount(0)
    await bikes.showRetired.check()
    await expect(bikes.row(renamed)).toContainText('(retired)')
  })

  await test.step('Bring it back', async () => {
    await bikes.bringBackButton(renamed).click()
    await expect(bikes.retireButton(renamed)).toBeVisible()
    await expect(bikes.row(renamed)).not.toContainText('(retired)')
  })
  const ride = new RidePage(page)
  const trainer = `Trainer bike ${RUN}`

  await test.step('Add a bike for indoor rides', async () => {
    await bikes.goto()
    await bikes.addBike(trainer, 'Trainer')
    await expect(bikes.addNotice).toHaveText(`Added ${trainer}.`)
  })

  await test.step('Make it the indoor default from 2000', async () => {
    // Replaces an earlier run's entry on the same date.
    await bikes.setDefault(INDOOR, '2000-01-01', trainer)
    await expect(bikes.defaultRow(INDOOR, '2000-01-01')).toContainText(trainer)
  })

  await test.step('Add an entry with no bike, then remove it', async () => {
    await bikes.setDefault(INDOOR, '2030-01-01', 'No bike')
    await expect(bikes.defaultRow(INDOOR, '2030-01-01')).toContainText('No bike')
    await bikes.removeDefault(INDOOR, '2030-01-01')
  })

  await test.step('Preview what applying the defaults would change', async () => {
    await bikes.previewButton.click()
    await expect(bikes.backfillResult).toContainText('Would change 1 ride:')
    await expect(bikes.backfillResult).toContainText(`${trainer}: 1 ride`)
  })

  await test.step('Apply them', async () => {
    await bikes.applyButton.click()
    await expect(bikes.backfillResult).toContainText('Changed 1 ride:')
  })

  await test.step('The indoor ride has the bike, marked as a default', async () => {
    await ride.goto(await new TestData(request).rideId(INDOOR_RIDE.file))
    await expect(ride.details.value('Bike')).toHaveText(`${trainer} (default)`)
  })

  await test.step('Applying again changes nothing; the bike totals its ride', async () => {
    await bikes.goto()
    // The indoor ride is 30 minutes, under an hour, so it shows in minutes.
    await expect(bikes.row(trainer)).toContainText('30 min')
    await bikes.previewButton.click()
    await expect(bikes.backfillResult).toHaveText('Every ride already has its default bike.')
  })
})
