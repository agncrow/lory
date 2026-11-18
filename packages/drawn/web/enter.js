// Lory's drawn page, the way in: a served Crow app that offers its pages
// drawn (`/_drawn<path>`) carries this script on every HTML page. Where the
// browser can open an immersive session (a headset's), it shows one button,
// "View in VR", that leads to this page drawn: the same path and query
// under `/_drawn`, where Enter VR starts the session. On a browser with no
// headset it shows nothing, and the page is as it was. A page can place
// the button itself: an element with `data-drawn-enter` is used instead of
// the floating one.
(() => {
  if (!navigator.xr || !navigator.xr.isSessionSupported) return;
  if (location.pathname.startsWith('/_drawn')) return;
  const there = () => '/_drawn' + location.pathname + location.search;
  navigator.xr.isSessionSupported('immersive-vr').then((can) => {
    if (!can) return;
    let a = document.querySelector('[data-drawn-enter]');
    if (!a) {
      a = document.createElement('a');
      a.id = 'drawn-enter';
      a.textContent = 'View in VR';
      a.setAttribute('aria-label', 'View this page in VR');
      a.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:2147483640;padding:12px 18px;border-radius:12px;' +
        'font:600 15px system-ui,sans-serif;background:#f6f7f9;color:#0f1317;text-decoration:none;' +
        'box-shadow:0 4px 18px rgba(0,0,0,.35);min-height:24px';
      document.body.appendChild(a);
    }
    a.href = there();
    // (the page's address moves without a load: read it at the press)
    a.addEventListener('click', () => { a.href = there(); });
  }).catch(() => {});
})();
