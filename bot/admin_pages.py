"""HTML pieces of the owner web panel. Same tokens as the store (shop_assets);
the panel's own rules are in ADMIN_CSS, served from /s/admin.css. Every value
that comes from data is escaped by the caller with esc()."""
from __future__ import annotations

import hashlib

from .shop_pages import ASSET_VERSION, FX_BEAM, FX_DOTS, esc, icon

ADMIN_CSS = r"""
.field textarea{width:100%;padding:12px 14px;border:1px solid var(--line);border-radius:var(--r-field);background:var(--surface);
  font:400 15px/24px var(--f-text);color:var(--ink);resize:vertical}
.field textarea:focus{outline:none;border-color:var(--primary);box-shadow:0 0 0 3px var(--primary-tint)}
body{padding-bottom:32px}
.wrap{max-width:980px}
.adm-bar{position:sticky;top:0;z-index:20;background:var(--surface);border-bottom:1px solid var(--line)}
.adm-bar .bar__in{height:60px}
.adm-title{font:700 24px/32px var(--f-head);margin:20px 0 16px}
main>.back{display:inline-flex;width:auto;height:auto;margin:16px 0 0;gap:4px;color:var(--muted);font:500 14px/22px var(--f-text)}
main>.back .ic{width:18px;height:18px}
main>.back+.adm-title{margin-top:8px}
.tbl td:first-child{min-width:96px}
.adm-sub{color:var(--muted);font-size:14px;line-height:22px;margin-bottom:20px}
.tiles{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;list-style:none;margin:0;padding:0}
@media (min-width:640px){.tiles{grid-template-columns:repeat(3,1fr)}}
@media (min-width:900px){.tiles{grid-template-columns:repeat(4,1fr)}}
.tile{display:grid;gap:8px;align-content:start;min-height:112px;padding:16px;border-radius:var(--r-card);background:var(--surface);
  box-shadow:var(--shadow);transition:transform .15s var(--ease)}
.tile:active{transform:scale(.98)}
.tile__ic{display:grid;place-items:center;width:40px;height:40px;border-radius:12px;background:var(--primary-tint);color:var(--primary)}
.tile b{font:600 15px/22px var(--f-text)}
/* the showcase: choices as cards, packs in order with their description */
.opts{display:grid;gap:8px;margin-bottom:6px}
@media (min-width:640px){.opts{grid-template-columns:repeat(auto-fit,minmax(180px,1fr))}}
.opt{position:relative;display:flex;gap:10px;align-items:flex-start;padding:12px 14px;border:1.5px solid var(--line-2);
  border-radius:14px;background:var(--surface);cursor:pointer;transition:border-color .15s,background-color .15s}
.opt input{margin-top:4px;accent-color:var(--primary);width:18px;height:18px;flex:none}
.opt span{display:grid;gap:2px}
.opt b{font:600 15px/22px var(--f-text)}
.opt small{color:var(--muted);font-size:13px;line-height:20px}
.opt:hover{border-color:#C8B394}
.opt:has(input:checked){border-color:var(--primary);background:var(--primary-tint)}
.sc-label{margin:14px 0 8px;font:600 14px/22px var(--f-text);color:var(--ink-2)}
.sc-label:first-of-type{margin-top:0}
.sc-preview{margin-top:4px;pointer-events:none}
.sc-game{display:flex;align-items:center;gap:10px;min-width:0}
.sc-game span{display:grid}
.sc-game b{font:600 15px/22px var(--f-text)}
.sc-game small{display:flex;flex-wrap:wrap;gap:4px;margin-top:2px}
.sc-game:hover b{color:var(--primary)}
.sc-kind{display:inline-block;padding:1px 8px;border-radius:999px;font:600 12px/20px var(--f-text);white-space:nowrap}
.sc-kind--id{background:#E7EEF7;color:#244D7A}
.sc-kind--code{background:var(--accent-tint);color:#8A4209}
.sc-kind--service{background:var(--ok-bg);color:var(--ok)}
.sc-moves{display:flex;gap:4px;justify-content:flex-end}
.sc-moves form{margin:0}
.btn.sc-mv{width:36px;height:36px;min-height:0;padding:0;border-radius:10px;font:700 17px/1 var(--f-num)}
.sc-marks ul{margin:6px 0 0;padding-inline-start:18px}
.sc-marks li{margin-top:2px}
.sc-marks code{display:inline-block;min-width:22px;margin-inline-end:6px;padding:0 6px;border-radius:6px;background:var(--surface);
  border:1px solid var(--line);font:600 13px/20px ui-monospace,Menlo,monospace;color:var(--primary);text-align:center;unicode-bidi:isolate}
.sc-packs{list-style:none;margin:0;padding:0}
.sc-pack{padding:12px 0;border-top:1px solid var(--line);scroll-margin-top:80px}
.sc-pack:first-child{border-top:0;padding-top:0}
.sc-pack__top{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:10px;align-items:center}
.sc-pos{display:grid;place-items:center;width:28px;height:28px;border-radius:50%;background:var(--sunk);font:700 13px/1 var(--f-num)}
.sc-pack__t{display:grid;min-width:0}
.sc-pack__t b{font:600 15px/22px var(--f-text);overflow-wrap:anywhere}
.sc-pack__t small{color:var(--muted);font-size:13px;line-height:22px}
.sc-more{margin:8px 0 0;margin-inline-start:38px}
.sc-more summary{cursor:pointer;color:var(--primary);font:600 14px/22px var(--f-text);width:max-content}
.sc-more[open] summary{margin-bottom:10px}
.sc-desc{padding:14px 16px;border-radius:14px;background:var(--bg);border:1px dashed var(--line-2)}
.sc-link{margin-top:10px;font-size:14px}
.sc-link a{color:var(--primary);font-weight:600}
.sc-game{scroll-margin-top:80px}
.sc-game:target b,.sc-pack:target .sc-pack__t b{color:var(--primary)}
.sc-pack:target{background:var(--primary-tint)}
.tile small{color:var(--muted);font-size:12px;line-height:18px}
.tile--warn .tile__ic{background:var(--bad-bg);color:var(--bad)}
.group{font:600 13px/20px var(--f-text);color:var(--muted);margin:24px 0 10px}
.panel{background:var(--surface);border-radius:var(--r-card);box-shadow:var(--shadow);padding:16px;margin-bottom:16px}
.panel h2{font-size:17px;line-height:26px;margin-bottom:12px}
.panel p+p{margin-top:8px}
.kpis{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin-bottom:16px}
@media (min-width:640px){.kpis{grid-template-columns:repeat(4,1fr)}}
.kpi{background:var(--surface);border-radius:var(--r-card);box-shadow:var(--shadow);padding:14px}
.kpi small{color:var(--muted);font-size:13px}
.kpi b{display:block;font:700 22px/30px var(--f-num);font-variant-numeric:tabular-nums}
.tbl-wrap{overflow-x:auto;margin:0 -16px;padding:0 16px}
.tbl{width:100%;border-collapse:collapse;font-size:14px;line-height:22px}
.tbl th{text-align:start;color:var(--muted);font-weight:600;padding:8px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
.tbl td{padding:10px;border-bottom:1px solid var(--line);vertical-align:middle}
.tbl tr:last-child td{border-bottom:0}
.tbl .n{font-family:var(--f-num);font-variant-numeric:tabular-nums;white-space:nowrap}
.tbl a{color:var(--primary);font-weight:600}
.row-actions{display:flex;flex-wrap:wrap;gap:6px}
.inline{display:inline-flex;gap:6px;align-items:center;margin:0}
.inline input{height:40px;padding:0 10px;border:1px solid var(--line);border-radius:var(--r-field);width:120px;font:500 15px/1 var(--f-text);background:var(--surface)}
.inline input:focus{outline:none;border-color:var(--primary);box-shadow:0 0 0 3px var(--primary-tint)}
.btn--danger{background:var(--bad);border-color:var(--bad);color:#fff}
.btn--ok{background:var(--ok);border-color:var(--ok);color:#fff}
.btn--xs{height:36px;padding:0 12px;font-size:13px;border-radius:10px}
.form{display:grid;gap:14px;max-width:480px}
.flash{display:flex;gap:8px;align-items:flex-start;padding:12px 14px;border-radius:var(--r-card);margin-bottom:16px;font-size:14px;line-height:22px}
.flash--ok{background:var(--ok-bg);color:var(--ok)}
.flash--bad{background:var(--bad-bg);color:var(--bad)}
.flash--wait{background:var(--warn-bg);color:var(--warn)}
.state{display:inline-flex;align-items:center;gap:6px;height:28px;padding:0 12px;border-radius:var(--r-pill);font:700 13px/1 var(--f-text)}
.state--on{background:var(--ok-bg);color:var(--ok)}
.state--off{background:var(--bad-bg);color:var(--bad)}
.switch-row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.pager{display:flex;gap:8px;justify-content:center;margin-top:12px}
.thumb{width:44px;height:44px;border-radius:22%;object-fit:cover;background:var(--bg)}
details.more-box summary{cursor:pointer;color:var(--primary);font-weight:600;list-style:none}
details.more-box summary::-webkit-details-marker{display:none}
.hint-box{color:var(--muted);font-size:13px;line-height:20px}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px}
.kpis--flat{margin:16px 0 0}
.kpis--flat .kpi{box-shadow:none;background:var(--bg)}
.codes-out{width:100%;padding:12px 14px;border:1px solid var(--line);border-radius:var(--r-field);background:var(--bg);
  font:600 15px/26px ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--ink);resize:vertical}
.grow-input{flex:1;min-width:160px;height:44px;padding:0 12px;border:1px solid var(--line);border-radius:12px;background:var(--surface)}
.grow-select{height:44px;padding:0 10px;border:1px solid var(--line);border-radius:12px;background:var(--surface);font:inherit}
.tbl td code{word-break:break-all}
.tbl summary{white-space:nowrap;cursor:pointer}
.logo-preview{display:inline-block;padding:14px 18px;border-radius:14px;background:#15110E}
.logo-preview img{display:block;height:56px;width:auto;max-width:100%}
/* ---- v2: the panel in the store's new look (no scripts here: every effect is CSS) ---- */
.adm-bar{background:color-mix(in srgb,var(--bg) 90%,transparent);-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px)}
.adm-bar .brand__mark{background:linear-gradient(140deg,#F3C07E,var(--primary));color:var(--on-primary)}
.adm-bar .brand__mark .ic{width:20px;height:20px}
.adm-title{font-size:26px;line-height:38px}
.kpis--home{grid-template-columns:repeat(3,minmax(0,1fr))}
.kpi{--bw:1px;position:relative;isolation:isolate;overflow:hidden;border:1px solid var(--line);border-radius:18px;padding:14px 14px 12px}
.kpi small{display:block;font-size:12.5px;line-height:18px}
.kpi b{font-size:19px;line-height:28px}
.kpis--home .kpi:first-child{grid-column:1/-1;overflow:visible;padding:20px 18px;border-color:var(--line-2);
  background:radial-gradient(130% 130% at 100% 0%,#43301F 0%,#271D16 55%,var(--surface) 100%)}
.kpi>.fx-dots{-webkit-mask-image:radial-gradient(ellipse 60% 100% at 0% 50%,#000,transparent 75%);
  mask-image:radial-gradient(ellipse 60% 100% at 0% 50%,#000,transparent 75%)}
.kpis--home .kpi:first-child>*:not(.fx-dots):not(.fx-beam){position:relative;z-index:1}
.kpis--home .kpi:first-child small{color:#E6C3A5;font-size:14px}
.kpis--home .kpi:first-child b{font:700 34px/46px var(--f-num)}
.group{display:flex;align-items:center;gap:10px;font:600 13.5px/20px var(--f-head);color:var(--ink-2)}
.group::after{content:"";flex:1;height:1px;background:var(--line)}
.tile{border:1px solid var(--line);border-radius:18px;min-height:118px}
.tile:hover{border-color:color-mix(in srgb,var(--primary) 55%,var(--line));box-shadow:0 0 0 3px var(--primary-tint),var(--shadow-lift)}
.tile b{font-family:var(--f-head)}
.tile--warn{border-color:color-mix(in srgb,var(--bad) 45%,var(--line))}
.panel{border:1px solid var(--line);border-radius:20px;padding:18px}
.panel h2{display:flex;align-items:center;gap:8px;font-family:var(--f-head)}
.panel h2::before{content:"";flex:none;width:8px;height:8px;border-radius:50%;background:var(--primary);box-shadow:0 0 0 4px var(--primary-tint)}
.tbl thead th{background:var(--sunk)}
.tbl thead th:first-child{border-start-start-radius:10px;border-end-start-radius:10px}
.tbl thead th:last-child{border-start-end-radius:10px;border-end-end-radius:10px}
.tbl tbody tr:hover td{background:color-mix(in srgb,var(--sunk) 55%,transparent)}
input[type=file]{color:var(--muted);font:500 13px/1 var(--f-text);max-width:100%}
input[type=file]::file-selector-button{margin-inline-end:10px;height:36px;padding:0 14px;border-radius:10px;border:1px solid var(--line-2);
  background:var(--sunk);color:var(--ink);font:600 13px/1 var(--f-text);cursor:pointer}
input[type=file]::file-selector-button:hover{border-color:var(--primary);color:var(--primary)}
.cust-head{display:flex;align-items:center;gap:14px;margin:-4px 0 16px}
.cust-face{display:grid;place-items:center;flex:none;width:64px;height:64px;border-radius:50%;object-fit:cover;background:var(--sunk);
  box-shadow:0 0 0 2px var(--bg),0 0 0 4px color-mix(in srgb,var(--primary) 60%,transparent)}
.cust-face--none{background:var(--primary-tint);color:var(--primary);font:700 24px/1 var(--f-head)}
.cust-head div{display:grid;min-width:0}
.cust-head b{font:700 18px/26px var(--f-head);overflow-wrap:anywhere}
.cust-head small{color:var(--muted);font-size:13px;line-height:20px;justify-self:start}
@media (min-width:640px){
  .kpis--home{grid-template-columns:minmax(0,1.6fr) repeat(3,minmax(0,1fr))}
  .kpis--home .kpi:first-child{grid-column:auto}
}

/* ---- «لافتات الرئيسية» (admin_banners): the list as cards, and the preview in the store's own styles ---- */
.state--wait{background:var(--warn-bg);color:var(--warn)}
.bn-thumb{display:grid;place-items:center;flex:none;width:112px;aspect-ratio:2/1;border-radius:10px;object-fit:cover;background:var(--surface);font-size:22px}
.bn-now{display:flex;align-items:center;gap:12px}
.bn-list{display:grid;gap:12px;margin:0;padding:0;list-style:none}
.bn-item{display:grid;gap:12px;padding:14px;border:1px solid var(--line);border-radius:16px;background:var(--bg)}
.bn-item__top{display:flex;align-items:flex-start;gap:12px}
.bn-item__what{display:grid;gap:2px;min-width:0;flex:1;justify-items:start}
.bn-item__what b{font-size:15px;line-height:23px;overflow-wrap:anywhere}
.bn-item__meta{display:flex;flex-wrap:wrap;align-items:flex-start;justify-content:space-between;gap:8px 16px}
.bn-state{display:grid;gap:4px;justify-items:start}
.bn-taps{color:var(--muted);font-size:13px;line-height:28px}
.bn-taps b{color:var(--ink)}
.bn-kind{display:inline-block;padding:0 8px;border-radius:var(--r-pill);background:var(--sunk);color:var(--muted);font-size:12px;line-height:20px}
.bn-sub{display:block;color:var(--ink-2);font-size:13px;line-height:20px}
.bn-link{display:block;color:var(--muted);font:500 12px/18px ui-monospace,SFMono-Regular,Menlo,monospace;word-break:break-all}
.bn-note{display:block;color:var(--warn);font-size:12.5px;line-height:18px}
.bn-acts{display:flex;flex-wrap:wrap;gap:6px}
.bn-open{margin-top:12px}
.bn-open a{color:var(--primary);font-weight:700;text-decoration:underline;text-underline-offset:3px}
.bn-preview .promos{margin:0}
.bn-preview .promos__row{margin:0;padding:0 0 4px;-webkit-mask-image:none;mask-image:none}
.bn-preview .notice{margin-top:12px;border:1px solid rgba(240,181,96,.28);border-radius:12px}
/* ---- «التقييمات» (admin_ratings) ---- */
.rt-stars{color:var(--gold);font-size:17px;line-height:22px;letter-spacing:1px}
.rt-bars{display:grid;gap:8px}
.rt-bar{display:grid;grid-template-columns:34px minmax(0,1fr) 52px;align-items:center;gap:10px;font-size:13px}
.rt-bar span{color:var(--gold);font-weight:700}
.rt-bar i{display:block;height:10px;border-radius:var(--r-pill);background:var(--sunk);overflow:hidden}
.rt-bar i b{display:block;height:100%;border-radius:inherit;background:var(--gold)}
.rt-bar small{color:var(--muted);text-align:end;font-variant-numeric:tabular-nums}
.tbl .state{white-space:nowrap}
.rt-low{color:var(--bad);font-weight:700}
.bn-item.rt-item{grid-template-columns:minmax(0,1fr)}
.rt-item--low{border-color:rgba(255,143,126,.35)}
.rt-note{margin:0;padding:10px 12px;border-inline-start:3px solid var(--warn);border-radius:10px;background:var(--surface);
  color:var(--ink);font-size:14px;line-height:22px;white-space:pre-wrap;overflow-wrap:anywhere}
.rt-open{justify-self:start;color:var(--primary);font-size:13px;font-weight:700;text-decoration:underline;text-underline-offset:3px}
@media (min-width:760px){
  .bn-item{grid-template-columns:minmax(0,1fr) auto;align-items:start}
  .bn-acts{grid-column:2;grid-row:1 / span 2;justify-content:flex-end;max-width:330px}
}
"""

