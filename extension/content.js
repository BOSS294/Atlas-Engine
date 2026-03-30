(() => {
  if (typeof chrome === "undefined" || !chrome.runtime || !chrome.runtime.onMessage) {
    return;
  }

  const PHONE_RE = /(?:(?:\+?\d{1,3}[\s\-()]*)?(?:\d[\s\-()]*){7,}\d)/g;
  const EMAIL_RE = /[\w\.-]+@[\w\.-]+\.\w+/g;

  function pickText(el) {
    return (el?.innerText || el?.textContent || "").trim();
  }

  function allLinks() {
    return [...document.querySelectorAll("a[href]")]
      .map(a => a.href || "")
      .filter(Boolean);
  }

  function hasSignal() {
    const title = (document.title || "").toLowerCase();
    const text = (document.body?.innerText || "").toLowerCase();
    const h1 = document.querySelector("h1");
    const address = document.querySelector("address");
    const tel = document.querySelector('a[href^="tel:"]');
    const mail = document.querySelector('a[href^="mailto:"]');

    const signals = [];
    if (h1) signals.push("h1");
    if (address) signals.push("address");
    if (tel) signals.push("phone-link");
    if (mail) signals.push("email-link");

    if (title.includes("contact") || title.includes("business") || title.includes("services")) signals.push("title-keyword");
    if (text.includes("contact us") || text.includes("our services") || text.includes("call us")) signals.push("body-keyword");

    const links = allLinks();
    if (links.some(x => x.includes("instagram.com"))) signals.push("instagram");
    if (links.some(x => x.includes("facebook.com"))) signals.push("facebook");
    if (links.some(x => x.includes("linkedin.com"))) signals.push("linkedin");

    const bodyPhones = (text.match(PHONE_RE) || []).length;
    const bodyEmails = (text.match(EMAIL_RE) || []).length;

    if (bodyPhones) signals.push("phone-text");
    if (bodyEmails) signals.push("email-text");

    const scrapable = signals.length >= 2;

    return {
      scrapable,
      signals,
      page_title: document.title || "",
      page_url: location.href
    };
  }

  function showToast(message, ok = true) {
    if (document.getElementById("atlas-toast")) return;
    const box = document.createElement("div");
    box.id = "atlas-toast";
    box.textContent = message;
    box.style.cssText = `
      position: fixed;
      right: 16px;
      bottom: 16px;
      z-index: 2147483647;
      background: ${ok ? "#102a43" : "#3f1d1d"};
      color: white;
      border: 1px solid ${ok ? "#38bdf8" : "#ef4444"};
      padding: 12px 14px;
      border-radius: 12px;
      font-family: Segoe UI, Arial, sans-serif;
      font-size: 13px;
      box-shadow: 0 12px 30px rgba(0,0,0,.35);
      max-width: 320px;
    `;
    document.body.appendChild(box);
    setTimeout(() => {
      try { box.remove(); } catch (e) {}
    }, 4500);
  }

  function sendSignal(payload) {
    chrome.runtime.sendMessage({ action: "atlas_page_signal", payload }, () => {});
  }

  const payload = hasSignal();
  sendSignal(payload);

  if (payload.scrapable) {
    showToast("Atlas: this page looks scrapable and has business signals.", true);
  }
})();