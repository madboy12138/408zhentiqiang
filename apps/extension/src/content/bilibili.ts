// B 站观看事件探针
// 页面注入后：定位 <video> 元素，按间隔采集 currentTime/duration，经 chrome.runtime 转发到 background

const SAMPLE_INTERVAL_MS = 5_000;

function findVideo(): HTMLVideoElement | null {
  return document.querySelector("video");
}

function extractLectureId(): string {
  const url = new URL(location.href);
  const bvMatch = url.pathname.match(/\/video\/(BV[\w]+)/);
  if (bvMatch) {
    const pParam = url.searchParams.get("p") ?? "1";
    return `${bvMatch[1]}_p${pParam}`;
  }
  return location.pathname;
}

function sampleAndReport() {
  const video = findVideo();
  if (!video || video.paused) return;
  const payload = {
    lecture_id: extractLectureId(),
    url: location.href,
    position_s: Math.floor(video.currentTime),
    duration_s: Math.floor(video.duration || 0),
    timestamp: new Date().toISOString(),
  };
  chrome.runtime.sendMessage({ type: "watch_event", payload }).catch(() => {});
}

setInterval(sampleAndReport, SAMPLE_INTERVAL_MS);
