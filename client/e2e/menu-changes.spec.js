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

// MH-11: a visitor can find the service times and meals of a day without signing in, including dish details.
test('a visitor sees meal times, a published menu, and dish details without signing in', async ({ page }) => {
  await signIn(page, 'employee@mountainhut.com')
  await expect(page).toHaveURL(/\/home\/employee/)
  await page.goto('/employee/menus')

  await page.getByRole('button', { name: '+ New dish' }).click()
  const dishWindow = page.getByRole('dialog', { name: 'New dish' })
  await dishWindow.getByLabel('Dish name').fill('Mountain trout')
  await dishWindow.getByLabel('Ingredients').fill('trout, potatoes, lemon')
  await dishWindow.getByLabel('Description').fill('Grilled trout with herbs.')
  await dishWindow.locator('.allergene-picker').getByText('Fish', { exact: true }).click()
  await dishWindow.getByLabel('Price in euro').fill('14')
  await dishWindow.getByRole('button', { name: 'Save dish' }).click()
  await expect(dishWindow).toBeHidden()

  await page.getByLabel('Menu name').fill('Lakeside dinner')
  await page.locator('.pricing-toggle').getByRole('switch').click()
  await page.getByLabel('Price per person').fill('18.50')

  const day = daysFromToday(3)
  await typeInPicker(page, 'Date', day)
  await page.locator('label.menu-slot-option', { hasText: '19:00 – 20:30' }).getByRole('checkbox').check()
  await page.getByRole('button', { name: 'Save menu' }).click()
  await expect(page.getByText('Menu saved.')).toBeVisible()

  await page.getByLabel('Open account menu').click()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/\/login/)
  await page.goto('/meals')
  await page.getByRole('button', { name: dayjs(day).format('ddd D MMM YYYY') }).click()

  const dinner = page.locator('.meal-slot-card').filter({
    has: page.getByRole('heading', { name: 'Lakeside dinner', exact: true }),
  })
  await expect(dinner).toBeVisible()
  await expect(dinner.getByText('19:00 – 20:30', { exact: true })).toBeVisible()
  await expect(dinner.getByText(/EUR 18\.50/)).toBeVisible()
  await expect(dinner.getByText('Fixed price menu', { exact: true })).toBeVisible()

  await dinner.getByRole('button', { name: /Mountain trout/ }).click()
  const dishDetail = page.getByRole('dialog')
  await expect(dishDetail.getByRole('heading', { name: 'Mountain trout' })).toBeVisible()
  await expect(dishDetail.getByText('trout, potatoes, lemon', { exact: true })).toBeVisible()
  await expect(dishDetail.getByText('Fish', { exact: true })).toBeVisible()
})
