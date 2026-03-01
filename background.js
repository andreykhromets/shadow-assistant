// Focus Tracker Tab Monitor - Background Service Worker
// Sends tab changes to localhost:7789/tab

const SERVER_URL = 'http://localhost:7789/tab';

// Send tab data to focus tracker server
async function sendTabData(tab) {
  const data = {
    timestamp: new Date().toISOString(),
    url: tab.url || '',
    title: tab.title || ''
  };

  // Skip chrome:// and other internal URLs
  if (!data.url || data.url.startsWith('chrome://') || data.url.startsWith('chrome-extension://')) {
    return;
  }

  try {
    const response = await fetch(SERVER_URL, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(data)
    });
    
    if (response.ok) {
      console.log('[Focus Tracker] Tab sent:', data.title);
    } else {
      console.warn('[Focus Tracker] Server responded with:', response.status);
    }
  } catch (error) {
    // Server may not be running - silent fail
    console.log('[Focus Tracker] Server not available:', error.message);
  }
}

// Handle tab activation (switching tabs)
chrome.tabs.onActivated.addListener(async (activeInfo) => {
  try {
    const tab = await chrome.tabs.get(activeInfo.tabId);
    sendTabData(tab);
  } catch (error) {
    console.error('[Focus Tracker] Error getting activated tab:', error);
  }
});

// Handle tab updates (URL changes in current tab)
chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.url || changeInfo.title) {
    sendTabData(tab);
  }
});

// Log when extension loads
console.log('[Focus Tracker] Extension loaded');
