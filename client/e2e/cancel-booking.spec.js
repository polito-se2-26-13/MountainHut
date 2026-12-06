import { test, expect } from '@playwright/test'
import { signIn, daysFromToday, typeInPicker, choose, bookTable } from './helpers.js'

// MH-08: a hiker cancels a booking from the history; it stays there as cancelled and its seats are free again.
// John books here the first dinner in a week, where he has no booking, so the sample bookings of the other tests stay as they are.
const DINNER = 'Dinner 19:00 – 20:30'

async function freeSeatsAtDinner(page) {
  await page.goto('/customer/book-table')
  await typeInPicker(page, 'Date', daysFromToday(7))
  await choose(page, 'Service time', DINNER)
  const seats = page.getByText(/^\d+ seats? remaining$/)
  await expect(seats).toBeVisible()
  return seats.textContent()
}

test('a hiker cancels a booking, keeps it in the history and gives its seats back', async ({ page }) => {
  await signIn(page, 'hiker3@example.com')
  await expect(page).toHaveURL(/\/home\/hiker/)
  const seatsBefore = await freeSeatsAtDinner(page)
  await bookTable(page, { date: daysFromToday(7), time: DINNER, guests: 2 })
  const confirmation = page.getByRole('status', { name: 'Your table is reserved' })
  await expect(confirmation).toBeVisible()
  const reference = (await confirmation.locator('strong').first().textContent()).trim()

  await page.goto('/customer/reservations')
  const booking = page.getByRole('listitem').filter({ hasText: reference })
  await expect(booking).toContainText('Confirmed')
  await booking.getByRole('button', { name: 'Cancel booking' }).click()
  const dialog = page.getByRole('dialog', { name: 'Cancel booking' })
  await expect(dialog).toContainText(reference)
  await dialog.getByRole('button', { name: 'Cancel booking' }).click()

  await expect(page.getByText('Booking cancelled. The seats are free again.')).toBeVisible()
  await expect(booking).toContainText('Cancelled')
  // the buttons fade out but keep their place until the page is reloaded
  await expect(booking.getByRole('button', { name: 'Cancel booking' })).toBeHidden()
  // the two seats are free again for the other hikers
  expect(await freeSeatsAtDinner(page)).toBe(seatsBefore)
})
