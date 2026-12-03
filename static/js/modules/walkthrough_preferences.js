import { getCsrfToken } from "./utils.js";

function preferenceKey(element) {
  const account = element.dataset.walkthroughAccount;
  return `campus_placement_walkthrough_dismissed:${account ? `user:${account}` : "guest"}`;
}

export function readWalkthroughPreference(element) {
  try {
    const value = localStorage.getItem(preferenceKey(element));
    return value === null ? null : value === "true";
  } catch {
    return null;
  }
}

export async function saveWalkthroughPreference(element, dismissed) {
  const endpoint = dismissed ? "/api/walkthrough/dismiss" : "/api/walkthrough/reset";
  const response = await fetch(endpoint, {
    method: "POST",
    headers: { "X-CSRFToken": getCsrfToken() },
  });
  if (!response.ok || (await response.json()).dismissed !== dismissed) {
    throw new Error("Walkthrough preference was not saved");
  }
  try {
    localStorage.setItem(preferenceKey(element), String(dismissed));
  } catch {
    // The server session still preserves the preference when storage is unavailable.
  }
}

const resetButton = document.getElementById("btnResetWalkthroughSettings");
const resetStatus = document.getElementById("walkthroughSettingsStatus");

resetButton?.addEventListener("click", async () => {
  resetButton.disabled = true;
  resetStatus.textContent = "";
  try {
    await saveWalkthroughPreference(resetButton, false);
    resetStatus.textContent = "Walkthrough reset. The welcome banner will show on the home page.";
  } catch {
    resetStatus.textContent = "Could not reset the walkthrough. Please try again.";
  } finally {
    resetButton.disabled = false;
  }
});
