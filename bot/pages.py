"""HTML for the payment pages the bot serves: the invoice (name, phone,
agreement, timer), the page EdfaPay sends the customer back to, and the
terms / refund policy. Everything the customer typed is escaped."""
from __future__ import annotations

import hashlib
import html
import re
from datetime import datetime
from decimal import Decimal

from .money import CENT

# Change it whenever the wording of a policy changes; each invoice keeps the
# version its customer agreed to.
POLICY_VERSION = "2026-11-29.2"
POLICY_UPDATED = "29 نوفمبر 2026"
PRIVACY_UPDATED = "20 ديسمبر 2026"

_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_NAME_RE = re.compile(r"^[^\W\d_]+(?:[ '\-.][^\W\d_]+)*$")


def esc(value) -> str:
    return html.escape(str(value), quote=True)


# The payment pages' only script (served at /s/pay.js): no script is written into a page,
# so their Content-Security-Policy allows scripts from this site alone.
PAY_JS = """(function () {
  // Confetti (as Magic UI's, drawn here without a library): a short burst of copper and gold from the
  // tick when a top-up lands. Not with reduced motion.
  var confetti = function () {
    if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    var c = document.createElement("canvas"), x = c.getContext && c.getContext("2d");
    if (!x || !window.requestAnimationFrame) return;
    var k = Math.min(window.devicePixelRatio || 1, 2), W = innerWidth, H = innerHeight;
    c.width = W * k; c.height = H * k; c.className = "confetti"; c.setAttribute("aria-hidden", "true");
    document.body.appendChild(c); x.scale(k, k);
    var from = document.querySelector(".big:not([hidden])"), r = from ? from.getBoundingClientRect() : null;
    var ox = r ? r.left + r.width / 2 : W / 2, oy = r ? r.top + r.height / 2 : H / 3;
    var colors = ["#E2965F", "#F0A53A", "#FFE2B8", "#6CCB8F", "#F5ECE1", "#C9743F"], bits = [];
    for (var i = 0; i < 120; i++) {
      var a = -Math.PI / 2 + (Math.random() - 0.5) * 2.4, v = 5 + Math.random() * 8;
      bits.push({ x: ox, y: oy, vx: Math.cos(a) * v, vy: Math.sin(a) * v, r: Math.random() * 6.3, vr: (Math.random() - 0.5) * 0.4,
        w: 5 + Math.random() * 6, h: 3 + Math.random() * 4, c: colors[i % colors.length] });
    }
    var t0 = null;
    var frame = function (t) {
      if (t0 === null) t0 = t;
      var age = (t - t0) / 1000;
      x.clearRect(0, 0, W, H);
      x.globalAlpha = Math.max(0, 1 - Math.max(0, age - 1.4) / 0.8);
      bits.forEach(function (b) {
        b.vy += 0.28; b.vx *= 0.985; b.vy *= 0.985; b.x += b.vx; b.y += b.vy; b.r += b.vr;
        x.save(); x.translate(b.x, b.y); x.rotate(b.r); x.fillStyle = b.c;
        x.fillRect(-b.w / 2, -b.h / 2, b.w, b.h * Math.abs(Math.cos(b.r * 2))); x.restore();
      });
      if (age < 2.2) requestAnimationFrame(frame); else c.remove();
    };
    requestAnimationFrame(frame);
  };
  if (document.querySelector("[data-confetti]")) setTimeout(confetti, 250);

  // the invoice: the time left, and one tap on «إتمام الدفع»
  var box = document.getElementById("timer"), go = document.getElementById("go"), f = document.getElementById("f");
  var goText = document.getElementById("go-t") || go;
  if (box && go && f) {
    var left = parseInt(box.getAttribute("data-left"), 10) || 0, el = document.getElementById("left");
    var tick = function () {
      if (left <= 0) {
        el.textContent = "00:00"; box.className = "timer over";
        var lab = box.querySelector("b"); if (lab) lab.textContent = "انتهت المدة";
        go.disabled = true; goText.textContent = "انتهت صلاحية الفاتورة"; return;
      }
      var m = Math.floor(left / 60), s = left % 60;
      el.textContent = (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s; left--;
      setTimeout(tick, 1000);
    };
    tick();
    f.addEventListener("submit", function () { go.disabled = true; goText.textContent = "جاري التحويل لصفحة الدفع..."; });
  }
  // back from paying: ask every 3 s until the payment is confirmed
  var m = document.getElementById("m"), t = document.getElementById("t"), sp = document.getElementById("spin");
  var ok = document.getElementById("ok");
  var url = m && m.getAttribute("data-state");
  if (url && t && sp) {
    var n = 0;
    var check = function () {
      n++;
      fetch(url, { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (d) {
        if (d.status === "paid") {
          sp.style.display = "none"; if (ok) ok.hidden = false; t.textContent = "تم شحن محفظتك"; confetti();
          m.textContent = "انضاف " + d.amount + " ر.س لرصيدك، ووصلك إشعار في البوت"; return;
        }
        if (n < 40) setTimeout(check, 3000);
        else {
          sp.style.display = "none"; t.textContent = "التأكيد متأخر شوي";
          m.textContent = "إذا تمت عملية الدفع ينشحن رصيدك تلقائياً ويوصلك إشعار في البوت";
        }
      }).catch(function () { if (n < 40) setTimeout(check, 3000); });
    };
    check();
  }
})();
"""
PAY_JS_VERSION = hashlib.sha1(PAY_JS.encode()).hexdigest()[:10]
PAY_SCRIPT = f'<script src="/s/pay.js?v={PAY_JS_VERSION}" defer></script>'
# Pages that only show text (the policies, the messages) and the invoice: styles are written
# into the page, scripts come only from this site. No form-action: the invoice's form is sent
# on to EdfaPay, which may pass the customer through its bank's pages.
PAGE_CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; "
            "base-uri 'none'; object-src 'none'")


