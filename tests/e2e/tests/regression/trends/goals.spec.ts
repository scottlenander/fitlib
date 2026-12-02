import { test, expect } from '@playwright/test'
import { SettingsPage } from '../../../pageObjects/settingsPage'
import { TrendsPage } from '../../../pageObjects/trendsPage'
import { expectNoViolations } from '../../../libs/accessibility'
import { TestData } from '../../../libs/testData'

// Goals are library-wide; this spec owns them, clearing them first and removing them at the
// end. The fixture rides are from 2025, so nothing is ridden this week or month.

const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

// This week's Monday as the app shows it: "Mon 30 Nov 2026".
function thisMonday(): string {
  const day = new Date()
  day.setDate(day.getDate() - ((day.getDay() + 6) % 7))
  const dd = String(day.getDate()).padStart(2, '0')
  return `${DAYS[day.getDay()]} ${dd} ${MONTHS[day.getMonth()]} ${day.getFullYear()}`
}

test('goals set in Settings show their progress on Trends', async ({ page, request }) => {
  const settings = new SettingsPage(page)
  const trends = new TrendsPage(page)

  await test.step('Start without goals', async () => {
    await new TestData(request).clearGoals()
    await settings.goto()
    await expect(settings.goals).toBeVisible()
    await expect(settings.goalsTable, { message: 'No goals yet, so no table' }).toBeHidden()
  })

  await test.step('A target of 0 is refused', async () => {
    await settings.setGoal('Each week', 'Riding time', '0')
    await expect(settings.goalError).toHaveText('Give a target above 0.')
    await expect(settings.goalsTable, { message: 'Nothing should be saved' }).toBeHidden()
  })

  await test.step('Set a weekly riding time goal: it starts this week', async () => {
    await settings.setGoal('Each week', 'Riding time', '8')
    await expect(settings.goalNotice).toHaveText('Set the weekly riding time goal: 8 h.')
    await expect(settings.goal('Weekly riding time')).toContainText('8 h')
    await expect(settings.goal('Weekly riding time')).toContainText(thisMonday())
  })

  await test.step('Set it again: replaced, not added', async () => {
    await settings.setGoal('Each week', 'Riding time', '10')
    await expect(settings.goal('Weekly riding time')).toContainText('10 h')
    await expect(settings.goalsTable.getByRole('rowheader')).toHaveCount(1)
  })

  await test.step('A monthly distance goal, in miles, beside it', async () => {
    await settings.goalMeasure.selectOption({ label: 'Distance' })
    await expect(settings.goalForm.getByLabel('Target (mi)')).toBeVisible()
    await settings.setGoal('Each month', 'Distance', '400')
    await expect(settings.goalsTable.getByRole('rowheader')).toHaveText([
      'Weekly riding time',
      'Monthly distance',
    ])
    await expect(settings.goal('Monthly distance')).toContainText('400.0 mi')
    await expectNoViolations(page)
  })

  await test.step('Trends shows each goal this week or month', async () => {
    await settings.goals.getByRole('link', { name: 'Trends' }).click()
    await expect(trends.heading).toBeVisible()
    await expect(trends.goal('Weekly riding time')).toContainText('0 min of 10 h this week')
    await expect(trends.goal('Monthly distance')).toContainText('0.0 mi of 400.0 mi this month')
    await expect(trends.goalBar('Weekly riding time')).toHaveAccessibleName(
      'Weekly riding time: 0 % done',
    )
    await expectNoViolations(page)
  })

  await test.step('Remove both from Settings: Trends has no Goals section', async () => {
    await trends.goals.getByRole('link', { name: 'Change goals in Settings' }).click()
    await settings.removeGoal('weekly riding time').click()
    await expect(settings.goalsTable.getByRole('rowheader')).toHaveText(['Monthly distance'])
    await settings.removeGoal('monthly distance').click()
    await expect(settings.goalsTable).toBeHidden()
    // Goals load in their own request; wait for it, so "hidden" means none.
    const goals = page.waitForResponse((r) => r.url().endsWith('/api/goals'))
    await trends.goto()
    await goals
    await expect(trends.heading).toBeVisible()
    await expect(trends.goals, { message: 'Without goals there is no Goals section' }).toBeHidden()
  })
})