ADMIN_CSS_VERSION = hashlib.sha1(ADMIN_CSS.encode()).hexdigest()[:10]

# The panel's pages, in the same groups as the bot's owner panel.
TILES = [
    ("الأرقام", [
        ("/admin/stats", "📊", "الإحصائيات", "المبيعات والربح والتقرير اليومي", "bolt"),
        ("/admin/provider", "💳", "رصيدي عند المزود", "الرصيد والتحقق من المعلّقة", "wallet"),
    ]),
    ("العملاء والأرصدة", [
        ("/admin/credit", "💰", "شحن رصيد عميل", "يتأكد من البوت قبل التنفيذ", "plus"),
        ("/admin/debit", "➖", "خصم من عميل", "يتأكد من البوت قبل التنفيذ", "wallet"),
        ("/admin/customers", "👥", "العملاء", "القائمة وبطاقة كل عميل", "user"),
        ("/admin/find", "👤", "إدارة عميل", "ابحث بالآيدي", "search"),
        ("/admin/banned", "⛔", "العملاء المحظورين", "وفك الحظر", "lock"),
        ("/admin/invoices", "🧾", "فواتير العملاء", "أعلى 10 بالفواتير", "card"),
        ("/admin/transfers", "🔄", "التحويل بين العملاء", "التشغيل والقرارات", "send"),
        ("/admin/blocked", "🚫", "آيديات محظورة", "آيديات لاعبين ممنوعة", "shield"),
    ]),
    ("المنتجات والأسعار", [
        ("/admin/products", "🧩", "المنتجات المعروضة", "الإظهار والأسماء", "apps"),
        ("/admin/margin", "📈", "نسبة الربح", "النسبة الدائمة", "bolt"),
        ("/admin/prices", "🎯", "أسعار المنتجات", "السعر الثابت وقبل الخصم", "coin"),
        ("/admin/pack-images", "🖼️", "صور الباقات", "صورة لكل باقة من المزود", "apps"),
        ("/admin/own", "📦", "منتجاتي", "أكواد وتسليم يدوي", "box"),
        ("/admin/showcase", "🗂️", "ترتيب وعرض المتجر", "الترتيب والوصف وشكل الباقات", "apps"),
        ("/admin/verify", "🧾", "التحقق من الإيصالات", "الإعدادات والبحث والمحظورين", "receipt"),
        ("/admin/verify/log", "📜", "سجل التحقق", "مين تحقق من أي إيصال", "receipt"),
        ("/admin/name-check", "🔍", "تحقق اسم اللاعب", "لكل قسم", "search"),
    ]),
    ("الطلبات", [
        ("/admin/open-orders", "📋", "الطلبات المعلّقة", "اللي ما اكتملت", "box"),
        ("/admin/order", "🔎", "بحث عن طلب", "برقم الطلب", "search"),
        ("/admin/ratings", "⭐", "التقييمات", "تقييمات العملاء وملاحظاتهم", "star"),
    ]),
    ("الدفع والمتجر", [
        ("/admin/payments", "💳", "الدفع الإلكتروني", "البطاقة وبرق وSTC Bank والفواتير", "card"),
        ("/admin/store", "🛍️", "المتجر على الموقع", "الفتح والإغلاق وصور الألعاب", "bag"),
        ("/admin/banners", "🪧", "لافتات الرئيسية", "العروض والتنبيهات في الموقع", "flame"),
        ("/admin/redeem", "🎟️", "شحن أكواد UC", "التشغيل والحدود والعمليات", "ticket"),
        ("/admin/logo", "🏷️", "شعار المتجر", "فوق يمين الموقع بدل الاسم", "bag"),
    ]),
    ("النظام", [
        ("/admin/maintenance", "🛠️", "الصيانة", "إيقاف البيع مؤقتاً", "lock"),
        ("/admin/logs", "📜", "سجل المالك", "كل اللي تغيّر", "box"),
    ]),
]