def short_amount(amount: Decimal) -> str:
    """50 for 50.00, 12.5 for 12.50."""
    text = f"{amount.quantize(CENT)}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def item_name(amount: Decimal) -> str:
    return f"بطاقة رصيد {short_amount(amount)}"


# -- what the customer types -----------------------------------------------------
def clean_name(raw: str) -> tuple[str, str]:
    """(name, "") or ("", error)."""
    name = " ".join((raw or "").split())
    if not 3 <= len(name) <= 60 or not _NAME_RE.match(name):
        return "", "اكتب اسمك الكامل بالحروف (3 إلى 60 حرف)"
    return name, ""


# (code, flag, name, dial code, national digits min, max, mobile first digits)
COUNTRIES = [
    ("SA", "🇸🇦", "السعودية", "966", 9, 9, "5"),
    ("AE", "🇦🇪", "الإمارات", "971", 9, 9, "5"),
    ("KW", "🇰🇼", "الكويت", "965", 8, 8, "569"),
    ("QA", "🇶🇦", "قطر", "974", 8, 8, "3567"),
    ("BH", "🇧🇭", "البحرين", "973", 8, 8, "36"),
    ("OM", "🇴🇲", "عُمان", "968", 8, 8, "79"),
    ("YE", "🇾🇪", "اليمن", "967", 9, 9, "7"),
    ("IQ", "🇮🇶", "العراق", "964", 10, 10, "7"),
    ("JO", "🇯🇴", "الأردن", "962", 9, 9, "7"),
    ("SY", "🇸🇾", "سوريا", "963", 9, 9, "9"),
    ("LB", "🇱🇧", "لبنان", "961", 7, 8, "378"),
    ("PS", "🇵🇸", "فلسطين", "970", 9, 9, "5"),
    ("EG", "🇪🇬", "مصر", "20", 10, 10, "1"),
    ("SD", "🇸🇩", "السودان", "249", 9, 9, "19"),
    ("LY", "🇱🇾", "ليبيا", "218", 9, 9, "9"),
    ("TN", "🇹🇳", "تونس", "216", 8, 8, "2459"),
    ("DZ", "🇩🇿", "الجزائر", "213", 9, 9, "567"),
    ("MA", "🇲🇦", "المغرب", "212", 9, 9, "67"),
    ("MR", "🇲🇷", "موريتانيا", "222", 8, 8, "234"),
    ("SO", "🇸🇴", "الصومال", "252", 7, 9, "679"),
    ("DJ", "🇩🇯", "جيبوتي", "253", 8, 8, "7"),
    ("KM", "🇰🇲", "جزر القمر", "269", 7, 7, "34"),
    ("TR", "🇹🇷", "تركيا", "90", 10, 10, "5"),
    ("GB", "🇬🇧", "بريطانيا", "44", 10, 10, "7"),
    ("US", "🇺🇸", "أمريكا / كندا", "1", 10, 10, "23456789"),
]
_COUNTRY = {c[0]: c for c in COUNTRIES}
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@(?:[A-Za-z0-9\-]{1,63}\.)+[A-Za-z]{2,24}$")


