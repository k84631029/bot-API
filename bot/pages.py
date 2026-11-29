"""HTML for the payment pages the bot serves: the invoice (name, phone,
agreement, timer), the page EdfaPay sends the customer back to, and the
terms / refund policy. Everything the customer typed is escaped."""
from __future__ import annotations

import html
import re
from datetime import datetime
from decimal import Decimal

from .money import CENT

# Change it whenever the wording of a policy changes; each invoice keeps the
# version its customer agreed to.
POLICY_VERSION = "2026-11-29.1"
POLICY_UPDATED = "29 نوفمبر 2026"

_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_NAME_RE = re.compile(r"^[^\W\d_]+(?:[ '\-.][^\W\d_]+)*$")


def esc(value) -> str:
    return html.escape(str(value), quote=True)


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
        return "", "اكتب اسمك الكامل بالحروف (3 إلى 60 حرف)."
    return name, ""


def clean_phone(raw: str) -> tuple[str, str]:
    """A Saudi mobile in international form (+9665XXXXXXXX), or another
    country's number written with its code (+XXXXXXXXXX)."""
    phone = re.sub(r"[\s\-()]", "", (raw or "").translate(_AR_DIGITS))
    if phone.startswith("00"):
        phone = "+" + phone[2:]
    if re.fullmatch(r"05\d{8}", phone):
        return "+966" + phone[1:], ""
    if re.fullmatch(r"5\d{8}", phone):
        return "+966" + phone, ""
    if re.fullmatch(r"\+?9665\d{8}", phone):
        return "+" + phone.lstrip("+"), ""
    if re.fullmatch(r"\+[1-9]\d{7,14}", phone) and not phone.startswith("+966"):
        return phone, ""
    return "", "اكتب رقم جوال صحيح، مثل 05xxxxxxxx (أو رقمك الدولي مع + ورمز الدولة)."


# -- layout -------------------------------------------------------------------
_CSS = """
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;background:#eef2f6;color:#1d2733}
.wrap{max-width:440px;margin:0 auto;padding:20px 14px 40px}
.card{background:#fff;border-radius:18px;padding:22px 20px;box-shadow:0 2px 14px rgba(20,40,70,.08)}
.brand{text-align:center;color:#6b7785;font-size:14px;margin-bottom:12px}
h1{font-size:21px;margin:0 0 4px}
.amount{font-size:30px;font-weight:800;margin:6px 0 2px}
.muted{color:#6b7785;font-size:14px}
.timer{display:inline-block;margin:12px 0 4px;background:#fff6e5;color:#9a5b00;border-radius:999px;
  padding:6px 14px;font-weight:700;font-size:15px}
.timer.over{background:#fdecec;color:#b42318}
label.f{display:block;font-weight:600;margin:16px 0 6px;font-size:15px}
input[type=text],input[type=tel]{width:100%;padding:12px 14px;border:1.5px solid #d3dbe4;border-radius:12px;
  font-size:16px;background:#fbfcfd}
input[type=text]:focus,input[type=tel]:focus{outline:none;border-color:#229ED9;background:#fff}
.check{display:flex;gap:10px;align-items:flex-start;margin:14px 0 0;font-size:14.5px;line-height:1.6}
.check input{width:20px;height:20px;margin-top:3px;flex:none}
a{color:#1a7fb5}
.btn{display:block;width:100%;margin-top:22px;padding:14px;border:0;border-radius:12px;background:#229ED9;
  color:#fff;font-size:17px;font-weight:700;text-align:center;text-decoration:none;cursor:pointer}
.btn[disabled]{background:#a9c7d8;cursor:not-allowed}
.btn.alt{background:#eef2f6;color:#1d2733}
.error{background:#fdecec;color:#b42318;border-radius:12px;padding:10px 14px;margin:14px 0 0;font-size:14.5px}
.note{margin-top:16px;font-size:13px;color:#6b7785;line-height:1.7;text-align:center}
.big{font-size:56px;text-align:center;margin:6px 0}
.center{text-align:center}
.policy h2{font-size:17px;margin:22px 0 6px}
.policy p,.policy li{line-height:1.9;font-size:15px}
.spin{width:38px;height:38px;border:4px solid #d3e6f2;border-top-color:#229ED9;border-radius:50%;
  margin:10px auto;animation:s 1s linear infinite}
@keyframes s{to{transform:rotate(360deg)}}
"""


def page(title: str, body: str, store: str = "") -> str:
    brand = f'<div class="brand">{esc(store)}</div>' if store else ""
    return ("<!doctype html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<meta name=\"robots\" content=\"noindex\">"
            f"<title>{esc(title)}</title><style>{_CSS}</style></head>"
            f"<body><div class=\"wrap\">{brand}<div class=\"card\">{body}</div></div></body></html>")


def _back(bot_username: str, label: str = "الرجوع للبوت") -> str:
    if not bot_username:
        return ""
    return f'<a class="btn" href="https://t.me/{esc(bot_username)}">{esc(label)}</a>'


