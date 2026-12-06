import { test, expect } from '@playwright/test'
import { signIn, daysFromToday, typeInPicker, choose } from './helpers.js'

async function openReservationPage(page) {
  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)
  await page.goto('/employee/reservations/new')
  await expect(page.getByRole('heading', { name: 'Reserve for a hiker' })).toBeVisible()
}

async function fillReservationDetails(page, partySize = 2) {
  await typeInPicker(page, 'Date', daysFromToday(7))
  await choose(page, 'Service time', '19:00 – 20:30 · Dinner')
  await page.getByRole('spinbutton', { name: 'Party size' }).fill(String(partySize))
  await expect(page.getByText(/seats remaining/)).toBeVisible()
}

test('an employee reserves a dinner for an existing hiker', async ({ page }) => {
  await openReservationPage(page)
  await fillReservationDetails(page, 2)

  await page.getByLabel('Find by name, phone or email').fill('Alex Smith')
  await expect(page.getByLabel('Search results')).toBeVisible()
  await page.getByLabel('Search results').click()
  await page.getByText('Alex Smith · +393401234567', { exact: true }).click()
  await expect(page.getByText(/Selected: Alex Smith/)).toBeVisible()

  await page.getByRole('button', { name: 'Create reservation' }).click()

  const dialog = page.getByRole('dialog', { name: 'Reservation created' })
  await expect(dialog).toBeVisible()
  await expect(dialog).toContainText('2 hikers')
  await expect(dialog).toContainText('Tables:')
  const reference = await dialog.locator('strong').first().textContent()
  expect(reference.trim()).toMatch(/^MH-\d{8}-[A-Z0-9]+$/)
})

test('an employee reserves a dinner for a quick guest', async ({ page }) => {
  await openReservationPage(page)
  await fillReservationDetails(page, 1)

  await page.getByText('Quick guest', { exact: true }).click()
  await page.getByLabel('Name', { exact: false }).fill('Walk-in Hiker')
  await page.getByLabel('Phone', { exact: false }).fill('+39 333 0001111')

  await page.getByRole('button', { name: 'Create reservation' }).click()

  const dialog = page.getByRole('dialog', { name: 'Reservation created' })
  await expect(dialog).toBeVisible()
  await expect(dialog).toContainText('1 hiker')
  await expect(dialog).toContainText('Tables:')
})

test('an employee creates a new hiker account while reserving', async ({ page }) => {
  await openReservationPage(page)
  await fillReservationDetails(page, 2)

  await page.getByText('New account', { exact: true }).click()
  await page.getByLabel('First name', { exact: false }).fill('Nina')
  await page.getByLabel('Last name', { exact: false }).fill('Mountain')
  await page.getByLabel('Email', { exact: false }).fill('nina.mountain@example.com')
  await page.getByLabel('Phone', { exact: false }).fill('+39 333 2223333')

  await page.getByRole('button', { name: 'Create reservation' }).click()

  const dialog = page.getByRole('dialog', { name: 'Reservation created' })
  await expect(dialog).toBeVisible()
  await expect(dialog).toContainText('Please share this temporary password')
  await expect(dialog.getByRole('button', { name: 'Copy password' })).toBeVisible()
  await expect(dialog).toContainText('2 hikers')
})