def clean_mobile(country: str, raw: str) -> tuple[str, str]:
    """(+<dial><number>, "") for a mobile number of the chosen country, else ("", error).
    The leading 0 people write at home (05…, 010…) is dropped."""
    c = _COUNTRY.get(country or "")
    if c is None:
        return "", "اختر رمز الدولة"
    _, _, name, dial, low, high, starts = c
    number = re.sub(r"[\s\-()]", "", (raw or "").translate(_AR_DIGITS))
    if number.startswith("+") or number.startswith("00"):
        number = number.lstrip("+")
        number = number[2:] if number.startswith("00") else number
        if not number.startswith(dial):
            return "", f"الرقم ما يطابق رمز الدولة (+{dial})"
        number = number[len(dial):]
    number = number.lstrip("0")
    if not number.isdigit() or not low <= len(number) <= high or number[0] not in starts:
        return "", f"اكتب رقم جوال صحيح من {name} (+{dial})"
    return f"+{dial}{number}", ""


def split_mobile(phone: str) -> tuple[str, str]:
    """("SA", "05…") from "+9665…", to fill the form again; ("SA", "") if unknown."""
    digits = (phone or "").lstrip("+")
    for c in sorted(COUNTRIES, key=lambda c: -len(c[3])):
        if digits.startswith(c[3]) and digits[len(c[3]):].isdigit():
            national = digits[len(c[3]):]
            return c[0], ("0" + national if c[0] == "SA" else national)
    return "SA", ""


def clean_email(raw: str) -> tuple[str, str]:
    email = (raw or "").strip()
    if len(email) > 120 or not _EMAIL_RE.match(email) or ".." in email:
        return "", "اكتب إيميل صحيح، مثل name@gmail.com"
    local, _, domain = email.rpartition("@")
    return f"{local}@{domain.lower()}", ""


