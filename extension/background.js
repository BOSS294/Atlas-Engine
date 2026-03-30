let lastState = {
  bridge_ok: false,
  scrapable: false,
  page_title: "",
  page_url: "",
  reasons: []
};

async function pingBridge(payload) {
  try {
    await fetch("http://127.0.0.1:8765/page-signal", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    lastState.bridge_ok = true;
  } catch (e) {
    lastState.bridge_ok = false;
  }
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.action.setBadgeText({ text: "" });
});

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg?.action === "atlas_page_signal") {
    lastState = {
      ...lastState,
      ...msg.payload,
      bridge_ok: lastState.bridge_ok
    };

    chrome.action.setBadgeText({ text: msg.payload.scrapable ? "YES" : "NO" });
    chrome.action.setBadgeBackgroundColor({
      color: msg.payload.scrapable ? "#10b981" : "#64748b"
    });

    pingBridge(msg.payload).then(() => {
      chrome.storage.local.set({ atlas_last_state: lastState });
    });

    sendResponse({ ok: true });
    return true;
  }

  if (msg?.action === "atlas_get_status") {
    chrome.storage.local.get(["atlas_last_state"], (res) => {
      sendResponse(res.atlas_last_state || lastState);
    });
    return true;
  }
});