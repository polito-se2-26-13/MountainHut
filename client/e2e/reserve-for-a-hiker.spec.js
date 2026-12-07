import { test, expect } from '@playwright/test'
import { signIn, daysFromToday, typeInPicker, choose } from './helpers.js'
import { formatDate } from '../src/utils/slots.js'

// MH-07: the staff books for a hiker with an account, for a quick guest without one, or for a new hiker,
// whose account gets a temporary password to change at the first login (PO #36 and #46).
// All on the second lunch in a week, where Elena has no booking: one booking per hiker and slot.
const DAY = daysFromToday(7)
const LUNCH = 'Lunch 13:00 – 14:00'
const NEW_PASSWORD = 'Edelweiss-2026'

async function startReservation(page, guests) {
  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)
  await page.goto('/employee/reservations/new')
  await typeInPicker(page, 'Date', DAY)
  await choose(page, 'Service time', LUNCH)
  await page.getByRole('spinbutton', { name: 'Number of guests' }).fill(String(guests))
  await expect(page.getByText(/seats remaining/)).toBeVisible()
}

async function createReservation(page, guests) {
  await page.getByRole('button', { name: 'Create reservation' }).click()
  const created = page.getByRole('dialog', { name: 'Reservation created' })
  await expect(created).toContainText(`A table for ${guests} ${guests === 1 ? 'hiker' : 'hikers'} on ${formatDate(DAY)}, 13:00 – 14:00.`)
  return created
}

// the booking made by the staff is in the history of the hiker, read in a browser of their own
async function expectInTheHistory(browser, reference, email, password) {
  const hiker = await (await browser.newContext()).newPage()
  await signIn(hiker, email, password)
  await expect(hiker).toHaveURL(/\/home\/hiker/)
  await hiker.goto('/customer/reservations')
  await expect(hiker.getByRole('listitem').filter({ hasText: reference })).toContainText('Confirmed')
}

test('an employee books for a hiker with an account, who finds the booking in the history', async ({ page, browser }) => {
  await startReservation(page, 2)
  await page.getByLabel('Find by name, phone or email').fill('Elena')
  const results = page.getByRole('radiogroup', { name: 'Search results' })
  // the round button of antd hides its input, so the name is clicked
  await results.getByText('Elena Moretti').click()
  await expect(results.getByRole('radio', { name: /Elena Moretti/ })).toBeChecked()

  const created = await createReservation(page, 2)

  const reference = (await created.locator('strong').first().textContent()).trim()
  expect(reference).toMatch(/^MH-\d{8}-[A-Z0-9]+$/)
  await expectInTheHistory(browser, reference, 'hiker2@example.com')
})

test('an employee books for a quick guest without an account', async ({ page }) => {
  await startReservation(page, 1)
  await page.getByText('Guest without account', { exact: true }).click()
  await page.getByLabel('Name').fill('Walk-in Hiker')
  await page.getByLabel('Phone').fill('+39 333 0001111')

  const created = await createReservation(page, 1)

  await expect(created).toContainText('Tables:')
  await expect(created).not.toContainText('temporary password')
})

test('an employee books for a new hiker, who sets a password at the first login', async ({ page, browser }) => {
  await startReservation(page, 2)
  await page.getByText('New account', { exact: true }).click()
  await page.getByLabel('First name').fill('Nina')
  await page.getByLabel('Last name').fill('Mountain')
  await page.getByLabel('Email').fill('nina.mountain@example.com')
  await page.getByLabel('Phone').fill('+39 333 2223333')

  const created = await createReservation(page, 2)

  const reference = (await created.locator('strong').first().textContent()).trim()
  const temporaryPassword = (await created.locator('.temporary-password strong').textContent()).trim()
  // the temporary password opens only the page to choose a new one
  const hiker = await (await browser.newContext()).newPage()
  await signIn(hiker, 'nina.mountain@example.com', temporaryPassword)
  await expect(hiker.getByRole('heading', { name: 'Create your password' })).toBeVisible()
  await hiker.getByLabel('New password', { exact: true }).fill(NEW_PASSWORD)
  await hiker.getByLabel('Confirm new password').fill(NEW_PASSWORD)
  await hiker.getByRole('button', { name: 'Set password' }).click()
  await expect(hiker).toHaveURL(/\/login/)
  await expectInTheHistory(browser, reference, 'nina.mountain@example.com', NEW_PASSWORD)
})