# -- layout -------------------------------------------------------------------
_CSS = """
:root{color-scheme:dark;--bg:#15110E;--surface:#1F1915;--sunk:#2A221C;--ink:#F5ECE1;--ink-2:#D6C6B4;--muted:#AE9C8B;
  --line:#2F261F;--line-2:#45382D;--primary:#E2965F;--primary-press:#EDA977;--on-primary:#1C130D;--primary-tint:#33251B;
  --ok:#6CCB8F;--ok-bg:#17281D;--warn:#F0B560;--warn-bg:#2E2414;--bad:#FF8F7E;--bad-bg:#331B17;
  --f-text:"IBM Plex Sans Arabic",system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;
  --f-head:"Readex Pro","IBM Plex Sans Arabic",system-ui,sans-serif;--copper-deep:#8E4A26;--beam-a:#FFE2B8}
*{box-sizing:border-box}
html{background:var(--bg)}
body{margin:0;min-height:100vh;font:400 16px/26px var(--f-text);color:var(--ink);-webkit-font-smoothing:antialiased;
  background:radial-gradient(120% 60% at 50% -10%,#2B1E15 0%,var(--bg) 60%) no-repeat,var(--bg)}
::selection{background:var(--primary-tint);color:var(--ink)}
:focus-visible{outline:2.5px solid var(--primary);outline-offset:2px}
.wrap{max-width:460px;margin:0 auto;padding:22px 16px 44px}
.card{position:relative;overflow:hidden;background:var(--surface);border:1px solid var(--line);border-radius:22px;padding:24px 22px;
  box-shadow:0 1px 0 rgba(0,0,0,.25),0 18px 40px -18px rgba(0,0,0,.8)}
.card::before{content:"";position:absolute;inset:0 0 auto;height:3px;background:linear-gradient(90deg,transparent,var(--primary),transparent);opacity:.7}
.brand{display:flex;align-items:center;justify-content:center;gap:10px;margin-bottom:16px;font:700 18px/1 var(--f-head);color:var(--ink)}
.brand i{position:relative;display:grid;place-items:center;width:34px;height:34px;border-radius:50%;font:700 12px/1 var(--f-text);
  font-style:normal;color:#FFF6EC;background:radial-gradient(circle at 35% 30%,#C9743F,#A5522A 55%,#7A3A1A)}
.brand i::after{content:"";position:absolute;inset:3px;border-radius:50%;border:1px solid rgba(255,236,214,.55)}
h1{font:700 23px/34px var(--f-head);margin:0 0 4px}
/* the store's Dot Pattern behind the top of the page */
.dots{position:fixed;inset:0 0 auto;height:340px;z-index:0;pointer-events:none;
  background-image:radial-gradient(circle,rgba(240,165,58,.3) 1px,transparent 1.6px);background-size:18px 18px;
  -webkit-mask-image:radial-gradient(ellipse 70% 90% at 50% 0%,#000,transparent 75%);mask-image:radial-gradient(ellipse 70% 90% at 50% 0%,#000,transparent 75%)}
.wrap{position:relative;z-index:1}
.confetti{position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:9}
.kind{display:inline-flex;align-items:center;gap:6px;color:var(--muted);font-size:14px}
.amount{display:flex;align-items:baseline;gap:8px;margin:16px 0 2px;padding-top:16px;border-top:1.5px dashed var(--line-2);
  font:700 36px/44px var(--f-text);font-variant-numeric:tabular-nums}
.amount small{font-size:17px;font-weight:600;color:var(--ink-2)}
.muted{color:var(--muted);font-size:14px}
.ic{width:18px;height:18px;flex:none}
.timer{display:inline-flex;align-items:center;gap:6px;margin:12px 0 4px;background:var(--warn-bg);color:var(--warn);border-radius:999px;
  padding:6px 14px;font-weight:700;font-size:15px;font-variant-numeric:tabular-nums}
.timer b{font-weight:600}
.timer.over{background:var(--bad-bg);color:var(--bad)}
label.f{display:block;font-weight:600;margin:18px 0 6px;font-size:14px;color:var(--ink-2)}
input[type=text],input[type=tel],input[type=email],select{width:100%;height:52px;padding:0 14px;border:1.5px solid var(--line-2);
  border-radius:12px;font-size:16px;background:var(--sunk);color:var(--ink);font-family:inherit;transition:border-color .15s,box-shadow .15s}
input::placeholder{color:#7F6F61}
input:hover,select:hover{border-color:#5C4A3B}
input:focus,select:focus{outline:none;border-color:var(--primary);box-shadow:0 0 0 4px var(--primary-tint)}
.phone{display:flex;gap:8px;direction:ltr}
.phone select{width:auto;flex:none;padding:0 8px;direction:ltr}
.phone input{flex:1;min-width:0;text-align:left}
.lines{margin:16px 0 4px}
.line{display:flex;justify-content:space-between;gap:12px;padding:11px 0;border-bottom:1px solid var(--line)}
.line:first-child{border-top:1px solid var(--line)}
.line b{display:block;font-size:15px;font-weight:600}
.line small{display:block;color:var(--muted);font-size:13px;margin-top:2px;word-break:break-all}
.line span{white-space:nowrap;font-weight:700;font-variant-numeric:tabular-nums}
.check{display:flex;gap:10px;align-items:flex-start;margin:14px 0 0;font-size:14.5px;line-height:1.7;color:var(--ink-2)}
.check input{width:20px;height:20px;margin-top:3px;flex:none;accent-color:var(--primary)}
a{color:var(--primary);font-weight:600}
.btn{display:flex;align-items:center;justify-content:center;gap:8px;width:100%;min-height:54px;margin-top:22px;padding:0 16px;
  border:1px solid var(--primary);border-radius:14px;background:var(--primary);color:var(--on-primary);font:700 17px/1.2 var(--f-text);
  text-align:center;text-decoration:none;cursor:pointer;box-shadow:0 1px 0 rgba(255,255,255,.2) inset,0 10px 22px -12px rgba(226,150,95,.75);
  transition:background-color .15s,transform .1s}
.btn:hover{background:var(--primary-press)}
.btn:active{transform:scale(.98)}
.btn[disabled]{background:var(--sunk);border-color:var(--line-2);color:var(--muted);box-shadow:none;cursor:not-allowed;transform:none}
.btn.alt{background:transparent;color:var(--ink);border-color:var(--line-2);box-shadow:none}
.btn.alt:hover{border-color:var(--primary)}
.btn+.btn{margin-top:10px}
/* Shimmer Button (Magic UI, ported): a spark travels round the edge of «إتمام الدفع» */
.btn--shimmer{--spread:90deg;--speed:2.8s;--cut:2px;position:relative;isolation:isolate;overflow:hidden;
  background:var(--copper-deep);border-color:transparent}
.btn--shimmer:hover{background:var(--copper-deep)}
.btn--shimmer .shim{position:absolute;inset:0;z-index:-2;direction:ltr;container-type:size;overflow:visible;filter:blur(2px);pointer-events:none}
.btn--shimmer .shim>i{position:absolute;top:0;left:0;height:100cqh;aspect-ratio:1;animation:shim-slide var(--speed) ease-in-out infinite alternate}
.btn--shimmer .shim>i::before{content:"";position:absolute;inset:-100%;
  background:conic-gradient(from calc(270deg - var(--spread)*.5),transparent 0,#FFF3E2 var(--spread),transparent var(--spread));
  animation:shim-spin calc(var(--speed)*2) linear infinite}
.btn--shimmer .shim__bg{position:absolute;inset:var(--cut);z-index:-1;border-radius:12px;background:linear-gradient(180deg,#EDA977,var(--primary));
  box-shadow:inset 0 -8px 10px rgba(255,255,255,.12)}
.btn--shimmer[disabled]{background:var(--sunk)}
.btn--shimmer[disabled] .shim{display:none}
.btn--shimmer[disabled] .shim__bg{background:var(--sunk);box-shadow:none}
@keyframes shim-slide{to{transform:translate(calc(100cqw - 100%),0)}}
@keyframes shim-spin{0%{transform:rotate(0)}15%,35%{transform:rotate(90deg)}65%,85%{transform:rotate(270deg)}100%{transform:rotate(360deg)}}
.error{display:flex;gap:8px;align-items:flex-start;background:var(--bad-bg);color:var(--bad);border-radius:12px;padding:11px 14px;
  margin:14px 0 0;font-size:14.5px}
.error .ic{margin-top:4px}
.note{display:grid;gap:6px;margin-top:18px;font-size:13px;color:var(--muted);line-height:1.8;text-align:center}
.methods{display:flex;flex-wrap:wrap;justify-content:center;gap:6px}
.methods span{padding:2px 10px;border-radius:999px;border:1px solid var(--line-2);color:var(--ink-2);font-size:12.5px;font-weight:600}
.big{display:grid;place-items:center;width:78px;height:78px;margin:6px auto 16px;border-radius:50%;color:var(--on-primary);
  background:var(--primary);box-shadow:0 0 0 8px color-mix(in srgb,var(--primary) 14%,transparent),0 10px 24px -10px rgba(0,0,0,.7)}
.big .ic{width:36px;height:36px}
.big.ok{background:var(--ok);box-shadow:0 0 0 8px color-mix(in srgb,var(--ok) 14%,transparent)}
.big.bad{background:var(--bad);box-shadow:0 0 0 8px color-mix(in srgb,var(--bad) 14%,transparent)}
.big.time{background:var(--warn);box-shadow:0 0 0 8px color-mix(in srgb,var(--warn) 14%,transparent)}
.big[hidden]{display:none}
.center{text-align:center}
.policy h2{font:700 18px/28px var(--f-text);margin:24px 0 6px}
.policy p,.policy li{line-height:1.9;font-size:15px;color:var(--ink-2)}
.policy ul{padding-inline-start:20px}
.policy li::marker{color:var(--primary)}
.spin{width:44px;height:44px;border:4px solid var(--primary-tint);border-top-color:var(--primary);border-radius:50%;
  margin:12px auto 16px;animation:s 1s linear infinite}
@keyframes s{to{transform:rotate(360deg)}}
@media (prefers-reduced-motion:reduce){.spin{animation-duration:3s}.btn{transition:none}.btn--shimmer .shim{display:none}}
"""


