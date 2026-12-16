// Pairs the session browser with the running API. PAIR_CODE = the 6 digits the server window shows
// (valid 10 minutes). Without a code it only reports whether the profile is already paired.
export default async ({ page, BASE, log, shot }) => {
  await page.goto(BASE + '/');
  const code = page.getByLabel('Pairing code');
  if (!(await code.isVisible({ timeout: 8000 }).catch(() => false))) {
    log('PAIRED: already paired');
    return;
  }
  if (!process.env.PAIR_CODE)
    throw new Error('NOT PAIRED: ask the user for the pairing code, then run with PAIR_CODE');
  await code.fill(process.env.PAIR_CODE.replace(/\D/g, ''));
  await page.getByLabel('Device name').fill('sim-session');
  await page.locator('form button[type="submit"]').click();
  await page.waitForTimeout(4000);
  await shot('pair');
  if (await code.isVisible().catch(() => false))
    throw new Error('pairing refused (code expired? ask for the newest one)');
  log('PAIRED');
};
