import { expect, test } from "@playwright/test";

test("salesman mobile login and order capture flow", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/login");

  await page.fill('input[name="username"]', "salesman_a");
  await page.fill('input[name="password"]', "sales123");
  await page.click('button[type="submit"]');

  await expect(page).toHaveURL(/\/salesman\/new-order/);

  // Pick Retailer A
  await page.getByRole("button", { name: /Retailer A/i }).click();

  // Increase Murukku 200 g quantity via stepper / +50 quick buttons (3 x 50 = 150)
  const plus50 = page.getByRole("button", { name: "+50" }).first();
  await plus50.click();
  await plus50.click();
  await plus50.click();

  await expect(page.getByText("₹7500.00")).toBeVisible();

  await page.getByRole("button", { name: "Submit Order" }).click();
  await expect(page).toHaveURL(/\/salesman\/orders/);
  await expect(page.getByText("Retailer A").first()).toBeVisible();
});