def _ic(name: str) -> str:
    """The store's line icons (the same drawings as the website)."""
    paths = {
        "check": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
        "x": '<path d="M6 6l12 12M18 6 6 18"/>',
        "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
        "search": '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4 4"/>',
        "alert": '<path d="M12 4 2.8 19.5h18.4L12 4z"/><path d="M12 10v4.2M12 17.2v.1"/>',
        "lock": '<rect x="5" y="10.5" width="14" height="9.5" rx="2.2"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/>',
        "card": '<rect x="3" y="5.5" width="18" height="13" rx="2.4"/><path d="M3 10h18M7 15h3"/>',
        "wallet": '<path d="M4 7.5h14.5A1.5 1.5 0 0 1 20 9v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 18V7.5z"/>'
                  '<path d="M4 7.5 15.5 4.5V7.5M15.5 13.5h1.5"/>',
    }
    return ('<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{paths[name]}</svg>')


_FONTS = ('<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
          '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;600;700'
          '&family=Readex+Pro:wght@600;700&display=swap">')


def page(title: str, body: str, store: str = "") -> str:
    first = store.split()[0] if store.split() else ""
    mark = (first[:2].upper() if first.isascii() else first[:1]) if first else ""
    brand = (f'<div class="brand"><i dir="ltr" aria-hidden="true">{esc(mark)}</i><span dir="auto">{esc(store)}</span></div>'
             if store else "")
    return ("<!doctype html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<meta name=\"theme-color\" content=\"#15110E\">"
            "<meta name=\"robots\" content=\"noindex\">" + _FONTS +
            f"<title>{esc(title)}</title><style>{_CSS}</style></head>"
            f"<body><i class=\"dots\" aria-hidden=\"true\"></i><div class=\"wrap\">{brand}<div class=\"card\">{body}</div></div></body></html>")


