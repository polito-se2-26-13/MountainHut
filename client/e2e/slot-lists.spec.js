import { test, expect } from '@playwright/test'
import { signIn } from './helpers.js'

// MH-101: E2E test of the slot page with the lists
test('an employee views service times and tables and verifies table capacity selection', async ({ page }) => {
  // 1. Login as employee
  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)

  // 2. Open Times & tables page
  await page.getByRole('link', { name: /Times & tables/ }).click()
  await expect(page.getByRole('heading', { name: 'Service slots & table setup' })).toBeVisible()

  // 3. Verify the service time selector is displayed
  const serviceTimeSelect = page.getByRole('combobox').first()
  await expect(serviceTimeSelect).toBeVisible()

  // 4. Verify the defined tables list
  const tableList = page.getByRole('group', { name: 'Defined tables' })
  await expect(tableList).toBeVisible()

  const tableButtons = tableList.getByRole('button')
  const tableCount = await tableButtons.count()
  expect(tableCount).toBeGreaterThan(0)

  // 5. Verify the first table displays its capacity
  const firstTable = tableButtons.first()
  await expect(firstTable).toBeVisible()

  const firstTableText = await firstTable.innerText()
  const capacityMatch = firstTableText.match(/(\d+)\s+seats/)
  expect(capacityMatch).not.toBeNull()

  const firstTableCapacity = Number(capacityMatch[1])

  // 6. Select the first table and verify total capacity
  await firstTable.click()

  const totalCapacity = page.locator('.capacity-card strong')
  await expect(totalCapacity).toHaveText(String(firstTableCapacity))

  // 7. Select the second table and verify the combined capacity
  if (tableCount > 1) {
    const secondTable = tableButtons.nth(1)
    const secondTableText = await secondTable.innerText()
    const secondCapacityMatch = secondTableText.match(/(\d+)\s+seats/)

    expect(secondCapacityMatch).not.toBeNull()
    const secondTableCapacity = Number(secondCapacityMatch[1])

    await secondTable.click()

    await expect(totalCapacity).toHaveText(
      String(firstTableCapacity + secondTableCapacity)
    )
  }

  // 8. Clear the selection and verify capacity returns to zero
  await page.getByRole('button', { name: 'Clear selection' }).click()
  await expect(totalCapacity).toHaveText('0')
})