import { expect } from '@playwright/test'

// password of every account of the sample data, server/migrations/002_seed_data.sql
const PASSWORD = 'Password123!'

export async function signIn(page, email, password = PASSWORD) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
}

// date in the YYYY-MM-DD format, counted like the sample data does (SQLite date('now', '+7 days'))
export function daysFromToday(days) {
  return new Date(Date.now() + days * 24 * 60 * 60 * 1000).toISOString().slice(0, 10)
}

// the date and time pickers of antd take what you type once you press Enter
export async function typeInPicker(page, label, value) {
  const field = page.getByRole('textbox', { name: label })
  await field.click()
  await field.press('Control+A')
  await field.pressSequentially(value)
  await field.press('Enter')
}

// a Select of antd: open it, then click the option with that text in its menu, the only one open,
// as a closed menu keeps its options and a chosen option is also the title of its field
export async function choose(page, label, option) {
  const menu = page.locator('.ant-select-dropdown:visible')
  const field = page.locator('.ant-select', { has: page.getByLabel(label) })
  // a new date reloads the options, and a click that falls while they change is lost: then the menu is still open
  // or the field is empty again, so we choose once more
  await expect(async () => {
    if (await menu.count() === 0) await page.getByLabel(label).click()
    await menu.getByTitle(option).click({ timeout: 2000 })
    // closed before the next menu opens, which can list the same option
    await expect(menu).toHaveCount(0, { timeout: 1000 })
    await expect(field.getByTitle(option)).toBeVisible({ timeout: 1000 })
  }).toPass({ timeout: 10000 })
}

export async function bookTable(page, { date, time, guests }) {
  await page.goto('/customer/book-table')
  await typeInPicker(page, 'Date', date)
  await choose(page, 'Service time', time)
  await page.getByRole('spinbutton', { name: 'Number of guests' }).fill(String(guests))
  await page.getByRole('button', { name: 'Confirm booking' }).click()
}
