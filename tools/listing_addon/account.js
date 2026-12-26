// Finds the signed-in account in the page's own status bar (as on 2026-12-26), so that the reader's own listings are left out.
const look = () => {
  const link = document.querySelector('#statusBar .loggedInStatus .profile-link a[href*="/view-profile/"]');
  if (!link) return false;
  browser.runtime.sendMessage({ account: decodeURIComponent(link.pathname.split("/view-profile/")[1].split("/")[0]) });
  return true;
};
if (!look()) {
  const timer = setInterval(() => look() && clearInterval(timer), 500);
  setTimeout(() => clearInterval(timer), 30000);
}
