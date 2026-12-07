"""Stylesheet and script of the web store, served from /s/app.css and /s/app.js
(no inline scripts, so the pages run under a strict Content-Security-Policy).
Tokens follow the store's design decisions: one action color, neutral greys,
Readex Pro for headings and numbers, IBM Plex Sans Arabic for text."""

APP_CSS = r"""
:root{
  --bg:#F5F6F8;--surface:#FFFFFF;--ink:#0E1116;--ink-2:#3D4451;--muted:#5B6472;--line:#E4E7EC;
  --primary:#C2410C;--primary-press:#9A3412;--primary-tint:#FFF1EA;--gold:#FFB020;
  --ok:#067647;--ok-bg:#E7F6EE;--warn:#B54708;--warn-bg:#FEF3E2;--bad:#B42318;--bad-bg:#FEECEB;
  --r-field:10px;--r-btn:14px;--r-card:16px;--r-pill:999px;
  --shadow:0 1px 2px rgba(16,24,40,.06),0 4px 12px rgba(16,24,40,.06);
  --shadow-bar:0 -1px 0 rgba(16,24,40,.06),0 -8px 24px rgba(16,24,40,.06);
  --f-text:"IBM Plex Sans Arabic",system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;
  --f-head:"Readex Pro","IBM Plex Sans Arabic",system-ui,sans-serif;
  --ease:cubic-bezier(.2,.8,.2,1);
  --wrap:560px;--tabbar:68px;
}
*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-padding-top:72px}
body{margin:0;background:var(--bg);color:var(--ink);font:400 16px/26px var(--f-text);
  padding-bottom:calc(var(--tabbar) + env(safe-area-inset-bottom));-webkit-tap-highlight-color:transparent}
a{color:inherit;text-decoration:none}
img{display:block;max-width:100%}
button,input,select{font:inherit;color:inherit}
h1,h2,h3{font-family:var(--f-head);margin:0;letter-spacing:-.01em}
p{margin:0}
[hidden]{display:none!important}
:focus-visible{outline:3px solid color-mix(in srgb,var(--primary) 45%,transparent);outline-offset:2px;border-radius:8px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.ic{width:22px;height:22px;flex:none}
.flip{transform:scaleX(-1)}
.wrap{width:100%;max-width:var(--wrap);margin:0 auto;padding:0 16px}
.muted{color:var(--muted)}
.num{font-family:var(--f-head);font-variant-numeric:tabular-nums}

/* top bar */
.bar{position:sticky;top:0;z-index:20;background:color-mix(in srgb,var(--surface) 92%,transparent);
  backdrop-filter:saturate(1.4) blur(10px);-webkit-backdrop-filter:saturate(1.4) blur(10px);border-bottom:1px solid var(--line)}
.bar__in{display:flex;align-items:center;justify-content:space-between;gap:12px;height:60px}
.brand{display:flex;align-items:center;gap:10px;font:700 18px/1 var(--f-head)}
.brand__mark{display:grid;place-items:center;width:36px;height:36px;border-radius:11px;background:var(--ink);color:#fff;font:700 14px/1 var(--f-head);letter-spacing:.02em}
.bar__end{display:flex;align-items:center;gap:8px}
.pill{display:inline-flex;align-items:center;gap:6px;height:38px;padding:0 14px;border-radius:var(--r-pill);
  border:1px solid var(--line);background:var(--surface);font:600 14px/1 var(--f-head)}
.pill .ic{width:18px;height:18px;color:var(--primary)}
.iconbtn{position:relative;display:grid;place-items:center;width:40px;height:40px;border-radius:12px;border:1px solid var(--line);background:var(--surface)}
.iconbtn .ic{width:20px;height:20px}
.count{position:absolute;top:-6px;inset-inline-start:-6px;min-width:20px;height:20px;padding:0 6px;border-radius:var(--r-pill);
  background:var(--primary);color:#fff;font:700 12px/20px var(--f-head);text-align:center;border:2px solid var(--surface)}

/* bottom tabs */
.tabbar{position:fixed;inset-inline:0;bottom:0;z-index:30;display:flex;justify-content:space-around;
  height:calc(var(--tabbar) + env(safe-area-inset-bottom));padding:6px 8px env(safe-area-inset-bottom);
  background:var(--surface);box-shadow:var(--shadow-bar)}
.tab{position:relative;flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;
  color:var(--muted);font:500 12px/18px var(--f-text);border-radius:12px}
.tab .ic{width:24px;height:24px}
.tab[aria-current=page]{color:var(--primary);font-weight:700}
.tab[aria-current=page]::before{content:"";position:absolute;top:-6px;width:28px;height:3px;border-radius:0 0 3px 3px;background:var(--primary)}
.tab .count{top:2px;inset-inline-start:calc(50% + 4px)}

/* buttons */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:52px;padding:0 20px;border-radius:var(--r-btn);
  border:1px solid var(--line);background:var(--surface);color:var(--ink);font:700 16px/1 var(--f-text);cursor:pointer;
  transition:transform .15s var(--ease),background-color .15s}
.btn:active{transform:scale(.98)}
.btn--primary{background:var(--primary);border-color:var(--primary);color:#fff}
.btn--primary:hover{background:var(--primary-press)}
.btn--quiet{background:none;border-color:transparent;color:var(--primary)}
.btn--block{display:flex;width:100%}
.btn--sm{height:40px;padding:0 16px;font-size:14px;border-radius:12px}
.btn:disabled{opacity:.45;pointer-events:none}
.btn.busy{pointer-events:none;opacity:.7}
.btn.busy::after{content:"";width:16px;height:16px;border-radius:50%;border:2px solid currentColor;border-inline-end-color:transparent;animation:spin .7s linear infinite}

/* fields */
.field{display:grid;gap:6px;font:600 14px/22px var(--f-text)}
.field input,.field select{height:52px;width:100%;padding:0 14px;border:1px solid var(--line);border-radius:var(--r-field);
  background:var(--surface);font:500 16px/1 var(--f-text);transition:border-color .15s,box-shadow .15s}
.field input:focus,.field select:focus{outline:none;border-color:var(--primary);box-shadow:0 0 0 3px var(--primary-tint)}
.field input::placeholder{color:#98A2B3}
.hint{display:flex;gap:6px;align-items:flex-start;color:var(--muted);font-size:14px;line-height:22px}
.hint .ic{width:18px;height:18px;margin-top:2px}
.form-error{color:var(--bad);font-size:14px;line-height:22px;min-height:0}
.form-error:empty{display:none}

/* sections */
.sec{margin-top:32px}
.head{display:flex;align-items:center;justify-content:space-between;margin-bottom:12px}
.head h2{font-size:19px;line-height:28px}
.more{display:inline-flex;align-items:center;gap:2px;color:var(--primary);font:600 14px/1 var(--f-text)}
.more .ic{width:18px;height:18px}
.page{padding-top:16px;padding-bottom:32px}
.page__title{font-size:24px;line-height:32px;margin-bottom:16px}
.back{display:inline-flex;align-items:center;gap:4px;color:var(--muted);font:500 14px/22px var(--f-text);margin-bottom:12px}
.back .ic{width:18px;height:18px}

/* game icon (app style) */
.app-ic{position:relative;display:grid;place-items:center;width:64px;height:64px;border-radius:22%;overflow:hidden;
  background:var(--c,#334155);color:#fff;font:700 20px/1 var(--f-head);letter-spacing:.02em;flex:none;
  box-shadow:inset 0 0 0 1px rgba(255,255,255,.12)}
.app-ic::after{content:"";position:absolute;inset:0;background:radial-gradient(120% 80% at 100% 0,rgba(255,255,255,.22),transparent 55%)}
.app-ic img{width:100%;height:100%;object-fit:cover}
.app-ic--sm{width:52px;height:52px;font-size:16px}
.app-ic--lg{width:88px;height:88px;font-size:28px}

/* home */
.hello{padding-top:20px}
.display{font-size:30px;line-height:38px;font-weight:700;margin-top:2px}
.search{display:flex;align-items:center;gap:10px;height:52px;margin-top:16px;padding:0 14px;border-radius:var(--r-btn);
  background:var(--surface);border:1px solid var(--line)}
.search .ic{color:var(--muted)}
.search input{flex:1;min-width:0;border:0;outline:0;background:none;font-size:16px}
.badge{display:inline-flex;align-items:center;gap:4px;height:24px;padding:0 10px;border-radius:var(--r-pill);font:700 12px/1 var(--f-text)}
.badge .ic{width:14px;height:14px}
.badge--gold{background:var(--gold);color:var(--ink)}
.badge--ok{background:var(--ok-bg);color:var(--ok)}
.badge--wait{background:var(--warn-bg);color:var(--warn)}
.badge--bad{background:var(--bad-bg);color:var(--bad)}
.app-ic{transition:transform .15s var(--ease)}
.rows{list-style:none;margin:0;padding:0 16px;background:var(--surface);border-radius:var(--r-card);box-shadow:var(--shadow)}
.row{display:grid;grid-template-columns:auto 1fr auto;gap:12px;align-items:center;padding:12px 0}
.rows li+li .row{border-top:1px solid var(--line)}
.row__t{display:grid;min-width:0}
.row__t b{font:600 16px/24px var(--f-head);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.row__t small{color:var(--muted);font-size:13px;line-height:20px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.price-pill{display:inline-flex;align-items:center;height:34px;padding:0 14px;border-radius:var(--r-pill);background:var(--primary-tint);
  color:var(--primary);font:700 14px/1 var(--f-head);font-variant-numeric:tabular-nums;white-space:nowrap}
.trust{display:grid;grid-template-columns:repeat(3,1fr);margin-top:32px;padding:16px 8px;border-radius:var(--r-card);background:var(--surface);
  border:1px solid var(--line);list-style:none}
.trust li{display:grid;justify-items:center;gap:4px;text-align:center;font:600 13px/18px var(--f-text);padding:0 4px}
.trust li+li{border-inline-start:1px solid var(--line)}
.trust .ic{color:var(--primary)}
.trust small{color:var(--muted);font-weight:400;font-size:12px}

/* game cards: a tall picture over the name, three to a row */
.tiles{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;list-style:none;margin:0;padding:0}
.tile{display:flex;flex-direction:column;height:100%;border-radius:16px;overflow:hidden;background:#0A1A36;color:#fff;
  box-shadow:0 6px 18px rgba(10,26,54,.18);transition:transform .15s var(--ease)}
.tile:active{transform:scale(.97)}
.tile__art{position:relative;display:grid;place-items:center;aspect-ratio:3/4;margin:6px 6px 0;border-radius:12px;overflow:hidden;
  background:radial-gradient(120% 90% at 50% 0,var(--c),#06101F 78%)}
.tile__art::after{content:"";position:absolute;inset:0;border-radius:12px;padding:1.5px;pointer-events:none;
  background:linear-gradient(140deg,#F5B83D,rgba(245,184,61,0) 38%,rgba(59,140,255,0) 62%,#3B8CFF);
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude}
.tile__art img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.tile__mark{font:800 28px/1 var(--f-head);letter-spacing:.04em;text-shadow:0 2px 12px rgba(0,0,0,.35)}
.tile__name{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:44px;
  padding:10px 10px 12px;font:700 14px/20px var(--f-head);text-align:start}
@media (min-width:720px){.tiles{grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}}


/* game page */
.game-hero{display:flex;align-items:center;gap:16px;margin-bottom:24px}
.game-hero h1{font-size:24px;line-height:32px}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.tag{display:inline-flex;align-items:center;gap:4px;height:26px;padding:0 10px;border-radius:var(--r-pill);background:var(--surface);
  border:1px solid var(--line);color:var(--ink-2);font:500 12px/1 var(--f-text)}
.tag .ic{width:14px;height:14px;color:var(--primary)}
.step{margin-bottom:24px}
.step__t{display:flex;align-items:center;gap:10px;font-size:17px;line-height:26px;margin-bottom:12px}
.step__n{display:grid;place-items:center;width:26px;height:26px;border-radius:50%;background:var(--ink);color:#fff;font:700 13px/1 var(--f-head)}
.packs{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
.pack{position:relative;display:grid;gap:2px;padding:14px 14px 12px;border-radius:var(--r-card);background:var(--surface);
  border:1.5px solid var(--line);cursor:pointer;transition:border-color .15s,background-color .15s,transform .15s var(--ease)}
.pack:active{transform:scale(.98)}
.pack input{position:absolute;opacity:0;pointer-events:none}
.pack__coin{width:28px;height:28px;margin-bottom:6px;border-radius:50%;display:grid;place-items:center;background:var(--gold);color:var(--ink);
  box-shadow:inset 0 -2px 0 rgba(0,0,0,.12)}
.pack__coin .ic{width:18px;height:18px}
.pack__amt{font:700 24px/30px var(--f-head);font-variant-numeric:tabular-nums}
.pack__unit{color:var(--muted);font-size:13px;line-height:18px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pack__price{margin-top:8px;font:700 15px/22px var(--f-head);color:var(--ink);font-variant-numeric:tabular-nums}
.pack__check{position:absolute;top:10px;inset-inline-end:10px;display:grid;place-items:center;width:22px;height:22px;border-radius:50%;
  border:1.5px solid var(--line);color:#fff;background:var(--surface)}
.pack__check .ic{width:14px;height:14px;opacity:0}
.pack:has(input:checked){border-color:var(--primary);background:var(--primary-tint)}
.pack:has(input:checked) .pack__price{color:var(--primary)}
.pack:has(input:checked) .pack__check{background:var(--primary);border-color:var(--primary);animation:pop .25s var(--ease)}
.pack:has(input:checked) .pack__check .ic{opacity:1}
.pack:has(input:focus-visible){outline:3px solid color-mix(in srgb,var(--primary) 45%,transparent);outline-offset:2px}
.card{background:var(--surface);border-radius:var(--r-card);padding:16px;box-shadow:var(--shadow);display:grid;gap:14px}
/* the buy bar sits after the form and sticks above the tabs while the form scrolls,
   so it never covers the player ID field at the end */
.buybar{position:sticky;bottom:calc(var(--tabbar) + env(safe-area-inset-bottom));z-index:25;margin:8px -16px 0;
  padding:12px 16px;background:var(--surface);border-top:1px solid var(--line);box-shadow:var(--shadow-bar)}
.buybar__in{display:flex;align-items:center;gap:10px}
.buybar__sum{flex:1;min-width:0;display:grid}
.buybar__sum small{color:var(--muted);font-size:13px;line-height:18px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.buybar__sum b{font:700 20px/28px var(--f-head);font-variant-numeric:tabular-nums;white-space:nowrap}
.buybar .btn--primary{padding:0 18px;white-space:nowrap;flex:none}
.buybar .iconbtn{width:52px;height:52px;border-radius:var(--r-btn);flex:none}
.plus-dot{position:absolute;top:6px;inset-inline-start:8px;width:16px;height:16px;border-radius:50%;background:var(--primary);color:#fff;
  font:700 13px/16px var(--f-head);text-align:center}
.buy .field input{scroll-margin-bottom:180px;scroll-margin-top:80px}
.page:has(.buybar){padding-bottom:0}
@media (min-width:600px){.buybar{margin-inline:0;border-radius:var(--r-card) var(--r-card) 0 0;border:1px solid var(--line);border-bottom:0}}

/* cart */
.lines{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.line{display:flex;gap:12px;justify-content:space-between;padding:14px 16px;border-radius:var(--r-card);background:var(--surface);box-shadow:var(--shadow)}
.line--bad{box-shadow:inset 0 0 0 1.5px var(--bad)}
.line__main{display:grid;gap:2px;min-width:0}
.line__main b{font:600 16px/24px var(--f-head)}
.line__main small{color:var(--muted);font-size:13px;line-height:20px}
.line__main small.ok{color:var(--ok)}
.line__main small.bad{color:var(--bad)}
.line__end{display:grid;justify-items:end;align-content:space-between;gap:8px}
.line__end b{font:700 16px/24px var(--f-head);font-variant-numeric:tabular-nums;white-space:nowrap}
.x{display:grid;place-items:center;width:32px;height:32px;border-radius:10px;border:1px solid var(--line);background:var(--surface);color:var(--muted);cursor:pointer}
.x .ic{width:16px;height:16px}
.checkout{margin-top:16px}
.sum{display:flex;justify-content:space-between;align-items:baseline}
.sum b{font:700 22px/30px var(--f-head);font-variant-numeric:tabular-nums}
.sum--muted{color:var(--muted)}
.sum--muted b{font-size:16px;line-height:24px;color:var(--ink-2)}
.pay{border:0;margin:0;padding:0;display:grid;gap:10px}
.pay legend{font:600 14px/22px var(--f-text);margin-bottom:8px;padding:0}
.opt{display:flex;align-items:center;gap:12px;padding:14px;border-radius:var(--r-card);border:1.5px solid var(--line);background:var(--surface);cursor:pointer}
.opt input{width:20px;height:20px;accent-color:var(--primary);margin:0;flex:none}
.opt__t{display:grid;flex:1}
.opt__t b{font:600 15px/22px var(--f-text)}
.opt__t small{color:var(--muted);font-size:13px;line-height:20px}
.opt .ic{color:var(--ink-2)}
.opt:has(input:checked){border-color:var(--primary);background:var(--primary-tint)}
.opt:has(input:disabled){opacity:.5;cursor:default}
.secure{display:flex;justify-content:center;gap:6px;color:var(--muted);font-size:13px;line-height:20px}
.secure .ic{width:16px;height:16px}

/* auth */
.narrow{max-width:440px}
.auth{display:grid;gap:16px;padding:24px 20px;border-radius:20px;background:var(--surface);box-shadow:var(--shadow)}
.auth__ic{display:grid;place-items:center;width:56px;height:56px;border-radius:16px;background:var(--primary-tint);color:var(--primary)}
.auth__ic .ic{width:28px;height:28px}
.auth h1{font-size:24px;line-height:32px}
.auth form{display:grid;gap:14px}
.steps{list-style:none;margin:0;padding:0;display:grid;gap:10px;counter-reset:s}
.steps li{display:flex;gap:10px;align-items:flex-start;color:var(--ink-2);font-size:15px;line-height:24px}
.steps li::before{counter-increment:s;content:counter(s);flex:none;display:grid;place-items:center;width:24px;height:24px;border-radius:50%;
  background:var(--bg);border:1px solid var(--line);font:700 12px/1 var(--f-head);color:var(--ink)}
.btn--tg{background:#229ED9;border-color:#229ED9;color:#fff}
.btn--tg:hover{background:#1B86BA}
.or{display:flex;align-items:center;gap:10px;margin:16px 0;color:var(--muted);font-size:13px;line-height:20px}
.or::before,.or::after{content:"";flex:1;height:1px;background:var(--line)}
.code{letter-spacing:.5em;text-align:center;font:700 24px/1 var(--f-head)!important}

/* orders */
.orders{list-style:none;margin:0;padding:0;display:grid;gap:10px}
/* order cards (my orders, the receipt) */
.ocards{list-style:none;margin:0;padding:0;display:grid;gap:12px}
.ocard{padding:14px;border-radius:var(--r-card);background:var(--surface);box-shadow:var(--shadow)}
.ocard__head{display:flex;align-items:center;gap:12px}
.ocard__head .app-ic{width:48px;height:48px;border-radius:14px;flex:none;font-size:15px}
.ocard__title{flex:1;min-width:0;display:grid;gap:2px}
.ocard__title b{font:700 15px/22px var(--f-head);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ocard__title small{display:flex;align-items:center;gap:4px;color:var(--muted);font-size:12px;line-height:18px}
.ocard__title small .ic{width:14px;height:14px}
.ocard__rows{margin-top:12px;padding-top:10px;border-top:1px dashed var(--line);display:grid;gap:6px}
.ocard__row{display:flex;justify-content:space-between;gap:12px;font-size:14px;line-height:20px}
.ocard__row span{color:var(--muted);flex:none}
.ocard__row b{font-weight:600;text-align:end;word-break:break-all}
.ocard__note{display:flex;align-items:center;gap:6px;margin:10px 0 0;padding:8px 10px;border-radius:10px;
  background:var(--ok-bg);color:var(--ok);font-size:13px;line-height:18px}
.ocard__note .ic{width:16px;height:16px;flex:none}
.ocard__note--bad{background:var(--bad-bg);color:var(--bad)}
.ocard--link{cursor:pointer;transition:box-shadow .15s,transform .15s}
.ocard--link:hover{box-shadow:0 6px 22px rgba(0,0,0,.10)}
.ocard--link:active{transform:scale(.995)}
.ocard__open{display:flex;align-items:center;justify-content:center;gap:4px;margin-top:10px;padding-top:10px;
  border-top:1px solid var(--line);color:var(--primary);font:700 14px/20px var(--f-text);text-decoration:none}
.ocard__open .ic{width:18px;height:18px}
.more-orders{margin-top:14px}
.ocard__hint{margin:8px 0 0;color:var(--muted);font-size:13px;line-height:20px}
.ocard--skip{opacity:.75}
.ocard--skip .ocard__head{justify-content:space-between}
.codebox{display:flex;align-items:center;gap:10px;margin-top:10px;padding:10px 12px;border:1.5px dashed var(--primary);
  border-radius:12px;background:var(--primary-tint)}
.codebox__label{flex:none;font-size:12px;color:var(--muted)}
.codebox b{flex:1;min-width:0;font:700 15px/22px ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;word-break:break-all}
.copy{flex:none;display:inline-flex;align-items:center;gap:4px;height:32px;padding:0 10px;border:1px solid var(--line);
  border-radius:var(--r-pill);background:var(--surface);color:var(--ink);font:600 12px/1 var(--f-text);cursor:pointer}
.copy .ic{width:15px;height:15px}
.ocard__more{margin-top:10px}
.ocard__more summary{cursor:pointer;color:var(--muted);font-size:12px;line-height:18px}
.ocard__id{display:flex;align-items:center;gap:8px;margin-top:6px}
.ocard__id code{flex:1;min-width:0;font-size:12px;color:var(--muted);word-break:break-all}
/* receipt */
.rcpt{border-radius:var(--r-card);background:var(--surface);box-shadow:var(--shadow);overflow:hidden}
.rcpt__hero{padding:28px 20px 20px;text-align:center;background:linear-gradient(180deg,var(--primary-tint),var(--surface))}
.rcpt__hero--ok{background:linear-gradient(180deg,var(--ok-bg),var(--surface))}
.rcpt__hero--bad{background:linear-gradient(180deg,var(--bad-bg),var(--surface))}
.rcpt__check{display:inline-grid;place-items:center;width:72px;height:72px;border-radius:50%;background:var(--ink);color:#fff;
  box-shadow:0 8px 24px rgba(0,0,0,.18)}
.rcpt__hero--ok .rcpt__check{background:var(--ok)}
.rcpt__check .ic{width:36px;height:36px;stroke-width:2.4}
.rcpt__hero h1{margin:14px 0 4px;font:800 20px/30px var(--f-head)}
.rcpt__hero p{margin:0;color:var(--muted);font-size:14px;line-height:22px}
.rcpt__meta{display:flex;flex-wrap:wrap;justify-content:center;gap:8px 16px;padding:12px 16px 16px;color:var(--muted);font-size:13px}
.rcpt__meta span{display:inline-flex;align-items:center;gap:5px}
.rcpt__meta .ic{width:16px;height:16px}
.rcpt--sum{margin-top:16px;padding:6px 16px}
.rcpt__row{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid var(--line);font-size:14px}
.rcpt__row:last-child{border-bottom:0}
.rcpt__row span{color:var(--muted)}
.rcpt__method{display:inline-flex;align-items:center;gap:6px;font-weight:600}
.rcpt__method .ic{width:18px;height:18px}
.rcpt__total span{color:var(--ink);font:800 16px/24px var(--f-head)}
.rcpt__total b{font:800 18px/26px var(--f-head)}
.rcpt__actions{display:grid;gap:10px;margin-top:16px}
/* the payment did not go through */
.paybad{display:flex;align-items:center;gap:12px;margin:0 0 16px;padding:14px;border-radius:var(--r-card);
  background:var(--bad-bg);color:var(--bad)}
.paybad__ic{flex:none;display:grid;place-items:center;width:32px;height:32px;border-radius:50%;background:var(--bad);
  color:#fff;font:800 18px/1 var(--f-head)}
.paybad__txt{flex:1;min-width:0;display:grid;gap:2px}
.paybad__txt b{font:700 15px/22px var(--f-head)}
.paybad__txt small{color:var(--ink);opacity:.8;font-size:13px;line-height:20px}
.paybad .btn{flex:none}
/* top up with a code */
.redeem__hint{margin:0 0 10px;font-size:14px;line-height:22px}
.redeem__row{display:flex;gap:8px}
.redeem__row input{flex:1;min-width:0;height:48px;padding:0 14px;border:1.5px solid var(--line);border-radius:14px;
  background:var(--surface);color:var(--ink);font:600 16px/1 ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.04em;text-transform:uppercase}
.redeem__row input:focus{outline:none;border-color:var(--primary)}
.redeem__row input::placeholder{color:var(--muted);letter-spacing:.02em}
.redeem__row .btn{flex:none;height:48px;padding:0 22px}
.order{padding:14px 16px;border-radius:var(--r-card);background:var(--surface);box-shadow:var(--shadow)}
.order__top{display:flex;justify-content:space-between;gap:10px;align-items:center}
.order__top b{font:600 16px/24px var(--f-head)}
.order__meta{display:flex;justify-content:space-between;color:var(--muted);font-size:13px;line-height:20px;margin-top:2px}
.order__meta .num{color:var(--ink)}
.order details{margin-top:8px;border-top:1px solid var(--line);padding-top:8px}
.order summary{cursor:pointer;color:var(--primary);font:600 14px/22px var(--f-text);list-style:none}
.order summary::-webkit-details-marker{display:none}
.order dl{display:grid;gap:6px;margin:8px 0 0}
.order dl div{display:flex;justify-content:space-between;gap:12px;font-size:14px}
.order dt{color:var(--muted)}
.order dd{margin:0;text-align:end;word-break:break-all}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px}

/* account */
.wallet-card{position:relative;overflow:hidden;display:grid;gap:4px;padding:20px;border-radius:20px;background:var(--ink);color:#fff}
.wallet-card::after{content:"";position:absolute;width:200px;height:200px;border-radius:50%;inset-inline-end:-70px;bottom:-90px;background:var(--primary);opacity:.28}
.wallet-card>*{position:relative}
.wallet-card__label{opacity:.75;font-size:14px;display:flex;gap:6px;align-items:center}
.wallet-card__label .ic{width:18px;height:18px}
.wallet-card b{font:700 34px/44px var(--f-head);font-variant-numeric:tabular-nums}
.wallet-card small{opacity:.7;font-size:13px}
.wallet-card .btn{margin-top:12px;justify-self:start}
.ledger{list-style:none;margin:0;padding:0 16px;background:var(--surface);border-radius:var(--r-card);box-shadow:var(--shadow)}
.ledger li{display:grid;grid-template-columns:1fr auto;gap:2px 12px;padding:12px 0}
.ledger li+li{border-top:1px solid var(--line)}
.ledger small{color:var(--muted);font-size:12px;line-height:18px;grid-column:1}
.ledger b{grid-row:span 2;align-self:center;font:700 15px/22px var(--f-head);font-variant-numeric:tabular-nums}
.plus{color:var(--ok)}.minus{color:var(--ink-2)}

/* empty, skeleton, toast */
.empty{display:grid;justify-items:center;gap:12px;padding:40px 16px;text-align:center;color:var(--muted)}
.empty .ic{width:40px;height:40px;color:#98A2B3}
.skeleton{height:84px;border-radius:var(--r-card);background:linear-gradient(90deg,#ECEEF2 25%,#F5F6F8 50%,#ECEEF2 75%);background-size:200% 100%;animation:shimmer 1.2s linear infinite}
.toast{position:fixed;z-index:40;left:50%;bottom:calc(var(--tabbar) + 96px + env(safe-area-inset-bottom));transform:translate(-50%,12px);
  padding:10px 16px;border-radius:var(--r-pill);background:var(--ink);color:#fff;font:600 14px/22px var(--f-text);opacity:0;pointer-events:none;
  transition:opacity .2s,transform .2s var(--ease);white-space:nowrap}
.toast.on{opacity:1;transform:translate(-50%,0)}

/* motion */
.rise>*{animation:rise .45s var(--ease) both}
.rise>:nth-child(2){animation-delay:40ms}.rise>:nth-child(3){animation-delay:80ms}.rise>:nth-child(4){animation-delay:120ms}
.rise>:nth-child(5){animation-delay:160ms}.rise>:nth-child(6){animation-delay:200ms}.rise>:nth-child(n+7){animation-delay:240ms}
@keyframes rise{from{opacity:0;transform:translateY(8px)}}
@keyframes pop{50%{transform:scale(1.18)}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes shimmer{to{background-position:-200% 0}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
@media (min-width:600px){.packs{grid-template-columns:repeat(3,1fr)}}
"""

