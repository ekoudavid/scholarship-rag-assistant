/*
 * Scholarship FAQ Assistant - embeddable chat widget
 * Add to any page with ONE line:
 *   <script src="https://YOUR-BACKEND/widget.js" data-api="https://YOUR-BACKEND" defer></script>
 * Optional attributes: data-title, data-subtitle, data-email, data-color, data-accent
 */
(function () {
  if (window.__schChatLoaded) return;
  window.__schChatLoaded = true;

  var me = document.currentScript || document.querySelector('script[src*="widget.js"]');
  var API = ((me && me.getAttribute('data-api')) || '').replace(/\/$/, '') ||
            (me ? new URL(me.src).origin : location.origin);
  var TITLE = (me && me.getAttribute('data-title')) || 'Scholarship Assistant';
  var MAIN = (me && me.getAttribute('data-color')) || '#1e3a5f';
  var ACCENT = (me && me.getAttribute('data-accent')) || '#f4a63a';
  var SUBTITLE = (me && me.getAttribute('data-subtitle')) || 'Scholarships 2027';
  var EMAIL = (me && me.getAttribute('data-email')) || 'help@example.org';
  var SAND = '#eef2f7';

  var WELCOME = "Hi! I can answer questions about the 2027 scholarships – who can apply, what's covered, required grades and deadlines. What would you like to know?";
  var STARTERS = ['Who can apply?', 'What does the scholarship cover?', 'What grades do I need?',
                  'Is there an application fee?', "I'm a refugee – can I apply?"];

  var host = document.createElement('div');
  host.id = 'scholarship-chat-widget';
  document.body.appendChild(host);
  var root = host.attachShadow({ mode: 'open' });

  root.innerHTML =
    '<style>' +
    ':host{all:initial}' +
    '*{box-sizing:border-box;font-family:Geist,system-ui,-apple-system,"Segoe UI",sans-serif}' +
    '.fab{position:fixed;right:20px;bottom:20px;width:60px;height:60px;border-radius:50%;border:0;background:' + ACCENT + ';color:#000;cursor:pointer;box-shadow:0 8px 24px rgba(0,0,0,.25);display:grid;place-items:center;z-index:2147483000}' +
    '.fab:focus-visible,button:focus-visible,input:focus-visible{outline:3px solid ' + MAIN + ';outline-offset:2px}' +
    '.panel{position:fixed;right:20px;bottom:92px;width:370px;max-width:calc(100vw - 24px);height:560px;max-height:calc(100vh - 120px);background:#fff;color:#000;border-radius:16px;box-shadow:0 18px 48px rgba(0,0,0,.28);display:none;flex-direction:column;overflow:hidden;z-index:2147483000}' +
    '.panel.open{display:flex}' +
    '@media(max-width:480px){.panel{right:0;bottom:0;width:100vw;max-width:100vw;height:100%;max-height:100%;border-radius:0}.fab.hide{display:none}}' +
    '.head{background:' + MAIN + ';color:#fff;padding:14px 16px;display:flex;align-items:center;gap:10px}' +
    '.head b{font-size:16px;display:block}.head small{font-size:12px;opacity:.85}' +
    '.x{margin-left:auto;background:none;border:0;color:#fff;font-size:24px;cursor:pointer;width:40px;height:40px}' +
    '.log{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:10px;font-size:15px;line-height:1.5}' +
    '.m{max-width:85%;padding:9px 13px;border-radius:14px;overflow-wrap:anywhere}' +
    '.m p{margin:0 0 6px}.m p:last-child{margin:0}.m ul{margin:4px 0;padding-left:18px}' +
    '.b{background:' + SAND + ';align-self:flex-start;border-top-left-radius:4px}' +
    '.u{background:' + MAIN + ';color:#fff;align-self:flex-end;border-top-right-radius:4px}' +
    '.err{background:#fdecea}' +
    '.chips{display:flex;flex-wrap:wrap;gap:6px;padding:0 14px 10px}' +
    '.chips button{font-size:13px;border:1px solid #d6dee8;background:#fff;border-radius:99px;padding:7px 12px;cursor:pointer;color:#000}' +
    '.chips button:hover{border-color:' + MAIN + '}' +
    '.note{font-size:11.5px;color:#4a5a6e;padding:0 14px 8px}' +
    'form{display:flex;gap:8px;padding:10px;border-top:1px solid #d6dee8}' +
    'input{flex:1;font-size:16px;padding:11px 12px;border:1px solid #d6dee8;border-radius:10px;color:#000;background:#fff}' +
    '.send{background:' + ACCENT + ';color:#000;border:0;border-radius:10px;padding:0 16px;font-weight:700;cursor:pointer;min-height:44px}' +
    '.send:disabled{opacity:.5}' +
    '.dots span{display:inline-block;width:6px;height:6px;border-radius:50%;background:#4a5a6e;margin-right:4px;animation:d 1s infinite}' +
    '.dots span:nth-child(2){animation-delay:.15s}.dots span:nth-child(3){animation-delay:.3s}' +
    '@keyframes d{0%,100%{opacity:.3}50%{opacity:1}}' +
    '@media(prefers-reduced-motion:reduce){.dots span{animation:none}}' +
    '</style>' +
    '<div class="panel" role="dialog" aria-label="' + TITLE + '">' +
      '<div class="head"><div><b>' + TITLE + '</b><small>' + SUBTITLE + '</small></div>' +
      '<button class="x" aria-label="Close chat">×</button></div>' +
      '<div class="log" aria-live="polite"></div>' +
      '<div class="chips"></div>' +
      '<div class="note">Please don’t share personal details (grades, ID or refugee card numbers) in this chat.</div>' +
      '<form><input aria-label="Your question" placeholder="Ask about the scholarships…" maxlength="1000" autocomplete="off">' +
      '<button class="send" type="submit">Send</button></form>' +
    '</div>' +
    '<button class="fab" aria-label="Open scholarship assistant">' +
      '<svg width="28" height="28" viewBox="0 0 24 24" aria-hidden="true"><path fill="#000" d="M4 4h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-5 4v-4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Zm3 6.5h2v2H7v-2Zm4 0h2v2h-2v-2Zm4 0h2v2h-2v-2Z"/></svg>' +
    '</button>';

  var $ = function (s) { return root.querySelector(s); };
  var panel = $('.panel'), fab = $('.fab'), log = $('.log'), chips = $('.chips'),
      form = $('form'), input = $('input'), sendBtn = $('.send');
  var history = [], busy = false, started = false;

  function esc(s) {
    return s.replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function fmt(t) {
    var lines = esc(t).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').split('\n'), out = '', inList = false;
    lines.forEach(function (l) {
      var m = l.match(/^\s*[-*•]\s+(.*)/);
      if (m) { if (!inList) { out += '<ul>'; inList = true; } out += '<li>' + m[1] + '</li>'; }
      else { if (inList) { out += '</ul>'; inList = false; } if (l.trim()) out += '<p>' + l + '</p>'; }
    });
    return out + (inList ? '</ul>' : '');
  }
  function add(role, text, extra) {
    var d = document.createElement('div');
    d.className = 'm ' + (role === 'user' ? 'u' : 'b') + (extra ? ' ' + extra : '');
    if (role === 'user') d.textContent = text; else d.innerHTML = fmt(text);
    log.appendChild(d); log.scrollTop = log.scrollHeight;
    return d;
  }
  function showChips() {
    chips.innerHTML = STARTERS.map(function (s, i) {
      return '<button type="button" data-i="' + i + '">' + esc(s) + '</button>';
    }).join('');
  }

  function toggle(open) {
    panel.classList.toggle('open', open);
    fab.classList.toggle('hide', open);
    fab.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (open && !started) { started = true; add('assistant', WELCOME); showChips(); }
    if (open) setTimeout(function () { input.focus(); }, 50);
  }

  function ask(text) {
    text = (text || '').trim();
    if (!text || busy) return;
    chips.innerHTML = '';
    add('user', text);
    history.push({ role: 'user', content: text });
    busy = true; sendBtn.disabled = true;
    var bubble = add('assistant', '');
    bubble.innerHTML = '<span class="dots"><span></span><span></span><span></span></span>';
    fetch(API + '/chat', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ messages: history.slice(-12) })
    }).then(function (r) {
      return r.json().then(function (j) { return { ok: r.ok, j: j }; });
    }).then(function (res) {
      if (!res.ok) throw new Error((res.j && res.j.detail) || 'error');
      bubble.innerHTML = fmt(res.j.reply);
      history.push({ role: 'assistant', content: res.j.reply });
    }).catch(function (e) {
      history.pop();
      bubble.classList.add('err');
      var msg = (e && e.message && e.message !== 'error' && e.message.indexOf('Failed to fetch') < 0)
        ? e.message : 'Sorry, I can’t connect right now. Please try again, or email ' + EMAIL + '.';
      bubble.innerHTML = fmt(msg);
    }).then(function () {
      busy = false; sendBtn.disabled = false; log.scrollTop = log.scrollHeight; input.focus();
    });
  }

  fab.addEventListener('click', function () { toggle(true); });
  $('.x').addEventListener('click', function () { toggle(false); fab.focus(); });
  root.addEventListener('keydown', function (e) { if (e.key === 'Escape') toggle(false); });
  form.addEventListener('submit', function (e) { e.preventDefault(); var t = input.value; input.value = ''; ask(t); });
  chips.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (b) ask(STARTERS[+b.getAttribute('data-i')]);
  });
})();
