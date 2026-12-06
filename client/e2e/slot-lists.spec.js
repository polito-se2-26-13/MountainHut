import { test, expect } from '@playwright/test'
import { signIn } from './helpers.js'

// MH-101: the slot page lists the saved service times and the tables, and adds up the seats of the chosen tables
test('an employee sees the service times and the tables, with the seats of the chosen ones', async ({ page }) => {
  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)
  await page.getByRole('link', { name: /Times & tables/ }).click()
  await expect(page.getByRole('heading', { name: 'Times & tables' })).toBeVisible()

  // the times of the sample data are in the menu
  await page.getByRole('combobox', { name: /Service time/ }).click()
  for (const time of ['Lunch 12:00 – 13:00', 'Lunch 13:00 – 14:00', 'Dinner 19:00 – 20:30', 'Dinner 20:30 – 22:00']) {
    await expect(page.getByTitle(time)).toBeVisible()
  }
  await page.keyboard.press('Escape')

  // T1 has 6 seats and T2 has 4 in the sample data
  const tables = page.getByRole('region', { name: 'Tables', exact: true })
  const t1 = tables.getByRole('button', { name: 'T1 6 seats', exact: true })
  await t1.click()
  await expect(tables.getByText('1 table chosen, 6 seats')).toBeVisible()
  await tables.getByRole('button', { name: 'T2 4 seats', exact: true }).click()
  await expect(tables.getByText('2 tables chosen, 10 seats')).toBeVisible()

  await tables.getByRole('button', { name: 'Clear selection' }).click()
  await expect(tables.getByText('No tables chosen')).toBeVisible()
  await expect(t1).toHaveAttribute('aria-pressed', 'false')
})