APP_JS = r"""
(function () {
  "use strict";
  var KEY = "tr_cart_v1", CHECKOUT = "tr_checkout";

  function load() {
    try { var c = JSON.parse(localStorage.getItem(KEY) || "[]"); return Array.isArray(c) ? c : []; }
    catch (e) { return []; }
  }
  function save(c) { try { localStorage.setItem(KEY, JSON.stringify(c)); } catch (e) {} badge(); }
  function badge() {
    var n = load().length;
    document.querySelectorAll("[data-cart-count]").forEach(function (el) { el.textContent = n; el.hidden = n === 0; });
  }
  function toast(msg) {
    var t = document.querySelector("[data-toast]");
    if (!t) return;
    t.textContent = msg; t.classList.add("on");
    clearTimeout(t._h); t._h = setTimeout(function () { t.classList.remove("on"); }, 2400);
  }
  function esc(s) { var d = document.createElement("div"); d.textContent = s == null ? "" : String(s); return d.innerHTML; }
  function uid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
      var r = Math.random() * 16 | 0; return (c === "x" ? r : (r & 3 | 8)).toString(16);
    });
  }
  function api(path, body) {
    return fetch(path, {
      method: "POST", credentials: "same-origin", cache: "no-store",
      headers: { "Content-Type": "application/json", "X-Requested-With": "tr" },
      body: JSON.stringify(body || {})
    }).then(function (r) {
      return r.json().catch(function () { return { error: "صار خطأ، حاول مرة ثانية." }; })
        .then(function (d) { d._status = r.status; return d; });
    }).catch(function () { return { error: "تأكد من اتصالك بالإنترنت." }; });
  }

  badge();
  if (/[?&]new=1/.test(location.search)) toast("تم استلام طلبك ✓");

  // «طلباتي»: a card opens its order (not when tapping a button, a link or the order number)
  document.addEventListener("click", function (e) {
    var card = e.target.closest("[data-href]");
    if (!card || e.target.closest("a, button, summary, details, input, label")) return;
    location.href = card.getAttribute("data-href");
  });
  // «تحميل المزيد»: 10 more orders each time, on the same page
  var moreBtn = document.querySelector("[data-more-orders]");
  if (moreBtn) {
    var list = document.querySelector("[data-orders]"), moreErr = document.querySelector("[data-more-error]");
    moreBtn.addEventListener("click", function () {
      moreBtn.disabled = true; moreBtn.classList.add("busy"); moreErr.textContent = "";
      api("/api/orders", { offset: +moreBtn.getAttribute("data-more-orders") }).then(function (d) {
        moreBtn.disabled = false; moreBtn.classList.remove("busy");
        if (d.error || d.html === undefined) { moreErr.textContent = d.error || "صار خطأ، حاول مرة ثانية."; return; }
        list.insertAdjacentHTML("beforeend", d.html);
        moreBtn.setAttribute("data-more-orders", +moreBtn.getAttribute("data-more-orders") + d.count);
        if (!d.more) moreBtn.remove();
      });
    });
  }

  // copy buttons (codes, order numbers)
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-copy]");
    if (!b) return;
    var text = b.getAttribute("data-copy");
    var done = function () { toast("انسخ ✓"); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, function () {});
    else { var t = document.createElement("textarea"); t.value = text; document.body.appendChild(t); t.select();
      try { document.execCommand("copy"); done(); } catch (e3) {} t.remove(); }
  });

  // wallet top-up: a preset or a typed amount, then the payment page
  var topup = document.querySelector("[data-topup]");
  if (topup) {
    var custom = topup.querySelector("[name=custom]"), terr = topup.querySelector("[data-error]");
    custom.addEventListener("input", function () {
      if (custom.value.trim()) topup.querySelectorAll("[name=amount]").forEach(function (r) { r.checked = false; });
    });
    topup.querySelectorAll("[name=amount]").forEach(function (r) {
      r.addEventListener("change", function () { custom.value = ""; terr.textContent = ""; });
    });
    topup.addEventListener("submit", function (e) {
      e.preventDefault();
      var picked = topup.querySelector("[name=amount]:checked");
      var amount = custom.value.trim() || (picked ? picked.value : "");
      if (!amount) { terr.textContent = "اختر مبلغ أو اكتبه."; return; }
      var btn = topup.querySelector("[type=submit]");
      btn.disabled = true; terr.textContent = "";
      api("/api/topup", { amount: amount }).then(function (d) {
        if (d.url) { location.href = d.url; return; }
        btn.disabled = false; terr.textContent = d.error || "صار خطأ، حاول مرة ثانية.";
      });
    });
  }

  // 🎟️ top up with a balance code
  document.querySelectorAll("[data-redeem]").forEach(function (form) {
    var input = form.querySelector("[name=code]"), rerr = form.querySelector("[data-error]");
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var code = input.value.trim();
      if (!code) { rerr.textContent = "اكتب الكود."; input.focus(); return; }
      var btn = form.querySelector("[type=submit]");
      btn.disabled = true; rerr.textContent = "";
      api("/api/redeem", { code: code }).then(function (d) {
        btn.disabled = false;
        if (d._status === 401) { location.href = "/login?next=" + encodeURIComponent(location.pathname); return; }
        if (d.error) { rerr.textContent = d.error; return; }
        input.value = "";
        toast("انشحن رصيدك بـ " + d.value_text + " ✓");
        document.querySelectorAll(".wallet-card b").forEach(function (b) { b.textContent = d.balance_text; });
        setTimeout(function () { location.reload(); }, 1600);
      });
    });
  });

  // search on home / games
  document.querySelectorAll("[data-search-input]").forEach(function (input) {
    input.addEventListener("input", function () {
      var q = input.value.trim().toLowerCase();
      document.querySelectorAll("[data-searchable] [data-search]").forEach(function (el) {
        var li = el.closest("li");
        if (li) li.hidden = !!q && el.getAttribute("data-search").toLowerCase().indexOf(q) === -1;
      });
      document.querySelectorAll("[data-searchable]").forEach(function (box) {
        var sec = box.closest(".sec");
        if (sec) sec.hidden = !box.querySelector("li:not([hidden])");
      });
    });
  });

  // game page: pick a package, fill the ID, buy or add to the cart
  var buy = document.querySelector("[data-buy]");
  if (buy) {
    var err = buy.querySelector("[data-error]"), fieldsBox = buy.querySelector("[data-fields]");
    var qtyBox = buy.querySelector("[data-qty]"), priceEl = document.querySelector("[data-price]");
    var selName = document.querySelector("[data-sel-name]"), go = "buy", timer;
    var picked = function () { return buy.querySelector("input[name=pid]:checked"); };
    var drawFields = function (p) {
      var labels = JSON.parse(p.dataset.fields || "[]"), old = [];
      fieldsBox.querySelectorAll("input").forEach(function (i) { old.push(i.value); });
      var html = "";
      labels.forEach(function (l, i) {
        html += '<label class="field"><span>' + esc(l) + '</span><input name="f' + i + '" required maxlength="120" autocomplete="off" dir="auto"' +
          (i === 0 ? ' inputmode="numeric"' : "") + ' placeholder="' + esc(i === 0 ? "مثال: 5123456789" : l) + '" value="' + esc(old[i] || "") + '"></label>';
      });
      fieldsBox.innerHTML = html;
      var kind = p.dataset.kind;
      if (kind === "range") {
        qtyBox.innerHTML = '<label class="field"><span>الكمية (من ' + p.dataset.min + " إلى " + p.dataset.max + ')</span><input name="qty" type="number" inputmode="numeric" min="' +
          p.dataset.min + '" max="' + p.dataset.max + '" value="' + p.dataset.min + '"></label>';
      } else if (kind === "choices") {
        var opts = JSON.parse(p.dataset.choices || "[]").map(function (n) { return '<option value="' + n + '">' + n + "</option>"; }).join("");
        qtyBox.innerHTML = '<label class="field"><span>الكمية</span><select name="qty">' + opts + "</select></label>";
      } else {
        qtyBox.innerHTML = '<input type="hidden" name="qty" value="1">';
      }
      var q = buy.elements.qty;
      if (q && q.type !== "hidden") { q.addEventListener("input", reprice); q.addEventListener("change", reprice); }
    };
    var item = function () {
      var p = picked(), values = [];
      for (var i = 0; buy.elements["f" + i]; i++) values.push(buy.elements["f" + i].value.trim());
      return { pid: p ? +p.value : 0, qty: parseInt(buy.elements.qty.value, 10) || 1, values: values };
    };
    function reprice() {
      clearTimeout(timer);
      timer = setTimeout(function () {
        var it = item();
        if (!it.pid) return;
        var probe = { pid: it.pid, qty: it.qty, values: it.values.map(function () { return "0"; }) };
        api("/api/quote", { items: [probe], names: false }).then(function (d) {
          if (d.lines && d.lines[0] && priceEl) priceEl.textContent = d.lines[0].total_text;
        });
      }, 350);
    }
    var select = function (p) {
      if (!p) return;
      priceEl.textContent = p.dataset.priceText;
      selName.textContent = p.dataset.name;
      if (p.dataset.fields !== fieldsBox.dataset.current || p.dataset.kind !== "one" || qtyBox.dataset.kind !== "one") {
        drawFields(p); fieldsBox.dataset.current = p.dataset.fields; qtyBox.dataset.kind = p.dataset.kind;
      }
      if (history.replaceState) history.replaceState(null, "", "/i/" + p.value);
    };
    buy.addEventListener("change", function (e) { if (e.target.name === "pid") { err.textContent = ""; select(e.target); } });
    buy.addEventListener("click", function (e) { var b = e.target.closest("button[name=go]"); if (b) go = b.value; });
    buy.addEventListener("submit", function (e) {
      e.preventDefault(); err.textContent = "";
      var it = item();
      if (!it.pid) { err.textContent = "اختر الباقة أول."; return; }
      for (var i = 0; i < it.values.length; i++) {
        if (!it.values[i]) { err.textContent = "اكتب " + (i === 0 ? "ايدي اللاعب" : "البيانات المطلوبة") + "."; buy.elements["f" + i].focus(); return; }
      }
      var q = buy.elements.qty;
      if (q.type === "number" && (it.qty < +q.min || it.qty > +q.max)) { err.textContent = "الكمية من " + q.min + " إلى " + q.max + "."; return; }
      var c = load();
      if (c.length >= 10) { err.textContent = "السلة ممتلئة (10 منتجات)."; return; }
      var chosen = picked();
      if (chosen && chosen.dataset.stock !== undefined) {  // codes left of this product
        var have = c.reduce(function (n, x) { return n + (x.pid === it.pid ? x.qty : 0); }, 0);
        if (have + it.qty > +chosen.dataset.stock) {
          err.textContent = +chosen.dataset.stock > have ? "الكمية المتوفرة " + chosen.dataset.stock + " فقط."
                                                         : "أضفت كل الكمية المتوفرة (" + chosen.dataset.stock + ")."; return;
        }
      }
      c.push(it); save(c);
      try { sessionStorage.removeItem(CHECKOUT); } catch (e2) {}
      if (go === "buy") location.href = "/cart"; else toast("انضاف للسلة ✓");
    });
    var first = picked();
    if (first) { fieldsBox.dataset.current = first.dataset.fields; qtyBox.dataset.kind = first.dataset.kind; if (first.dataset.kind !== "one") drawFields(first); }
  }

  // cart
  var cartEl = document.querySelector("[data-cart]");
  if (cartEl) {
    var body = cartEl.querySelector("[data-cart-body]"), box = cartEl.querySelector("[data-checkout]");
    var errC = box.querySelector("[data-error]"), payBtn = box.querySelector("[data-pay-btn]");
    var loginBtn = box.querySelector("[data-login-btn]");
    var signed = cartEl.dataset.signedIn === "1", cardOn = cartEl.dataset.card === "1", quote = null;
    if (cartEl.dataset.restore && !load().length) {  // back from a card payment that failed: the cart again
      try { save(JSON.parse(cartEl.dataset.restore)); badge(); } catch (e0) {}
    }
    var X = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';

    var draw = function (c, d) {
      var errs = {}, byIndex = {};
      (d.errors || []).forEach(function (e) { errs[e.index] = e.message; });
      (d.lines || []).forEach(function (l) { byIndex[l.index] = l; });
      var html = '<ul class="lines" role="list">';
      c.forEach(function (it, i) {
        var l = byIndex[i];
        html += '<li class="line' + (errs[i] ? " line--bad" : "") + '"><div class="line__main"><b dir="auto">' +
          esc(l ? l.name : "منتج") + (l && l.qty > 1 ? " × " + l.qty : "") + "</b>";
        if (l) {
          l.values.forEach(function (v, j) { html += "<small>" + esc(l.labels[j] || "") + ': <span dir="ltr">' + esc(v) + "</span></small>"; });
          if (l.player_name) html += '<small class="ok">اسم اللاعب: <span dir="auto">' + esc(l.player_name) + "</span></small>";
        }
        if (errs[i]) html += '<small class="bad">' + esc(errs[i]) + "</small>";
        html += '</div><div class="line__end"><button type="button" class="x" data-remove="' + i + '" aria-label="حذف">' + X +
          "</button><b>" + (l ? esc(l.total_text) : "") + "</b></div></li>";
      });
      body.innerHTML = html + "</ul>";
      box.hidden = false;
      box.querySelector("[data-total]").textContent = d.total_text;
      var hasErr = (d.errors || []).length > 0;
      loginBtn.hidden = signed; payBtn.hidden = !signed; box.querySelector("[data-pay]").hidden = !signed;
      if (signed) {
        var bal = parseFloat(d.balance), total = parseFloat(d.total), enough = bal >= total;
        var wallet = box.querySelector("input[value=wallet]"), card = box.querySelector("input[value=card]");
        box.querySelector("[data-balance-row]").hidden = false;
        box.querySelector("[data-balance]").textContent = d.balance_text;
        wallet.disabled = !enough;
        box.querySelector("[data-wallet-note]").textContent = enough ? "ينخصم من رصيدك مباشرة" : "رصيدك ما يكفي";
        card.disabled = !cardOn;
        var pay = enough ? total : total - Math.max(bal, 0);  // never more than the cart (shop.card_share)
        if (pay < 1) pay = Math.min(total, 1);
        var note = !cardOn ? "غير متاح حالياً" :
          (!enough && bal > 0 ? "نستخدم رصيدك وتدفع الباقي " + pay.toFixed(2) : "تدفع " + pay.toFixed(2) + " بالبطاقة");
        box.querySelector("[data-card-note]").textContent = note;
        wallet.checked = enough; card.checked = !enough && cardOn;
      }
      payBtn.disabled = hasErr;
      errC.textContent = hasErr ? "عدّل أو احذف المنتجات المعلّمة بالأحمر." : "";
    };
    var render = function () {
      var c = load();
      if (!c.length) {
        body.innerHTML = cartEl.querySelector("[data-empty]").innerHTML;
        box.hidden = true; return;
      }
      body.innerHTML = '<div class="skeleton"></div>';
      api("/api/quote", { items: c, names: true }).then(function (d) {
        if (d.error) { body.innerHTML = '<p class="form-error">' + esc(d.error) + "</p>"; box.hidden = true; return; }
        quote = d; draw(c, d);
      });
    };
    body.addEventListener("click", function (e) {
      var b = e.target.closest("[data-remove]");
      if (!b) return;
      var c = load(); c.splice(+b.dataset.remove, 1); save(c);
      try { sessionStorage.removeItem(CHECKOUT); } catch (e2) {}
      render();
    });
    payBtn.addEventListener("click", function () {
      errC.textContent = "";
      var m = box.querySelector("input[name=method]:checked");
      if (!m) { errC.textContent = "اختر طريقة الدفع."; return; }
      var cid = null;
      try { cid = sessionStorage.getItem(CHECKOUT); if (!cid) { cid = uid(); sessionStorage.setItem(CHECKOUT, cid); } } catch (e) { cid = uid(); }
      payBtn.disabled = true; payBtn.classList.add("busy");
      api("/api/checkout", { items: load(), expected_total: quote.total, method: m.value, checkout_id: cid }).then(function (d) {
        payBtn.disabled = false; payBtn.classList.remove("busy");
        if (d.state === "done" || d.state === "pay") {
          save([]);  // a failed card payment puts it back (/cart?failed=…)
          try { sessionStorage.removeItem(CHECKOUT); } catch (e) {}
          location.href = d.state === "done" ? "/orders?new=1" : d.url;
          return;
        }
        if (d.state === "price_changed") { quote = d.quote; draw(load(), d.quote); errC.textContent = d.message || "راجع السلة."; return; }
        if (d._status === 401) { location.href = "/login?next=/cart"; return; }
        errC.textContent = d.error || "صار خطأ، حاول مرة ثانية.";
      });
    });
    render();
  }

  // sign in with a code from the bot
  var auth = document.querySelector("[data-login]");
  if (auth) {
    var f1 = auth.querySelector("[data-step=id]"), f2 = auth.querySelector("[data-step=code]"), tg = "";
    var send = function (btn) {
      var target = f2.hidden ? f1.querySelector("[data-error]") : f2.querySelector("[data-error]");
      target.textContent = "";
      tg = f1.elements.tg.value.trim();
      if (!/^[0-9٠-٩]{5,15}$/.test(tg)) { target.textContent = "اكتب رقم الآيدي أرقام فقط."; return; }
      btn.disabled = true; btn.classList.add("busy");
      api("/api/login/start", { telegram_id: tg }).then(function (d) {
        btn.disabled = false; btn.classList.remove("busy");
        if (d.ok) { f1.hidden = true; f2.hidden = false; f2.elements.code.focus(); toast("أرسلنا الكود في تيليجرام"); }
        else target.textContent = d.error || "تعذّر الإرسال.";
      });
    };
    f1.addEventListener("submit", function (e) { e.preventDefault(); send(f1.querySelector("button[type=submit]")); });
    auth.querySelector("[data-resend]").addEventListener("click", function (e) { send(e.currentTarget); });
    auth.querySelector("[data-change]").addEventListener("click", function () { f2.hidden = true; f1.hidden = false; f1.elements.tg.focus(); });
    f2.elements.code.addEventListener("input", function () { if (/^[0-9٠-٩]{6}$/.test(this.value.trim())) f2.requestSubmit(); });
    f2.addEventListener("submit", function (e) {
      e.preventDefault();
      var er = f2.querySelector("[data-error]"), b = f2.querySelector("button[type=submit]");
      er.textContent = "";
      var code = f2.elements.code.value.trim();
      if (!/^[0-9٠-٩]{6}$/.test(code)) { er.textContent = "الكود 6 أرقام."; return; }
      b.disabled = true; b.classList.add("busy");
      api("/api/login/verify", { telegram_id: tg, code: code }).then(function (d) {
        b.disabled = false; b.classList.remove("busy");
        if (!d.ok) { er.textContent = d.error || "تعذّر الدخول."; return; }
        var n = auth.dataset.next || "/";
        location.href = n.charAt(0) === "/" && n.charAt(1) !== "/" ? n : "/";
      });
    });
  }

  // sign out
  var lo = document.querySelector("[data-logout]");
  if (lo) lo.addEventListener("click", function () { api("/api/logout", {}).then(function () { location.href = "/"; }); });

  // waiting for a card checkout to be placed
  var w = document.querySelector("[data-wait]");
  if (w) {
    var n = 0;
    var poll = function () {
      n++;
      api("/api/checkout/" + w.getAttribute("data-wait"), {}).then(function (d) {
        if (d.state === "done") { location.href = "/orders?new=1"; return; }
        if (d.state === "failed") { location.href = "/cart?failed=" + w.getAttribute("data-wait"); return; }
        if (n < 60) setTimeout(poll, 2000);
        else w.querySelector("[data-wait-text]").textContent = "التنفيذ أخذ وقت أطول من العادة. تابع طلباتك هنا أو في البوت.";
      });
    };
    poll();
  }
})();
"""