# -- pages ------------------------------------------------------------------------
def invoice_page(*, topup_id: str, amount: Decimal, seconds_left: int, store: str,
                 name: str = "", phone: str = "", error: str = "",
                 agreed: bool = False) -> str:
    item = item_name(amount)
    checked = " checked" if agreed else ""
    err = f'<div class="error">{esc(error)}</div>' if error else ""
    body = f"""
<h1>{esc(item)}</h1>
<div class="muted">شحن محفظة</div>
<div class="amount">{esc(amount.quantize(CENT))} ر.س</div>
<div class="timer" id="timer">⏱ متبقي <span id="left">--:--</span></div>
{err}
<form method="post" action="/p/{esc(topup_id)}/pay" id="f">
  <label class="f" for="name">الاسم</label>
  <input type="text" id="name" name="name" value="{esc(name)}" maxlength="60" autocomplete="name" required>
  <label class="f" for="phone">الجوال</label>
  <input type="tel" id="phone" name="phone" value="{esc(phone)}" maxlength="20" placeholder="05xxxxxxxx"
    autocomplete="tel" inputmode="tel" dir="ltr" style="text-align:right" required>
  <label class="check"><input type="checkbox" name="agree_terms" value="1"{checked} required>
    <span>أوافق على <a href="/terms" target="_blank">الشروط والأحكام</a></span></label>
  <label class="check"><input type="checkbox" name="agree_refund" value="1"{checked} required>
    <span>أوافق على <a href="/refund" target="_blank">سياسة الاسترداد</a></span></label>
  <button class="btn" id="go" type="submit">إتمام الدفع</button>
</form>
<div class="note">الدفع عبر EdfaPay: مدى · Apple Pay · فيزا · ماستركارد<br>
بعد الدفع ينشحن رصيدك تلقائياً ويوصلك إشعار في تيليجرام.</div>
<script>
(function(){{
  var left={max(0, int(seconds_left))},el=document.getElementById("left"),box=document.getElementById("timer"),
      go=document.getElementById("go"),f=document.getElementById("f");
  function tick(){{
    if(left<=0){{el.textContent="00:00";box.className="timer over";box.firstChild.textContent="⏱ انتهت المدة ";
      go.disabled=true;go.textContent="انتهت صلاحية الفاتورة";return;}}
    var m=Math.floor(left/60),s=left%60;el.textContent=(m<10?"0":"")+m+":"+(s<10?"0":"")+s;left--;
    setTimeout(tick,1000);
  }}
  tick();
  f.addEventListener("submit",function(){{go.disabled=true;go.textContent="جاري التحويل لصفحة الدفع...";}});
}})();
</script>"""
    return page(item, body, store)


def message_page(*, icon: str, title: str, text: str, bot_username: str, store: str = "",
                 extra: str = "") -> str:
    body = (f'<div class="big">{icon}</div><h1 class="center">{esc(title)}</h1>'
            f'<p class="center muted" style="line-height:1.8">{esc(text)}</p>{extra}'
            f"{_back(bot_username)}")
    return page(title, body, store)


def paid_page(amount: Decimal, bot_username: str, store: str = "") -> str:
    return message_page(icon="✅", title="تم شحن محفظتك",
                        text=f"انضاف {amount.quantize(CENT)} ر.س لرصيدك، ووصلك إشعار في البوت.",
                        bot_username=bot_username, store=store)


def expired_page(bot_username: str, store: str = "") -> str:
    return message_page(icon="⌛", title="انتهت صلاحية الفاتورة",
                        text="ما انخصم منك شي. ارجع للبوت وسوّ فاتورة جديدة من «➕ شحن الرصيد».",
                        bot_username=bot_username, store=store)


def failed_page(topup_id: str, can_retry: bool, bot_username: str, store: str = "") -> str:
    retry = (f'<a class="btn alt" href="/p/{esc(topup_id)}">المحاولة مرة ثانية</a>'
             if can_retry else "")
    return message_page(icon="❌", title="لم تكتمل عملية الدفع",
                        text="ما انخصم شي من محفظتك. تقدر تحاول مرة ثانية بنفس الفاتورة.",
                        bot_username=bot_username, store=store, extra=retry)


def waiting_page(topup_id: str, bot_username: str, store: str = "") -> str:
    """Shown while the payment notice has not arrived yet; checks every 3 s."""
    body = f"""
<div class="spin" id="spin"></div>
<h1 class="center" id="t">⏳ جاري التأكيد...</h1>
<p class="center muted" id="m" style="line-height:1.8">نتأكد من عملية الدفع، لحظات بس.</p>
{_back(bot_username)}
<script>
(function(){{
  var n=0,t=document.getElementById("t"),m=document.getElementById("m"),sp=document.getElementById("spin");
  function check(){{
    n++;
    fetch("/p/{esc(topup_id)}/state",{{cache:"no-store"}}).then(function(r){{return r.json();}}).then(function(d){{
      if(d.status==="paid"){{sp.style.display="none";t.textContent="✅ تم شحن محفظتك";
        m.textContent="انضاف "+d.amount+" ر.س لرصيدك، ووصلك إشعار في البوت.";return;}}
      if(n<40){{setTimeout(check,3000);}}else{{sp.style.display="none";t.textContent="⏳ التأكيد متأخر شوي";
        m.textContent="إذا تمت عملية الدفع ينشحن رصيدك تلقائياً ويوصلك إشعار في البوت.";}}
    }}).catch(function(){{if(n<40)setTimeout(check,3000);}});
  }}
  check();
}})();
</script>"""
    return page("جاري التأكيد", body, store)