FLASH = {
    "saved": ("ok", "تم الحفظ."),
    "on": ("ok", "تم التشغيل."),
    "off": ("ok", "تم الإيقاف."),
    "bad": ("bad", "قيمة غير صالحة."),
    "notfound": ("bad", "غير موجود."),
    "way_bad": ("bad", "اكتب رقم جوال سعودي (05xxxxxxxx) أو آيبان سعودي (SA)، واسم صاحب الحساب."),
    "resent": ("ok", "أرسلناها لك في البوت."),
    "csrf": ("bad", "انتهت صلاحية الصفحة. حدّثها وحاول مرة ثانية."),
    "provider": ("bad", "تعذّر الاتصال بالمزود الحين، جرّب بعد شوي."),
    "image": ("ok", "تم رفع الصورة."),
    "image_del": ("ok", "انحذفت الصورة."),
    "image_bad": ("bad", "الصورة لازم تكون PNG أو JPG أو WebP، وحجمها 8 ميجا أو أقل."),
    "blocked": ("ok", "انحظر الآيدي."),
    "exists": ("bad", "موجود من قبل."),
    "unblocked": ("ok", "انفك حظر الآيدي."),
    "recheck": ("ok", "تم التحقق من الطلبات المعلّقة."),
    "own_added": ("ok", "انضاف المنتج."),
    "own_deleted": ("ok", "انحذف المنتج."),
    "codes": ("ok", "انضافت الأكواد. المكرر ما ينضاف مرتين."),
    "codes_none": ("bad", "ما انضاف شي: الأكواد فاضية أو موجودة من قبل."),
    "code_deleted": ("ok", "انحذف الكود."),
    "code_used": ("bad", "ما ينحذف: الكود انباع أو مو موجود."),
    "codes_made": ("ok", "تم توليد الأكواد."),
    "code_busy": ("bad", "ما تغيّر شي: الكود انستخدم أو حالته تغيّرت."),
    "code_stopped": ("ok", "انوقف الكود، ما يقدر أحد يستخدمه."),
    "code_started": ("ok", "رجع الكود يشتغل."),
    "moved": ("ok", "تم الترتيب."),
    "order_reset": ("ok", "رجع الترتيب التلقائي."),
    "desc_saved": ("ok", "انحفظ الوصف."),
    "visitor_unblocked": ("ok", "انفك الحظر عن الزائر."),
    "banner_saved": ("ok", "انحفظت اللافتة."),
    "banner_deleted": ("ok", "انحذفت اللافتة."),
    "banner_full": ("bad", "وصلت الحد: 10 لافتات. احذف وحدة قديمة أول."),
    "banner_link": ("bad", "الرابط لازم يكون صفحة من المتجر تبدأ بـ / أو رابط يبدأ بـ https://"),
    "banner_dates": ("bad", "تاريخ النهاية لازم يكون بعد البداية."),
    "banner_empty": ("bad", "العرض يحتاج صورة أو عنوان، والتنبيه يحتاج عنوان."),
}


