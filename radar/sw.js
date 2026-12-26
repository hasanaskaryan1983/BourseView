/* رادار بازار — سرویس‌ورکر حداقلی.
   هیچ صفحه‌ای را کش نمی‌کند تا نسخهٔ تازه همیشه از سرور محلی بیاید.
   فقط اگر سرور خاموش بود، برای باز کردن اپ یک صفحهٔ راهنما نشان می‌دهد. */
const OFFLINE_HTML = `<!doctype html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#070c15"><title>رادار بازار — سرور خاموش است</title>
<style>
html,body{margin:0;min-height:100%;background:#070c15;color:#eef4fc;font-family:Tahoma,system-ui,sans-serif}
body{display:flex;align-items:center;justify-content:center;padding:24px;box-sizing:border-box}
.box{max-width:360px;width:100%;background:#101b2e;border:1px solid rgba(126,156,198,.25);border-radius:18px;padding:22px;text-align:center;line-height:1.9}
h1{font-size:18px;margin:0 0 8px}p{font-size:13px;color:#93a4bd;margin:8px 0}
code{display:block;direction:ltr;background:#081020;border:1px solid rgba(126,156,198,.2);border-radius:10px;padding:10px;margin:12px 0 4px;font-size:12px;color:#9ff5e8}
button{margin-top:14px;background:#30d5bf;color:#04121a;border:0;border-radius:999px;padding:10px 22px;font-size:14px;font-weight:bold;font-family:inherit}
</style></head>
<body><div class="box">
<h1>رادار بازار</h1>
<p>سرور روی گوشی در حال اجرا نیست. در Termux این دستور را اجرا کنید:</p>
<code>cd ~/BourseView/radar &amp;&amp; python3 server.py</code>
<p>بعد دوباره تلاش کنید.</p>
<button onclick="location.reload()">تلاش دوباره</button>
</div></body></html>`;

self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // درخواست‌های API را دست نمی‌زنیم؛ خطا را خود صفحه مدیریت می‌کند.
  if (url.pathname.startsWith("/api/")) return;
  event.respondWith(
    fetch(req).catch(() => {
      if (req.mode === "navigate") {
        return new Response(OFFLINE_HTML, {
          status: 503,
          headers: {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"}
        });
      }
      return new Response("", {status: 503});
    })
  );
});
