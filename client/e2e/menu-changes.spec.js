import { test, expect } from '@playwright/test'
import dayjs from 'dayjs'
import { daysFromToday, signIn, typeInPicker } from './helpers.js'

// MH-10: the notes of a menu have bold and lists (clarification of the PO), and the change of a menu
// served on two days goes only to the day the employee chooses (PO issue #59)
test('an employee changes a menu served on two days for the second day only, and guests see its notes formatted', async ({ page }) => {
  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)
  await page.goto('/employee/menus')

  await page.getByRole('button', { name: '+ New dish' }).click()
  const dishWindow = page.getByRole('dialog', { name: 'New dish' })
  await dishWindow.getByLabel('Dish name').fill('Barley soup')
  await dishWindow.getByLabel('Ingredients').fill('barley, carrots')
  await dishWindow.getByRole('button', { name: 'Save dish' }).click()
  await expect(dishWindow).toBeHidden()

  // the new dish is already ticked in the menu
  await page.getByLabel('Menu name').fill('Alpine lunch')
  const notes = page.getByLabel(/^Notes/)
  await notes.fill('Wine and water included')
  await notes.press('Control+A')
  await page.getByRole('button', { name: 'Bold' }).click()
  await notes.press('End')
  await notes.press('Enter')
  await notes.pressSequentially('Drinks')
  await page.getByRole('button', { name: 'List', exact: true }).click()
  await notes.press('End')
  await notes.press('Enter')
  await notes.pressSequentially('Water')
  await page.getByRole('button', { name: 'Sub-item' }).click()
  await expect(notes).toHaveValue('**Wine and water included**\n- Drinks\n  - Water')
  await expect(page.locator('.formatting-preview strong')).toHaveText('Wine and water included')

  for (const days of [1, 2]) {
    await typeInPicker(page, 'Date', daysFromToday(days))
    await page.locator('label.menu-slot-option', { hasText: '12:00 – 13:00' }).getByRole('checkbox').check()
  }
  await page.getByRole('button', { name: 'Save menu' }).click()
  // the button takes no click while it saves
  await expect(page.getByText('Menu saved.')).toBeVisible()

  await page.getByLabel('Menu name').fill('Alpine Sunday lunch')
  await page.getByRole('button', { name: 'Save menu' }).click()
  const choice = page.getByRole('dialog', { name: 'Which times get the changes?' })
  await expect(choice.getByRole('button', { name: 'Save menu' })).toBeDisabled()
  await choice.locator('label', { hasText: dayjs(daysFromToday(2)).format('ddd D MMM YYYY') }).getByRole('checkbox').check()
  await choice.getByRole('button', { name: 'Save menu' }).click()
  // both versions stay among the saved menus, each one for its own day
  await expect(page.getByRole('button', { name: /Alpine Sunday lunch/ })).toBeVisible()
  await expect(page.getByRole('button', { name: /^Alpine lunch/ })).toBeVisible()

  // the day buttons are found by their date, as the sample data counts the days in UTC and the page in local time
  await page.goto('/meals')
  await page.getByRole('button', { name: dayjs(daysFromToday(1)).format('ddd D MMM YYYY') }).click()
  await expect(page.getByRole('heading', { name: 'Alpine lunch', exact: true })).toBeVisible()
  await expect(page.locator('.meal-menu-notes strong')).toHaveText('Wine and water included')
  await expect(page.locator('.meal-menu-notes li li')).toHaveText('Water')
  await page.getByRole('button', { name: dayjs(daysFromToday(2)).format('ddd D MMM YYYY') }).click()
  await expect(page.getByRole('heading', { name: 'Alpine Sunday lunch', exact: true })).toBeVisible()
})