def shell(title: str, body: str, *, signed_in: bool = True, csrf: str = "", home: bool = False,
          refresh: int | None = None, flash: str = "", back: tuple[str, str] = ("/admin", "لوحة المالك")) -> str:
    back = "" if home or not signed_in else (
        f'<a class="back" href="{esc(back[0])}">{icon("chevron")}{esc(back[1])}</a>')
    logout = (f'<form method="post" action="/admin/logout" class="inline"><input type="hidden" name="csrf" '
              f'value="{esc(csrf)}"><button class="btn btn--sm" type="submit">{icon("logout")}خروج</button></form>'
              if signed_in else "")
    meta = f'<meta http-equiv="refresh" content="{refresh}">' if refresh else ""
    note = ""
    if flash in FLASH:
        tone, text = FLASH[flash]
        note = f'<div class="flash flash--{tone}" role="status">{esc(text)}</div>'
    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow">
<meta name="referrer" content="same-origin">
{meta}
<title>{esc(title)} | لوحة المالك</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=Readex+Pro:wght@500;600;700&display=swap">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/s/app.css?v={ASSET_VERSION}">
<link rel="stylesheet" href="/s/admin.css?v={ADMIN_CSS_VERSION}">
</head>
<body>
<header class="adm-bar"><div class="wrap bar__in">
  <a class="brand" href="/admin"><span class="brand__mark">{icon("shield")}</span><span>لوحة المالك</span></a>
  <div class="bar__end">{logout}</div>
