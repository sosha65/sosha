/* ==========================================================================
   main.js　設定與互動
   想換配色、厚度或開場時間，改下面的 CONFIG 就好。
   ========================================================================== */
const CONFIG = {
  // 一開始的時間：'now' 依訪客當地時間；也可以固定，例如 '09:30'
  startAt: 'now',

  // 招牌字的厚度，以字高為 1。0.12 較薄，0.3 很厚
  depth: 0.2,

  // 太陽角度。緯度：台北 25、台中 24.1、高雄 22.6
  // 季節：冬至 -23.4、春分與秋分 0。夏天正午的太陽幾乎貼著南牆，影子會太長，建議用負值
  latitude: 25,
  season: -20,

  // 入夜後，字背透出來的燈色
  glow: '#ffecd2',

  // 一天的配色。at 是幾點，wall 是牆，shade 是影子，中間的時刻會自動混色。
  // night: true 代表已經開燈，文字會換成淺色。
  sky: [
    { at: 5.0,     wall: '#251e3d', shade: '#1b162e', night: true },
    { at: 6.0,     wall: '#352c58', shade: '#2a2347', night: true },
    { at: 6.0833,  wall: '#cfc5de', shade: '#a99fca' },
    { at: 6.75,    wall: '#efdbd6', shade: '#b9b0d5' },
    { at: 7.5,     wall: '#f7eee4', shade: '#b6bde2' },
    { at: 9.0,     wall: '#f5f3ef', shade: '#b3c1e9' },
    { at: 12.0,    wall: '#f3f3f2', shade: '#b9c7ee' },
    { at: 15.0,    wall: '#f6f0e5', shade: '#b4bde7' },
    { at: 16.25,   wall: '#f6e0c4', shade: '#b0a9d8' },
    { at: 17.0833, wall: '#f0c3a2', shade: '#a792c6' },
    { at: 17.5,    wall: '#d3b4cc', shade: '#9f8aba' },
    { at: 17.5833, wall: '#453a6b', shade: '#372e58', night: true },
    { at: 18.25,   wall: '#2e2650', shade: '#241d40', night: true },
    { at: 20.0,    wall: '#251e3d', shade: '#1b162e', night: true },
  ],
};

/* ---------- 把分鐘數念成中文：860 → 下午兩點二十分 ---------- */
function sayTime(minutes) {
  const digits = ['', '一', '二', '三', '四', '五', '六', '七', '八', '九'];
  const word = n => (n < 10 ? digits[n] : (n < 20 ? '' : digits[Math.floor(n / 10)]) + '十' + digits[n % 10]);
  const h = Math.floor(minutes / 60) % 24, m = minutes % 60, h12 = h % 12 || 12;
  const part = h < 5 ? '凌晨' : h < 7 ? '清晨' : h < 12 ? '上午' : h < 13 ? '中午' : h < 17 ? '下午' : h < 19 ? '傍晚' : '晚上';
  const tail = m === 0 ? '' : m === 30 ? '半' : (m < 10 ? '零' : '') + word(m) + '分';
  return `${part}${h12 === 2 ? '兩' : word(h12)}點${tail}`;
}

