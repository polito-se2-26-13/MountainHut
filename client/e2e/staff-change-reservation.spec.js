import { test, expect } from '@playwright/test'
import { signIn } from './helpers.js'

// MH-13: staff can update party size and requirements, with tables assigned again.
// Elena's booking is the one no other test changes: 2 guests at T1, lunch at 12:00 one week from today.
// With 7 guests only T3, the table of 8, can take the party.
test('an employee changes a reservation and its table assignment', async ({ page }) => {
  const reference = 'MH-20261030-ELN02'
  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)
  await page.goto('/employee/reservations')

  await page.getByLabel('Reference').fill(reference)
  await page.getByRole('button', { name: 'Search reservations' }).click()

  const booking = page.getByRole('listitem').filter({ hasText: reference })
  await expect(booking).toContainText('Elena Moretti')
  await expect(booking).toContainText('2 guests, table T1')
  await booking.getByRole('button', { name: 'Modify booking' }).click()

  const dialog = page.getByRole('dialog', { name: 'Modify booking' })
  await dialog.getByRole('spinbutton', { name: 'Number of guests' }).fill('7')
  await dialog.getByLabel('Requirement 1 description').fill('1 high chair')
  await dialog.getByRole('button', { name: /Add another/ }).click()
  await dialog.getByLabel('Requirement 2 description').fill('1 dairy allergy')
  await dialog.getByRole('checkbox', { name: 'This requirement involves an allergy' }).nth(1).check()
  await dialog.getByRole('button', { name: 'Save changes' }).click()

  await expect(page.getByText('Booking updated. A confirmation email is on its way to the hiker.')).toBeVisible()
  await expect(booking).toContainText('7 guests, table T3')
  await expect(booking).toContainText('1 high chair')
  await expect(booking).not.toContainText('High chair requested for toddler')
  await expect(booking).toContainText('1 dairy allergy')
})
