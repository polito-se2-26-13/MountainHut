import { test, expect } from '@playwright/test'
import { signIn, daysFromToday, typeInPicker } from './helpers.js'

async function expectTableOccupancy(slot, tableNumber, capacity, booked, free) {
  const cells = slot.getByRole('row').filter({ hasText: tableNumber }).getByRole('cell')
  await expect(cells.nth(0)).toHaveText(tableNumber)
  await expect(cells.nth(2)).toHaveText(String(capacity))
  await expect(cells.nth(3)).toHaveText(String(booked))
  await expect(cells.nth(4)).toHaveText(String(free))
}

// MH-12: employees see booked and remaining seats for every service time and table.
test('an employee monitors the occupancy of a day', async ({ page }) => {
  const day = daysFromToday(10)
  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)
  await page.getByRole('navigation', { name: 'Employee actions' })
    .getByRole('link', { name: /Occupancy/ }).click()
  await expect(page).toHaveURL(/\/employee\/occupancy/)

  await typeInPicker(page, 'Date', day)
  await expect(page.locator('.occupancy-slot')).toHaveCount(4)

  const dailyTotals = page.getByRole('region', { name: 'Daily occupancy totals' })
  await expect(dailyTotals.locator(':scope > div').nth(0)).toHaveText(/Total capacity\s*30\s*30 seats/)
  await expect(dailyTotals.locator(':scope > div').nth(1)).toHaveText(/Booked\s*14\s*14 seats/)
  await expect(dailyTotals.locator(':scope > div').nth(2)).toHaveText(/Remaining\s*16\s*16 seats/)

  const lunch = page.locator('.occupancy-slot').filter({
    has: page.getByRole('heading', { name: '13:00 – 14:00' }),
  })
  await expect(lunch.locator('.occupancy-numbers > div').nth(0)).toHaveText(/Capacity\s*12/)
  await expect(lunch.locator('.occupancy-numbers > div').nth(1)).toHaveText(/Booked\s*6/)
  await expect(lunch.locator('.occupancy-numbers > div').nth(2)).toHaveText(/Remaining\s*6/)
  await expectTableOccupancy(lunch, 'T10', 6, 4, 2)
  await expectTableOccupancy(lunch, 'T11', 4, 1, 3)
  await expectTableOccupancy(lunch, 'T12', 2, 1, 1)

  const fullDinner = page.locator('.occupancy-slot').filter({
    has: page.getByRole('heading', { name: '19:00 – 20:30' }),
  })
  await expect(fullDinner.locator('.occupancy-numbers > div').nth(1)).toHaveText(/Booked\s*8/)
  await expect(fullDinner.locator('.occupancy-numbers > div').nth(2)).toHaveText(/Remaining\s*0/)
})

test('a hiker cannot open the staff occupancy page', async ({ page }) => {
  await signIn(page, 'hiker1@example.com')
  await expect(page).toHaveURL(/\/home\/hiker/)

  await page.goto('/employee/occupancy')

  await expect(page).toHaveURL(/\/home\/hiker/)
  await expect(page.getByRole('heading', { name: 'Occupancy' })).toHaveCount(0)
})
