import { test, expect } from '@playwright/test'
import { signIn, daysFromToday, typeInPicker } from './helpers.js'
import { formatWeekRange, mondayOfWeek } from '../src/utils/slots.js'

// MH-09: an employee copies the slots of a week onto a later week, where the hikers find them,
// but not onto a week that has bookings (MH-130).
// From the week of the sample slots in seven days to the week four weeks later, where no other test has slots.
const SOURCE = daysFromToday(7)
const DESTINATION = daysFromToday(28)

// the page shows a week by its days, as 7 – 13 Dec 2026
function week(day) {
  return formatWeekRange(mondayOfWeek(day))
}

async function copyWeek(page, from, to) {
  // both weeks are chosen on a calendar, by any of their days (#79)
  await typeInPicker(page, 'Week to copy', from)
  await expect(page.getByText(`${week(from)}, `)).toBeVisible()
  // here the same weekday as the one copied
  await typeInPicker(page, 'Into the week of', to)
  await expect(page.getByText(`${week(to)}, `)).toBeVisible()
  await page.getByRole('button', { name: 'Copy week' }).click()
  const dialog = page.getByRole('dialog', { name: 'Copy a week' })
  await dialog.getByRole('button', { name: 'Copy week' }).click()
  return dialog
}

test('an employee copies a week onto a later one, but not onto a week with bookings', async ({ page, browser }) => {
  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)
  await page.goto('/employee/slots')
  // the saved weeks are loaded before one can be chosen
  await expect(page.getByText('Any day of a week with saved service times')).toBeVisible()

  const copy = await copyWeek(page, SOURCE, DESTINATION)

  await expect(page.getByText(`copied to ${week(DESTINATION)}.`)).toBeVisible()
  await expect(copy).toBeHidden()
  // a guest finds the service times of the sample data on the same weekday four weeks later,
  // with all the seats of their tables, as the bookings are not copied
  const guest = await (await browser.newContext()).newPage()
  await guest.goto('/availability')
  await typeInPicker(guest, 'Date', DESTINATION)
  await guest.getByRole('spinbutton', { name: 'Number of guests' }).fill('2')
  await expect(guest.getByRole('button', { name: /12:00 – 13:00/ })).toContainText('34 seats left')
  await expect(guest.getByRole('button', { name: /13:00 – 14:00/ })).toContainText('34 seats left')
  await expect(guest.getByRole('button', { name: /19:00 – 20:30/ })).toContainText('22 seats left')

  // the week of the sample bookings in ten days keeps its slots
  const refused = await copyWeek(page, DESTINATION, daysFromToday(10))

  await expect(refused.getByRole('alert')).toHaveText('That week has bookings, so it cannot be replaced.')
})
