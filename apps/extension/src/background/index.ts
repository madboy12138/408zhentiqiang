// kaoyanAgent extension background service worker
// 负责：token 管理、B 站观看事件批量上报到 apps/agent

const AGENT_API_BASE = "http://localhost:8100";
const FLUSH_INTERVAL_MS = 5_000;

interface WatchEvent {
  lecture_id: string;
  url: string;
  position_s: number;
  duration_s: number;
  timestamp: string;
}

const eventBuffer: WatchEvent[] = [];

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.type === "watch_event") {
    eventBuffer.push(msg.payload as WatchEvent);
    sendResponse({ ok: true });
  }
  return true;
});

async function flushEvents() {
  if (eventBuffer.length === 0) return;
  const batch = eventBuffer.splice(0, eventBuffer.length);
  const { access_token } = await chrome.storage.local.get("access_token");
  if (!access_token) return;
  try {
    await fetch(`${AGENT_API_BASE}/api/v1/events/watch`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${access_token}`,
      },
      body: JSON.stringify({ events: batch }),
    });
  } catch {
    eventBuffer.unshift(...batch);
  }
}

setInterval(flushEvents, FLUSH_INTERVAL_MS);
