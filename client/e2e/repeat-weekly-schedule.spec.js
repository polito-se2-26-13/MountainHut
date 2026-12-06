import { test, expect } from '@playwright/test'
import { signIn, daysFromToday, typeInPicker, choose } from './helpers.js'

test('an employee repeats the weekly schedule in another week', async ({ page }) => {
  const destinationDate = daysFromToday(21)

  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)
  await page.goto('/employee/slots')
  await expect(page.getByRole('heading', { name: 'Service slots & table setup' })).toBeVisible()

  await choose(page, 'Defined service time', '12:00–13:00 · Lunch')
  await page.getByRole('button', { name: 'T1 6 seats · Indoor Main Hall' }).click()
  await page.getByRole('button', { name: 'Save time slot' }).click()
  await expect(page.getByText('Time slot and table configuration saved.')).toBeVisible()

  await typeInPicker(page, 'Destination week (choose any date in the week)', destinationDate)

  await expect(page.getByText(/slot[s]? will be copied from/)).toBeVisible()
  await page.getByRole('button', { name: 'Copy week' }).click()

  const dialog = page.getByRole('dialog').filter({ hasText: 'Copy this schedule?' })
  await expect(dialog).toBeVisible()
  await expect(dialog).toContainText('Copy this schedule?')
  await expect(dialog.getByRole('button', { name: 'Confirm copy' })).toBeEnabled()

  await dialog.getByRole('button', { name: 'Confirm copy' }).click()

  await expect(page.getByText(/slots? copied to the destination week/)).toBeVisible()
  await expect(dialog).not.toBeVisible()
})
