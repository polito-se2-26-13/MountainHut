import { test, expect } from '@playwright/test'
import { signIn, daysFromToday, typeInPicker, choose } from './helpers.js'
import { formatDate } from '../src/utils/slots.js'

// MH-02: an employee chooses the tables of a slot, each with its own seats, and hikers can book only those seats
test('an employee creates a slot with its tables and a hiker sees its free seats', async ({ page, browser }) => {
  // the sample data has no slots two weeks from today
  const day = daysFromToday(14)
  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)
  await page.getByRole('link', { name: /Times & tables/ }).click()

  await typeInPicker(page, 'Date', day)
  // a service time that is not in the list yet is defined in its own window (PO #47)
  await page.getByRole('button', { name: '+ New service time' }).click()
  const newTime = page.getByRole('dialog', { name: 'Define a new service time' })
  await typeInPicker(page, 'Starting time', '12:00')
  await typeInPicker(page, 'Ending time', '14:00')
  await choose(page, 'Meal type', 'Lunch')
  await newTime.getByRole('button', { name: 'Create service time' }).click()
  // the tables come from the list of the physical tables: T1 has 6 seats and T2 has 4 in the sample data
  await page.getByRole('button', { name: 'T1 6 seats', exact: true }).click()
  await page.getByRole('button', { name: 'T2 4 seats', exact: true }).click()
  await page.getByRole('button', { name: 'Save', exact: true }).click()
  await expect(page.getByText(`Saved for ${formatDate(day)}.`)).toBeVisible()
  // the logo of the bar goes to the home of the role, not to the page before in the browser history
  await page.getByRole('link', { name: 'MountainHut dashboard' }).click()
  await expect(page).toHaveURL(/\/home\/employee/)
  // also from a page opened directly, as from a shared link, where the history has nothing before it
  const guest = await (await browser.newContext()).newPage()
  await guest.goto('/availability')
  await guest.getByRole('link', { name: 'MountainHut home' }).click()
  await expect(guest).toHaveURL((url) => url.pathname === '/')

  // a hiker, in a browser of their own, finds the new slot with the 10 seats of its two tables
  const hiker = await (await browser.newContext()).newPage()
  await signIn(hiker, 'hiker3@example.com')
  await expect(hiker).toHaveURL(/\/home\/hiker/)
  await hiker.goto('/customer/book-table')
  await typeInPicker(hiker, 'Date', day)
  await choose(hiker, 'Service time', 'Lunch 12:00 – 14:00')
  await expect(hiker.getByText('10 seats remaining')).toBeVisible()
})