</div></header>
<main class="wrap">{back}<h1 class="adm-title">{esc(title)}</h1>{note}{body}</main>
</body>
</html>"""


def home(kpis: list[tuple[str, str]], maintenance: bool, csrf: str, flash: str = "") -> str:
    # the first figure (the sales) is the big cell of a Bento Grid, over copper dots, a beam running round it
    k = "".join(f'<div class="kpi">{FX_DOTS + FX_BEAM if i == 0 else ""}<small>{esc(a)}</small><b>{esc(b)}</b></div>'
                for i, (a, b) in enumerate(kpis))
    groups = ""
    for title, items in TILES:
        cells = ""
        for href, _emoji, name, sub, ic in items:
            warn = " tile--warn" if href == "/admin/maintenance" and maintenance else ""
            sub_text = "🔴 الصيانة شغّالة الحين" if warn else sub
            cells += (f'<li><a class="tile{warn}" href="{href}"><span class="tile__ic">{icon(ic)}</span>'
                      f'<b>{esc(name)}</b><small>{esc(sub_text)}</small></a></li>')
        groups += f'<p class="group">{esc(title)}</p><ul class="tiles" role="list">{cells}</ul>'
    body = f'<p class="adm-sub">آخر 24 ساعة</p><div class="kpis kpis--home">{k}</div>{groups}'
    return shell("لوحة المالك", body, csrf=csrf, home=True, flash=flash)


def panel(title: str, inner: str) -> str:
    head = f"<h2>{esc(title)}</h2>" if title else ""
    return f'<section class="panel">{head}{inner}</section>'


def table(headers: list[str], rows: list[list[str]], empty: str = "ما فيه بيانات.") -> str:
    """Cells are HTML that the caller already escaped."""
    if not rows:
        return f'<p class="muted">{esc(empty)}</p>'
    head = ("<thead><tr>" + "".join(f"<th>{esc(h)}</th>" for h in headers) + "</tr></thead>"
            if any(headers) else "")
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tbl-wrap"><table class="tbl">{head}<tbody>{body}</tbody></table></div>'


def post(action: str, csrf: str, label: str, *, fields: dict | None = None, style: str = "",
         size: str = "btn--xs", extra: str = "") -> str:
    """A one-button form (hidden fields + submit)."""
    hidden = "".join(f'<input type="hidden" name="{esc(k)}" value="{esc(v)}">' for k, v in (fields or {}).items())
    return (f'<form method="post" action="{esc(action)}" class="inline">'
            f'<input type="hidden" name="csrf" value="{esc(csrf)}">{hidden}{extra}'
            f'<button class="btn {size} {style}" type="submit">{label}</button></form>')


def switch(action: str, csrf: str, on: bool, what: str) -> str:
    state = ('<span class="state state--on">🟢 شغّال</span>' if on
             else '<span class="state state--off">🔴 متوقف</span>')
    button = post(action, csrf, ("إيقاف " if on else "تشغيل ") + what, fields={"on": "0" if on else "1"},
                  style="btn--danger" if on else "btn--ok", size="btn--sm")
    return f'<div class="switch-row"><div><b>{esc(what)}</b> {state}</div>{button}</div>'


def field(name: str, label: str, *, value: str = "", placeholder: str = "", inputmode: str = "",
          type_: str = "text", required: bool = True, ltr: bool = False) -> str:
    mode = f' inputmode="{inputmode}"' if inputmode else ""
    direction = ' dir="ltr"' if ltr else ' dir="auto"'
    req = " required" if required else ""
    return (f'<label class="field"><span>{esc(label)}</span><input name="{esc(name)}" type="{type_}"'
            f' value="{esc(value)}" placeholder="{esc(placeholder)}"{mode}{direction}{req} autocomplete="off"></label>')


def form(action: str, csrf: str, inner: str, button: str, *, style: str = "btn--primary",
         multipart: bool = False) -> str:
    enc = ' enctype="multipart/form-data"' if multipart else ""
    return (f'<form method="post" action="{esc(action)}" class="form"{enc}>'
            f'<input type="hidden" name="csrf" value="{esc(csrf)}">{inner}'
            f'<button class="btn {style}" type="submit">{button}</button></form>')


def pager(base: str, page: int, pages: int) -> str:
    if pages <= 1:
        return ""
    prev = (f'<a class="btn btn--sm" href="{base}?page={page - 1}">السابق</a>' if page > 0 else "")
    nxt = (f'<a class="btn btn--sm" href="{base}?page={page + 1}">التالي</a>' if page + 1 < pages else "")
    return f'<div class="pager">{prev}<span class="muted" style="align-self:center">صفحة {page + 1} من {pages}</span>{nxt}</div>'


def login(step: str, tg: str = "", error: str = "", tg_login: bool = False) -> str:
    err = f'<p class="form-error" role="alert">{esc(error)}</p>' if error else ""
    if step == "code":
        inner = (f'<input type="hidden" name="tg" value="{esc(tg)}">'
                 f'<p class="muted">إذا الآيدي لمالك، وصلك كود في البوت.</p>'
                 + field("code", "الكود", placeholder="000000", inputmode="numeric", ltr=True) + err)
        box = form("/admin/login/verify", "", inner, "دخول")
    else:
        inner = (field("tg", "آيدي تيليجرام حق المالك", placeholder="123456789", inputmode="numeric", ltr=True)
                 + err)
        box = form("/admin/login", "", inner, "أرسل الكود للبوت")
    quick = ('<a class="btn btn--tg btn--block" href="/auth/telegram/start?to=admin">'
             f'{icon("send")}دخول عبر تيليجرام</a><p class="or"><span>أو بكود يوصلك في البوت</span></p>'
             if tg_login and step != "code" else "")
    body = panel("", '<p class="muted" style="margin-bottom:16px">الدخول للمالك بس، '
                     'والجلسة تنتهي بعد 12 ساعة.</p>' + quick + box)
    return shell("دخول لوحة المالك", body, signed_in=False)
