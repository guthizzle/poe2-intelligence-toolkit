// Finds the account name in the page's own header, so that the reader's own listings are left out. Links inside results are sellers.
const look = () => {
  const link = [...document.querySelectorAll('a[href*="/account/view-profile/"]')].find((a) => !a.closest(".resultset, .results, .row"));
  if (!link) return false;
  browser.runtime.sendMessage({ account: decodeURIComponent(link.pathname.split("/view-profile/")[1].split("/")[0]) });
  return true;
};
if (!look()) {
  const timer = setInterval(() => look() && clearInterval(timer), 500);
  setTimeout(() => clearInterval(timer), 30000);
}