def _back(bot_username: str, label: str = "الرجوع للبوت") -> str:
    if not bot_username:
        return ""
    return f'<a class="btn" href="https://t.me/{esc(bot_username)}">{esc(label)}</a>'


def _labelled(text: str) -> str:
    """"التسليم إلى: Ahmed · 539…" with the value kept left-to-right."""
    label, sep, value = text.partition(": ")
    if not sep:
        return esc(text)
    return f'{esc(label)}: <bdi dir="ltr">{esc(value)}</bdi>'


# -- pages ------------------------------------------------------------------------
def invoice_page(*, topup_id: str, amount: Decimal, seconds_left: int, store: str,
                 name: str = "", phone: str = "", country: str = "SA", email: str = "",
                 error: str = "", agreed: bool = False, lines: list[dict] | None = None) -> str:
    """lines: what a website order pays for ({"title", "subtitle", "amount"}, and "id" and
    "player": the player ID and the name kept from the check, each on its own line);
    none for a wallet top-up."""
    item = "طلب من المتجر" if lines else item_name(amount)
    checked = " checked" if agreed else ""
    err = f'<div class="error" role="alert">{_ic("alert")}<span>{esc(error)}</span></div>' if error else ""
    options = "".join(
        f'<option value="{code}"{" selected" if code == country else ""} title="{esc(cname)}">'
        f'{flag} +{dial}</option>' for code, flag, cname, dial, *_ in COUNTRIES)
    listed = ""
    if lines:
        listed = '<div class="lines">' + "".join(
            f'<div class="line"><div><b>{esc(li["title"])}</b>'
            + ((f'<small>الآيدي: <bdi dir="ltr">{esc(li["id"])}</bdi></small>'
                + (f'<small>اسم اللاعب: <bdi>{esc(li["player"])}</bdi></small>' if li.get("player") else ""))
               if li.get("id") else (f'<small>{_labelled(li["subtitle"])}</small>' if li.get("subtitle") else ""))
            + f'</div><span>{esc(li["amount"])}</span></div>' for li in lines) + "</div>"
    kind = (f'{_ic("card")}الدفع بالبطاقة' if lines else f'{_ic("wallet")}شحن رصيد المحفظة')
    executes = "، وعلى تنفيذ طلبي فوراً بعد الدفع، وأعرف إنه ما يُلغى بعد تنفيذه" if lines else ""
    after = ("بعد الدفع يتنفذ طلبك تلقائياً ويوصلك إشعار في تيليجرام" if lines
             else "بعد الدفع ينشحن رصيدك تلقائياً ويوصلك إشعار في تيليجرام")
    body = f"""
<h1>{esc(item)}</h1>
<div class="kind">{kind}</div>
{listed}
<div class="amount"><bdi class="num">{esc(amount.quantize(CENT))}</bdi><small>ر.س</small></div>
<div class="timer" id="timer" data-left="{max(0, int(seconds_left))}">{_ic("clock")}<b>متبقي</b> <span id="left">--:--</span></div>
{err}
<form method="post" action="/p/{esc(topup_id)}/pay" id="f">
  <label class="f" for="name">الاسم</label>
  <input type="text" id="name" name="name" value="{esc(name)}" maxlength="60" autocomplete="name" required>
  <label class="f" for="phone">الجوال</label>
  <div class="phone">
    <select name="cc" aria-label="رمز الدولة" autocomplete="tel-country-code">{options}</select>
    <input type="tel" id="phone" name="phone" value="{esc(phone)}" maxlength="20" placeholder="05xxxxxxxx"
      autocomplete="tel-national" inputmode="tel" required>
  </div>
  <label class="f" for="email">الإيميل</label>
  <input type="email" id="email" name="email" value="{esc(email)}" maxlength="120" placeholder="name@gmail.com"
    autocomplete="email" inputmode="email" dir="ltr" style="text-align:left" required>
  <label class="check"><input type="checkbox" name="agree_terms" value="1"{checked} required>
    <span>أوافق على <a href="/terms" target="_blank">الشروط والأحكام</a>، وعمري 13 سنة أو أكثر</span></label>
  <label class="check"><input type="checkbox" name="agree_refund" value="1"{checked} required>
    <span>أوافق على <a href="/refund" target="_blank">سياسة الاسترداد</a>{executes}</span></label>
  <button class="btn btn--shimmer" id="go" type="submit"><i class="shim" aria-hidden="true"><i></i></i><i class="shim__bg" aria-hidden="true"></i>{_ic("lock")}<span id="go-t">إتمام الدفع</span></button>
</form>
<div class="note"><span>دفع آمن عبر <bdi dir="ltr">EdfaPay</bdi>، وما نحفظ بيانات بطاقتك</span>
<div class="methods"><span>مدى</span><span>Apple Pay</span><span>فيزا</span><span>ماستركارد</span></div>
<span>{after}</span></div>
{PAY_SCRIPT}"""
    return page(item, body, store)