# -- policies (draft: the owner reviews the wording) --------------------------------
TERMS = """
<h2>1. الخدمة</h2>
<p>يقدّم البوت شحن رصيد داخل محفظة العميل في البوت، ويُستخدم الرصيد لشراء المنتجات الرقمية المعروضة فيه
(مثل شحن الألعاب). الرصيد ليس نقداً ولا يمكن سحبه أو تحويله لحساب بنكي.</p>
<h2>2. الدفع</h2>
<p>يتم الدفع بالريال السعودي عبر بوابة الدفع EdfaPay (مدى، Apple Pay، فيزا، ماستركارد).
لا نطّلع على بيانات بطاقتك ولا نحفظها. يُضاف الرصيد تلقائياً بعد تأكيد البوابة لعملية الدفع.</p>
<h2>3. الفاتورة</h2>
<p>لكل فاتورة مدة صلاحية تظهر في صفحة الدفع. إذا انتهت المدة دون دفع تُلغى الفاتورة، ويمكنك إنشاء فاتورة جديدة من البوت.</p>
<h2>4. مسؤولية العميل</h2>
<ul>
<li>إدخال اسم ورقم جوال صحيحين.</li>
<li>التأكد من بيانات الطلب (مثل آيدي اللاعب) قبل الشراء من البوت؛ الطلبات المنفذة على بيانات خاطئة أدخلها العميل لا يمكن استرجاعها.</li>
<li>عدم استخدام بطاقة لا يملكها أو غير مصرّح له باستخدامها.</li>
</ul>
<h2>5. إساءة الاستخدام</h2>
<p>يحق لنا إيقاف الحساب أو تجميد الرصيد عند الاشتباه في احتيال أو استخدام بطاقة مسروقة أو مخالفة هذه الشروط،
مع إبلاغ الجهات المختصة عند الحاجة.</p>
<h2>6. البيانات</h2>
<p>نحفظ اسمك ورقم جوالك مشفّرين لتسهيل الدفعات القادمة وللرجوع إليها عند أي نزاع، ولا نشاركها إلا مع بوابة الدفع
لإتمام العملية أو عند طلب جهة رسمية.</p>
<h2>7. التعديل</h2>
<p>قد نعدّل هذه الشروط، ويسري التعديل على الفواتير الجديدة فقط.</p>
"""

REFUND = """
<h2>1. قبل استخدام الرصيد</h2>
<p>يمكنك طلب استرداد مبلغ الشحن خلال 7 أيام من الدفع إذا لم يُستخدم أي جزء منه، بالتواصل مع الدعم من داخل البوت.
يُعاد المبلغ إلى نفس وسيلة الدفع، وقد يستغرق ظهوره من 5 إلى 14 يوم عمل حسب البنك.</p>
<h2>2. بعد استخدام الرصيد</h2>
<p>الرصيد المستخدم في شراء منتجات رقمية منفّذة غير قابل للاسترداد، لأن المنتج يُسلَّم فوراً.
إذا استُخدم جزء من الرصيد، يمكن استرداد الجزء المتبقي فقط.</p>
<h2>3. الطلبات المرفوضة</h2>
<p>إذا رُفض طلب من المزوّد يعود مبلغه تلقائياً إلى محفظتك في البوت.</p>
<h2>4. خصم مبلغ دون شحن الرصيد</h2>
<p>إذا خُصم المبلغ من بطاقتك ولم يُشحن رصيدك خلال ساعة، تواصل مع الدعم وأرسل رقم العملية أو صورة الإيصال،
وسنراجعها ونشحن الرصيد أو نعيد المبلغ.</p>
<h2>5. العمليات المشبوهة</h2>
<p>لا يُسترد أي مبلغ عن طريق رصيد البوت في حالات الاحتيال أو الاعتراض على عملية سليمة، ويحق لنا خصم الرصيد
المقابل لأي مبلغ يُسترد عبر البنك.</p>
"""


def policy_page(kind: str, store: str = "") -> str:
    title, text = {"terms": ("الشروط والأحكام", TERMS), "refund": ("سياسة الاسترداد", REFUND)}[kind]
    body = (f"<h1>{title}</h1><div class=\"muted\">آخر تحديث: {POLICY_UPDATED}</div>"
            f"<div class=\"policy\">{text}</div>")
    return page(title, body, store)


def seconds_left(expires_at: datetime | None, now: datetime) -> int:
    if expires_at is None:
        return 0
    return max(0, int((expires_at - now).total_seconds()))
