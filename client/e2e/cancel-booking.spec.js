import { test, expect } from '@playwright/test'
import { signIn } from './helpers.js'

test('a hiker cancels a booking and sees it in cancelled status', async ({ page }) => {
  await signIn(page, 'hiker1@example.com')
  await expect(page).toHaveURL(/\/home\/hiker/)
  await page.goto('/customer/reservations')

  const booking = page.getByRole('listitem').filter({ hasText: 'MH-20261030-ALX01' })
  await expect(booking).toContainText('CONFIRMED')

  await booking.getByRole('button', { name: 'Cancel booking' }).click()

  const dialog = page.getByRole('dialog', { name: 'Cancel booking' })
  await expect(dialog).toBeVisible()
  await expect(dialog).toContainText('MH-20261030-ALX01')
  await expect(dialog).toContainText('Your seats go back to the other hikers straight away')

  await dialog.getByRole('button', { name: 'Cancel booking' }).click()

  await expect(page.getByText('Booking cancelled. The seats are free again.')).toBeVisible()
  await expect(booking).toContainText('CANCELLED')
  await expect(booking.getByRole('button', { name: 'Cancel booking' })).toHaveCount(0)
})
