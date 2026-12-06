import { test, expect } from '@playwright/test'
import { signIn, daysFromToday, typeInPicker } from './helpers.js'

// MH-09: an employee copies the slots of a week onto a later week, where the hikers find them,
// but not onto a week that has bookings (MH-130).
// From the week of the sample slots in seven days to the week four weeks later, where no other test has slots.
const SOURCE = daysFromToday(7)
const DESTINATION = daysFromToday(28)

async function copyWeek(page, from, to) {
  await typeInPicker(page, 'Source week (choose any date in the week)', from)
  await typeInPicker(page, 'Destination week (choose any date in the week)', to)
  await expect(page.getByText(/\d+ slots? will be copied from/)).toBeVisible()
  await page.getByRole('button', { name: 'Copy week' }).click()
  const dialog = page.getByRole('dialog').filter({ hasText: 'Copy this schedule?' })
  await dialog.getByRole('button', { name: 'Confirm copy' }).click()
  return dialog
}

test('an employee copies a week onto a later one, but not onto a week with bookings', async ({ page, browser }) => {
  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)
  await page.goto('/employee/slots')
  // the saved slots are loaded: before, the week fields are not ready to take a date
  await expect(page.getByText(/No saved slots in|will be copied from/)).toBeVisible()

  const copy = await copyWeek(page, SOURCE, DESTINATION)

  await expect(page.getByText(/\d+ slots? copied to the destination week\./)).toBeVisible()
  await expect(copy).toBeHidden()
  // a guest finds the service times of the sample data on the same weekday four weeks later,
  // with all the seats of their tables, as the bookings are not copied
  const guest = await (await browser.newContext()).newPage()
  await guest.goto('/availability')
  await typeInPicker(guest, 'Date', DESTINATION)
  await guest.getByRole('spinbutton', { name: 'Party size' }).fill('2')
  await expect(guest.getByRole('button', { name: /12:00–13:00/ })).toContainText('34 seats left')
  await expect(guest.getByRole('button', { name: /13:00–14:00/ })).toContainText('34 seats left')
  await expect(guest.getByRole('button', { name: /19:00–20:30/ })).toContainText('22 seats left')

  // the week of the sample bookings in ten days keeps its slots
  const refused = await copyWeek(page, DESTINATION, daysFromToday(10))

  await expect(refused.getByRole('alert')).toContainText('there are reservations')
})
