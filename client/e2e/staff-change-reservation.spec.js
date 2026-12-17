import { test, expect } from '@playwright/test'
import { signIn } from './helpers.js'

// MH-13: staff can update party size and requirements, with tables assigned again.
test('an employee changes a reservation and its table assignment', async ({ page }) => {
  const reference = 'MH-20261030-ALX01'
  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)
  await page.goto('/employee/reservations')

  await page.getByLabel('Reference').fill(reference)
  await page.getByRole('button', { name: 'Search reservations' }).click()

  const booking = page.getByRole('listitem').filter({ hasText: reference })
  await expect(booking).toContainText('Alex Smith')
  await expect(booking).toContainText('4 guests, table T1')
  await booking.getByRole('button', { name: 'Modify booking' }).click()

  const dialog = page.getByRole('dialog', { name: 'Modify booking' })
  await dialog.getByRole('spinbutton', { name: 'Number of guests' }).fill('5')
  await dialog.getByLabel('Requirement 1 description').fill('2 vegan meals')
  await dialog.getByRole('button', { name: /Add another/ }).click()
  await dialog.getByLabel('Requirement 3 description').fill('1 dairy allergy')
  await dialog.getByRole('checkbox', { name: 'This requirement involves an allergy' }).nth(2).check()
  await dialog.getByRole('button', { name: 'Save changes' }).click()

  await expect(page.getByText('Booking updated. A confirmation email is on its way to the hiker.')).toBeVisible()
  await expect(booking).toContainText('5 guests')
  await expect(booking).toContainText('2 vegan meals')
  await expect(booking).toContainText('1 gluten allergy')
  await expect(booking).toContainText('1 dairy allergy')
  await expect(booking.locator('.reservation-card-details > span').first()).not.toContainText('T1')
})