_MOODS = {"ok": "check", "bad": "x", "time": "clock", "search": "search", "alert": "alert"}


def message_page(*, icon: str, title: str, text: str, bot_username: str, store: str = "",
                 extra: str = "") -> str:
    """icon: ok, bad, time, search or alert."""
    mood = icon if icon in _MOODS else "alert"
    body = (f'<div class="big {mood}">{_ic(_MOODS[mood])}</div><h1 class="center">{esc(title)}</h1>'
            f'<p class="center muted" style="line-height:1.8">{esc(text)}</p>{extra}'
            f"{_back(bot_username)}")
    return page(title, body, store)


def paid_page(amount: Decimal, bot_username: str, store: str = "") -> str:
    return message_page(icon="ok", title="تم شحن محفظتك",
                        text=f"انضاف {amount.quantize(CENT)} ر.س لرصيدك، ووصلك إشعار في البوت",
                        extra=f"<i data-confetti hidden></i>{PAY_SCRIPT}",
                        bot_username=bot_username, store=store)


def expired_page(bot_username: str, store: str = "") -> str:
    return message_page(icon="time", title="انتهت صلاحية الفاتورة",
                        text="ما انخصم منك شي. سوّ فاتورة جديدة من صفحة شحن الرصيد في الموقع",
                        bot_username=bot_username, store=store)