/* ---------- 首屏的光影與時間軸 ---------- */
(() => {
  const light = createLight({
    canvas: document.querySelector('.wall'),
    sign: document.querySelector('.sign'),
    config: CONFIG,
  });
  const dial = document.querySelector('.dial');
  const slider = dial.querySelector('.sun');
  const clock = dial.querySelector('.clock');
  const hint = dial.querySelector('.hint');
  const back = dial.querySelector('.now');
  const min = +slider.min, max = +slider.max;
  let live = true;

  const nowMinutes = () => { const d = new Date(); return d.getHours() * 60 + d.getMinutes(); };
  const [fixedHour, fixedMinute] = CONFIG.startAt === 'now' ? [] : CONFIG.startAt.split(':').map(Number);
  const startMinutes = () => (CONFIG.startAt === 'now' ? nowMinutes() : fixedHour * 60 + fixedMinute);
  // 時間軸只畫清晨五點到晚上八點，其餘都算夜裡
  const toHour = m => Math.min(max, Math.max(min, Math.round(m / 5) * 5)) / 60;

  function show(minutes) {
    const text = sayTime(minutes);
    slider.value = minutes < min ? max : minutes;
    slider.setAttribute('aria-valuetext', text);
    clock.textContent = (live && CONFIG.startAt === 'now' ? '現在，' : '') + text;
    hint.hidden = !live; back.hidden = live;
  }

  slider.addEventListener('input', () => {
    live = false;
    const m = +slider.value;
    show(m); light.setTime(m / 60);
  });
  back.addEventListener('click', () => {
    live = true;
    const m = startMinutes();
    show(m); light.setTime(toHour(m)); slider.focus();
  });
  setInterval(() => { if (live && CONFIG.startAt === 'now') { const m = nowMinutes(); show(m); light.setTime(toHour(m)); } }, 20000);

  // 日出、正午、日落標在時間軸上真正的位置（扣掉太陽圓鈕的寬度）
  const sun = light.sunTimes(), at = { rise: sun.rise, noon: 12, set: sun.set };
  for (const el of dial.querySelectorAll('[data-tick]')) {
    const f = (at[el.dataset.tick] * 60 - min) / (max - min);
    el.style.left = `calc(13px + ${f.toFixed(4)} * (100% - 26px))`;
  }

  dial.hidden = false;
  const m = startMinutes(), hour = toHour(m);
  show(m);
  light.setTime(hour, true);
  light.start().then(lit => {
    if (!lit) { document.documentElement.classList.add('no-light'); return; }
    // 開場：太陽從日出（或傍晚）走到現在
    light.sweepTo(hour, hour > sun.rise && hour < 17.5 ? sun.rise + 0.15 : 16);
  });
})();

/* ---------- 聯絡表單：檢查必填，再用訪客的郵件程式寄出 ---------- */
(() => {
  const form = document.querySelector('.form');
  if (!form) return;
  const status = form.querySelector('.status');

  function check(input) {
    const ok = input.value.trim() !== '';
    let note = input.parentElement.querySelector('.error');
    if (ok) { note?.remove(); input.removeAttribute('aria-invalid'); input.removeAttribute('aria-describedby'); return true; }
    if (!note) {
      note = document.createElement('span');
      note.className = 'error'; note.id = `${input.id}-error`; note.textContent = input.dataset.error;
      input.after(note);
    }
    input.setAttribute('aria-invalid', 'true'); input.setAttribute('aria-describedby', note.id);
    return false;
  }
  const required = [...form.querySelectorAll('[required]')];
  for (const input of required) input.addEventListener('input', () => { if (input.hasAttribute('aria-invalid')) check(input); });

  form.addEventListener('submit', e => {
    e.preventDefault();
    const missing = required.filter(input => !check(input));
    if (missing.length) { status.textContent = ''; missing[0].focus(); return; }
    const data = new FormData(form), email = form.dataset.email;
    const body = [
      `稱呼：${data.get('name')}`,
      `聯絡方式：${data.get('reach')}`,
      `房子在哪裡：${data.get('place') || '還沒填'}`,
      `客廳窗戶朝：${data.get('facing') || '還沒選'}`,
      '', data.get('more') || '',
    ].join('\n');
    location.href = `mailto:${email}?subject=${encodeURIComponent('約一個晴天')}&body=${encodeURIComponent(body)}`;
    status.textContent = `信已經寫好，請在郵件程式裡按下寄出。如果郵件程式沒有打開，請直接寫信到 ${email}。`;
  });
})();

/* ---------- 頁尾年份 ---------- */
document.getElementById('year').textContent = new Date().getFullYear();