def failed_page(topup_id: str, can_retry: bool, bot_username: str, store: str = "") -> str:
    retry = (f'<a class="btn alt" href="/p/{esc(topup_id)}">المحاولة مرة ثانية</a>'
             if can_retry else "")
    return message_page(icon="bad", title="لم تكتمل عملية الدفع",
                        text="ما انخصم شي من بطاقتك. تقدر تحاول مرة ثانية بنفس الفاتورة",
                        bot_username=bot_username, store=store, extra=retry)


def waiting_page(topup_id: str, bot_username: str, store: str = "") -> str:
    """Shown while the payment notice has not arrived yet; checks every 3 s."""
    body = f"""
<div class="spin" id="spin"></div><div class="big ok" id="ok" hidden>{_ic("check")}</div>
<h1 class="center" id="t">جاري التأكيد...</h1>
<p class="center muted" id="m" style="line-height:1.8" data-state="/p/{esc(topup_id)}/state">نتأكد من عملية الدفع، لحظات بس</p>
{_back(bot_username)}
{PAY_SCRIPT}"""
    return page("جاري التأكيد", body, store)


def policy_page(kind: str, store: str = "") -> str:
    """The policies on their own, for a bot with no web store (the store shows them in its own pages)."""
    from .policies import UPDATED, Facts, build

    title, summary, sections = build(kind, Facts(store=store or "المتجر", uc=False))
    short = "".join(f"<li>{esc(line)}</li>" for line in summary)
    parts = "".join(f"<h2>{n}. {esc(head)}</h2>{html}" for n, (_, head, html) in enumerate(sections, 1))
    body = (f"<h1>{esc(title)}</h1><div class=\"muted\">آخر تحديث: {UPDATED}</div>"
            f"<div class=\"policy\"><h2>باختصار</h2><ul>{short}</ul>{parts}</div>")
    return page(title, body, store)


def seconds_left(expires_at: datetime | None, now: datetime) -> int:
    if expires_at is None:
        return 0
    return max(0, int((expires_at - now).total_seconds()))
