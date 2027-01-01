"""Stylesheet and script of the web store, served from /s/app.css and /s/app.js
(no inline scripts, so the pages run under a strict Content-Security-Policy).
Tokens: cream white, copper for actions, orange for what is
live; one plain font, IBM Plex Sans Arabic, for headings, text and numbers."""

APP_CSS = r"""
/* TRPAY UC, by night: a warm near-black (roasted coffee, not grey), copper for what you
   can press, gold for the coins. The one signature: everything you buy is a ticket
   (notched sides, a perforated line): the packs, the codes, the receipts. */
:root{
  color-scheme:dark;
  --bg:#15110E;--surface:#1F1915;--sunk:#2A221C;--ink:#F5ECE1;--ink-2:#D6C6B4;--muted:#AE9C8B;--line:#2F261F;--line-2:#45382D;
  --primary:#E2965F;--primary-press:#EDA977;--on-primary:#1C130D;--primary-tint:#33251B;--accent:#F28A3A;--accent-tint:#3A2516;--gold:#F0A53A;
  --ok:#6CCB8F;--ok-bg:#17281D;--warn:#F0B560;--warn-bg:#2E2414;--bad:#FF8F7E;--bad-bg:#331B17;
  --lit:#251C15;
  --r-field:12px;--r-btn:14px;--r-card:18px;--r-pill:999px;
  --shadow:0 1px 0 rgba(0,0,0,.25),0 8px 20px -10px rgba(0,0,0,.65);
  --shadow-lift:0 2px 0 rgba(0,0,0,.25),0 16px 32px -12px rgba(0,0,0,.75);
  --shadow-bar:0 -1px 0 var(--line),0 -12px 26px -14px rgba(0,0,0,.7);
  --f-text:"IBM Plex Sans Arabic",system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;
  --f-head:"IBM Plex Sans Arabic",system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;
  --f-num:"IBM Plex Sans Arabic",system-ui,sans-serif;
  --f-code:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  --ease:cubic-bezier(.2,.8,.2,1);
  --wrap:560px;--tabbar:68px;--notch:9px;--bar-h:62px;
}
*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-padding-top:76px;background:var(--bg)}
body{margin:0;background:var(--bg);color:var(--ink);font:400 16px/26px var(--f-text);
  padding-bottom:calc(var(--tabbar) + env(safe-area-inset-bottom));-webkit-tap-highlight-color:transparent;
  text-rendering:optimizeLegibility;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
img{display:block;max-width:100%}
button,input,select,textarea{font:inherit;color:inherit}
h1,h2,h3{font-family:var(--f-head);font-weight:700;margin:0;letter-spacing:0}
p{margin:0}
[hidden]{display:none!important}
::selection{background:var(--primary-tint);color:var(--ink)}
:focus-visible{outline:2.5px solid var(--primary);outline-offset:2px;border-radius:10px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.ic{width:22px;height:22px;flex:none}
.flip{transform:scaleX(-1)}
.wrap{width:100%;max-width:var(--wrap);margin:0 auto;padding:0 16px}
.muted{color:var(--muted)}
.num{font-family:var(--f-num);font-weight:700;font-variant-numeric:tabular-nums lining-nums}
.mono{font-family:var(--f-code);font-size:13px}

/* top bar */
.bar{position:sticky;top:0;z-index:20;background:color-mix(in srgb,var(--bg) 88%,transparent);
  backdrop-filter:saturate(1.2) blur(12px);-webkit-backdrop-filter:saturate(1.2) blur(12px);border-bottom:1px solid var(--line)}
.bar__in{display:flex;align-items:center;justify-content:space-between;gap:12px;height:62px}
.brand{display:flex;align-items:center;gap:10px;font:700 19px/1 var(--f-head);color:var(--ink);min-width:0}
.brand>span:last-child{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.brand__logo{display:block;height:44px;width:auto;max-width:min(50vw,230px);object-fit:contain;object-position:right center}
/* the mark is a coin: copper, with a struck inner ring */
.brand__mark{position:relative;display:grid;place-items:center;width:38px;height:38px;flex:none;border-radius:50%;
  background:radial-gradient(circle at 35% 30%,#C9743F,var(--primary) 55%,#7A3A1A);color:#FFF6EC;
  font:700 13px/1 var(--f-text);letter-spacing:.04em;box-shadow:0 2px 6px -2px rgba(122,58,26,.6)}
.brand__mark::after{content:"";position:absolute;inset:3px;border-radius:50%;border:1px solid rgba(255,236,214,.55)}
.bar__end{display:flex;align-items:center;gap:8px}
.topnav{display:none}
/* the phone's side menu (☰ in the header, the cart stays in the bottom bar): it slides in from
   the right over a dim page; ×, the dim area, Escape, a swipe right or a link close it. Wide screens
   keep the header's links and cart, and no menu */
.bar__menu{display:grid}
.iconbtn.bar__cart{display:none}
body.dw-lock{overflow:hidden}
.drawer{position:fixed;inset:0;z-index:60}
.drawer__dim{position:absolute;inset:0;background:rgba(8,6,5,.62);opacity:0;transition:opacity .22s var(--ease)}
.drawer__panel{position:absolute;top:0;bottom:0;inset-inline-start:0;width:min(86vw,340px);display:flex;flex-direction:column;
  background:var(--surface);border-inline-end:1px solid var(--line-2);box-shadow:24px 0 48px -24px rgba(0,0,0,.85);
  transform:translateX(100%);transition:transform .26s var(--ease);outline:0}
.drawer.is-open .drawer__dim{opacity:1}
.drawer.is-open .drawer__panel{transform:none}
.drawer__head{display:flex;align-items:center;justify-content:space-between;gap:12px;
  padding:calc(10px + env(safe-area-inset-top)) 16px 10px;border-bottom:1px solid var(--line)}
.drawer__head b{font-size:17px}
.drawer__body{flex:1;overflow-y:auto;overscroll-behavior:contain;display:grid;gap:16px;align-content:start;
  padding:14px 16px calc(22px + env(safe-area-inset-bottom))}
.dw-who{display:flex;align-items:center;gap:12px;padding:12px;border-radius:var(--r-card);background:var(--sunk);border:1px solid var(--line-2)}
.dw-who .who__av{width:44px;height:44px;font-size:16px;flex:none}
.dw-who__t{flex:1;min-width:0;display:grid;line-height:22px}
.dw-who__t b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dw-who__t small{color:var(--muted);font-size:13px}
.dw-who__t .num{color:var(--ink);font-weight:700}
.dw-who>.ic{width:18px;height:18px;color:var(--muted);flex:none}
.dw-acts{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:8px;margin-top:-6px}
.dw-acts .btn{height:44px;font-size:15px;padding:0 10px}
.dw-guest{display:grid;gap:10px;padding:14px;border-radius:var(--r-card);background:var(--sunk);border:1px solid var(--line-2)}
.dw-guest p{color:var(--ink-2);font-size:14px;line-height:22px}
.dw-sec{display:grid;gap:4px;padding-top:14px;border-top:1px solid var(--line)}
.dw-sec h2{font-size:13px;font-weight:600;color:var(--muted);padding-inline:8px;margin-bottom:2px}
.dw-sec ul{list-style:none;margin:0;padding:0;display:grid;gap:2px}
.dw-game,.dw-link{display:flex;align-items:center;gap:12px;padding:0 8px;border-radius:14px;color:var(--ink);font-size:15px;font-weight:500}
.dw-game{min-height:54px}
.dw-game img,.dw-game__mark{width:40px;height:40px;border-radius:11px;object-fit:cover;flex:none}
.dw-game__mark{display:grid;place-items:center;background:color-mix(in srgb,var(--c) 34%,var(--sunk));font-size:14px;font-weight:700}
.dw-link{min-height:48px}
.dw-link .ic{width:20px;height:20px;color:var(--muted);flex:none}
.dw-game:active,.dw-link:active{background:var(--sunk)}
@media (hover:hover){.dw-game:hover,.dw-link:hover{background:var(--sunk)}.dw-small a:hover{color:var(--ink)}}
.dw-more{display:inline-flex;align-items:center;gap:4px;justify-self:start;padding:6px 8px;color:var(--primary);font-size:14px;font-weight:600}
.dw-more .ic{width:16px;height:16px}
.dw-small{display:flex;flex-wrap:wrap;gap:6px 16px;padding:14px 8px 0;border-top:1px solid var(--line);font-size:13px;line-height:22px;color:var(--muted)}
.dw-out{display:flex;align-items:center;justify-content:center;gap:10px;height:46px;border-radius:var(--r-btn);
  border:1px solid var(--line-2);background:none;color:var(--bad);font-weight:600;cursor:pointer}
.dw-out .ic{width:20px;height:20px}
@media (prefers-reduced-motion:reduce){.drawer__dim,.drawer__panel{transition:none}}
.pill{display:inline-flex;align-items:center;gap:6px;height:40px;padding:0 14px;border-radius:var(--r-pill);
  border:1px solid var(--line-2);background:var(--surface);font:600 14px/1 var(--f-text);transition:border-color .15s}
.pill:hover{border-color:var(--primary)}
.pill .ic{width:18px;height:18px;color:var(--primary)}
/* the balance in the header: always one line; on phones it and the logo are smaller, so the
   three fit side by side (its tap area stays 44px) */
.pill--bal{position:relative;flex:none;white-space:nowrap}
.pill--bal::before{content:"";position:absolute;inset:-5px}
@media (max-width:599px){
  .brand__logo{height:33px;max-width:min(38vw,165px,100%)}
  .pill--bal{height:34px;padding:0 10px;gap:5px;font-size:13px}
  .pill--bal .ic{width:16px;height:16px}
}
.iconbtn{position:relative;display:grid;place-items:center;width:42px;height:42px;border-radius:14px;border:1px solid var(--line-2);
  background:var(--surface);cursor:pointer;transition:border-color .15s,background-color .15s}
.iconbtn:hover{border-color:var(--primary)}
.iconbtn .ic{width:20px;height:20px}
.count{position:absolute;top:-6px;inset-inline-start:-6px;min-width:20px;height:20px;padding:0 6px;border-radius:var(--r-pill);
  background:var(--accent);color:var(--ink);font:700 12px/20px var(--f-num);text-align:center;border:2px solid var(--bg)}

/* bottom tabs (phones); the header carries the links on wide screens */
.tabbar{position:fixed;inset-inline:0;bottom:0;z-index:30;display:flex;justify-content:space-around;
  height:calc(var(--tabbar) + env(safe-area-inset-bottom));padding:6px 8px env(safe-area-inset-bottom);
  background:var(--surface);box-shadow:var(--shadow-bar)}
.tab{position:relative;flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;
  color:var(--muted);font:500 13px/18px var(--f-text);border-radius:12px;transition:color .15s}
.tab .ic{width:24px;height:24px}
.tab[aria-current=page]{color:var(--primary);font-weight:700}
.tab[aria-current=page]::after{content:"";position:absolute;bottom:3px;width:5px;height:5px;border-radius:50%;background:var(--accent)}
.tab .count{top:2px;inset-inline-start:calc(50% + 4px);border-color:var(--surface)}

/* buttons */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:52px;padding:0 20px;border-radius:var(--r-btn);
  border:1px solid var(--line-2);background:var(--surface);color:var(--ink);font:700 16px/1.2 var(--f-text);cursor:pointer;
  text-align:center;transition:transform .15s var(--ease),background-color .15s,border-color .15s,box-shadow .15s}
.btn:hover{border-color:var(--ink-2)}
.btn:active{transform:scale(.98)}
.btn--primary{background:var(--primary);border-color:var(--primary);color:var(--on-primary);box-shadow:0 1px 0 rgba(255,255,255,.25) inset,0 8px 20px -10px rgba(226,150,95,.55)}
.btn--primary:hover{background:var(--primary-press);border-color:var(--primary-press)}
.btn--quiet{background:none;border-color:transparent;color:var(--primary);box-shadow:none}
.btn--quiet:hover{background:var(--primary-tint);border-color:transparent}
.btn--block{display:flex;width:100%}
.btn--sm{min-height:42px;padding:0 16px;font-size:14px;border-radius:12px}
.btn:disabled,.btn[aria-disabled=true]{opacity:.45;pointer-events:none}
.btn.busy{pointer-events:none;opacity:.75}
.btn.busy::after{content:"";width:16px;height:16px;border-radius:50%;border:2px solid currentColor;border-inline-end-color:transparent;animation:spin .7s linear infinite}

/* fields */
.field{display:grid;gap:6px;font:600 14px/22px var(--f-text);color:var(--ink-2)}
.field input,.field select{height:52px;width:100%;padding:0 14px;border:1.5px solid var(--line-2);border-radius:var(--r-field);
  background:var(--surface);color:var(--ink);font:500 16px/1 var(--f-text);transition:border-color .15s,box-shadow .15s}
.field input:hover,.field select:hover{border-color:#C8B394}
.field input:focus,.field select:focus{outline:none;border-color:var(--primary);box-shadow:0 0 0 4px var(--primary-tint)}
.field input:user-invalid{border-color:var(--bad)}
.field input::placeholder{color:#958373}
.hint{display:flex;gap:8px;align-items:flex-start;color:var(--muted);font-size:14px;line-height:22px}
.hint .ic{width:18px;height:18px;margin-top:2px;color:var(--primary)}
.form-error{display:flex;gap:6px;color:var(--bad);font-size:14px;line-height:22px}
.form-error::before{content:"!";flex:none;display:grid;place-items:center;width:20px;height:20px;margin-top:1px;border-radius:50%;
  background:var(--bad);color:var(--on-primary);font:700 12px/1 var(--f-num)}
.form-error:empty{display:none}

/* sections */
.sec{margin-top:34px}
.head{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin-bottom:14px}
.head h2{font-size:21px;line-height:30px}
.more{display:inline-flex;align-items:center;gap:2px;color:var(--primary);font:600 14px/1 var(--f-text)}
.more:hover{text-decoration:underline;text-underline-offset:4px}
.more .ic{width:18px;height:18px}
.page{padding-top:18px;padding-bottom:36px}
.page__title{font-size:28px;line-height:38px;margin-bottom:18px}
.back{display:inline-flex;align-items:center;gap:4px;color:var(--muted);font:500 14px/22px var(--f-text);margin-bottom:12px}
.back:hover{color:var(--primary)}
.back .ic{width:18px;height:18px}

/* game icon (app shape) */
.app-ic{position:relative;display:grid;place-items:center;width:64px;height:64px;border-radius:22%;overflow:hidden;
  background:var(--c,#5A4636);color:#fff;font:700 20px/1 var(--f-text);letter-spacing:.02em;flex:none;
  box-shadow:inset 0 0 0 1px rgba(255,255,255,.14),0 4px 10px -6px rgba(0,0,0,.7)}
.app-ic::after{content:"";position:absolute;inset:0;background:radial-gradient(120% 80% at 100% 0,rgba(255,255,255,.2),transparent 55%)}
.app-ic img{width:100%;height:100%;object-fit:cover}
.app-ic--sm{width:52px;height:52px;font-size:16px}
.app-ic--lg{width:92px;height:92px;font-size:28px}

/* home: a dark ticket to start from, an index of the games, then each game with its packs */
.home{padding-top:16px;padding-bottom:40px}
.hero{--pad:22px;position:relative;overflow:hidden;display:grid;grid-template-columns:minmax(0,1fr);padding:var(--pad) var(--pad) 0;border-radius:24px;
  background:radial-gradient(120% 140% at 100% 0%,#4F3727,#271D16 62%);color:#FBF3E8;
  box-shadow:inset 0 0 0 1px rgba(226,150,95,.34),0 22px 40px -24px rgba(0,0,0,.9)}
/* struck rings in a corner, like the edge of a coin */
.hero::before{content:"";position:absolute;width:300px;height:300px;inset-inline-end:-150px;top:-150px;border-radius:50%;pointer-events:none;
  background:repeating-radial-gradient(circle,transparent 0 17px,rgba(224,138,76,.16) 17px 18px);
  -webkit-mask:radial-gradient(circle,#000 30%,transparent 70%);mask:radial-gradient(circle,#000 30%,transparent 70%)}
.hero__body{position:relative;display:grid;grid-template-columns:minmax(0,1fr)}
.hero__hi{color:#E6C3A5;font-size:14px;line-height:22px}
.hero__t{font-size:30px;line-height:42px;margin-top:4px;color:#FFF8F1}
.hero__sub{margin-top:6px;color:rgba(251,243,232,.78);font-size:15px;line-height:24px}
.hero .search{margin-top:18px;border-color:rgba(226,150,95,.22);background:#15110E;box-shadow:0 8px 20px -12px rgba(0,0,0,.7)}
.hero .search:focus-within{border-color:#E08A4C;box-shadow:0 0 0 4px rgba(224,138,76,.35)}
.hero__coins{display:none}
/* the bottom of the ticket: a perforated line with a notch on each side */
.hero__facts{position:relative;display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px 14px;list-style:none;
  margin:20px 0 0;padding:14px 0 16px;border-top:1.5px dashed rgba(230,195,165,.35)}
.hero__facts::before,.hero__facts::after{content:"";position:absolute;top:calc(var(--notch)*-1 - .75px);width:calc(var(--notch)*2);
  height:calc(var(--notch)*2);border-radius:50%;background:var(--bg)}
.hero__facts::before{inset-inline-start:calc(var(--pad)*-1 - var(--notch))}
.hero__facts::after{inset-inline-end:calc(var(--pad)*-1 - var(--notch))}
.hero__facts li{display:inline-flex;align-items:center;gap:6px;font:600 13px/20px var(--f-text);color:rgba(251,243,232,.9)}
.hero__facts .ic{width:17px;height:17px;color:#E6A374}
.search{display:flex;align-items:center;gap:10px;height:54px;padding:0 16px;border-radius:var(--r-pill);
  background:var(--surface);color:var(--ink);border:1.5px solid var(--line-2);transition:border-color .15s,box-shadow .15s}
.search:focus-within{border-color:var(--primary);box-shadow:0 0 0 4px var(--primary-tint)}
.search .ic{color:var(--muted)}
.search input{flex:1;min-width:0;width:0;border:0;outline:0;background:none;font-size:16px}
.search input::placeholder{color:#958373}
.search input::-webkit-search-cancel-button{-webkit-appearance:none;appearance:none;width:22px;height:22px;cursor:pointer;
  background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Ccircle cx='12' cy='12' r='10' fill='%23F7E8DB'/%3E%3Cpath d='M9 9l6 6M15 9l-6 6' stroke='%23A5522A' stroke-width='2' stroke-linecap='round'/%3E%3C/svg%3E") center/22px no-repeat}
.page>.search{margin-bottom:20px}
.games-list{margin-top:0}
/* the games index: app icons, four to a row */
/* a game and its packs: the packs are small tickets in a row that scrolls sideways */
.shelves{list-style:none;margin:0;padding:0}
/* a line between games, also while a search hides some */
.shelves>li:not([hidden])~li{margin-top:18px;padding-top:18px;border-top:1px solid var(--line)}
.shelf__head{display:grid;grid-template-columns:auto 1fr auto;gap:12px;align-items:center}
.shelf__t{display:grid;min-width:0}
.shelf__t b{text-align:right;font:700 17px/26px var(--f-text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;transition:color .15s}
.shelf__t small{color:var(--muted);font-size:13px;line-height:20px}
.shelf__t .num{color:var(--ink-2);font-size:13px}
.shelf__all{display:inline-flex;align-items:center;gap:2px;color:var(--primary);font:600 13px/1 var(--f-text)}
.shelf__all .ic{width:16px;height:16px}
.shelf__head:hover .shelf__t b{color:var(--primary)}
.shelf__row{display:flex;gap:10px;margin:9px -16px 0;padding:6px 16px 8px;overflow-x:auto;scroll-snap-type:x mandatory;
  scroll-padding-inline:16px;scrollbar-width:none;overscroll-behavior-x:contain}
.shelf__row::-webkit-scrollbar{display:none}
.tk{--cut:37px;position:relative;flex:none;width:104px;display:grid;align-content:start;padding:11px 12px 10px;border-radius:14px;
  background:var(--surface);border:1.5px solid var(--line-2);scroll-snap-align:start;
  transition:border-color .15s,box-shadow .15s,transform .15s var(--ease)}
.tk::before,.tk::after{content:"";position:absolute;top:calc(100% - var(--cut) - var(--notch) - .75px);width:calc(var(--notch)*2);
  height:calc(var(--notch)*2);border-radius:50%;background:var(--bg);border:1.5px solid var(--line-2);transition:border-color .15s}
.tk::before{inset-inline-start:calc(var(--notch)*-1 - .75px);clip-path:inset(0 0 0 50%)}
.tk::after{inset-inline-end:calc(var(--notch)*-1 - .75px);clip-path:inset(0 50% 0 0)}
[dir=rtl] .tk::before{clip-path:inset(0 50% 0 0)}
[dir=rtl] .tk::after{clip-path:inset(0 0 0 50%)}
.tk__amt{justify-self:start;font:700 22px/28px var(--f-num);font-variant-numeric:tabular-nums lining-nums}
.tk__unit,.tk--more small{color:var(--muted);font-size:13px;line-height:18px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tk__name{text-align:right;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:46px;font:700 14px/23px var(--f-text)}
.tk__price{margin-top:9px;padding-top:7px;border-top:1.5px dashed var(--line-2);font:700 14px/20px var(--f-num);
  font-variant-numeric:tabular-nums;white-space:nowrap;transition:color .15s,border-color .15s}
.tk:hover{border-color:var(--primary);box-shadow:0 0 0 3px var(--primary-tint)}
.tk:hover::before,.tk:hover::after{border-color:var(--primary)}
.tk:hover .tk__price{color:var(--primary);border-color:color-mix(in srgb,var(--primary) 45%,transparent)}
.tk:active{transform:scale(.97)}
.tk--more{place-content:center;justify-items:center;background:var(--sunk);border-style:dashed;text-align:center}
.tk--more::before,.tk--more::after{display:none}
.tk--more b{font:700 22px/28px var(--f-num);color:var(--primary)}
/* the foot of every page: gentle waves, help, links and policies */
body:has(>.sf){display:flex;flex-direction:column;min-height:100vh;min-height:100dvh}
body:has(>.sf)>main{flex:1 0 auto}
.sf{flex:none;margin-top:40px;color:var(--ink-2)}
.sf__waves{display:block;width:100%;height:46px;margin-bottom:-1px}
.sf__waves use{animation:sfwave 20s cubic-bezier(.55,.5,.45,.5) infinite}
.sf__waves use:nth-child(1){animation-duration:9s;animation-delay:-2s}
.sf__waves use:nth-child(2){animation-duration:13s;animation-delay:-4s}
.sf__waves use:nth-child(3){animation-duration:16s;animation-delay:-6s}
@keyframes sfwave{0%{transform:translate3d(-90px,0,0)}100%{transform:translate3d(85px,0,0)}}
.sf__body{background:var(--surface);padding:6px 0 24px}
.sf__help{display:grid;grid-template-columns:auto 1fr;align-items:center;gap:14px;padding:16px;border:1px solid var(--line-2);border-radius:18px;
  background:linear-gradient(160deg,#2B211A,#211A15)}
.sf__help-ic{position:relative;width:46px;height:46px;display:grid;place-items:center;border-radius:14px;background:var(--primary-tint);color:var(--primary)}
.sf__help-ic::after{content:"";position:absolute;inset:-4px;border:1.5px solid var(--primary);border-radius:17px;opacity:0;animation:sfping 3.2s ease-out infinite}
@keyframes sfping{0%{transform:scale(.92);opacity:.55}70%,100%{transform:scale(1.22);opacity:0}}
.sf__help-t b{display:block;color:var(--ink);font:700 17px/24px var(--f-head)}
.sf__help-t small{display:block;color:var(--muted);font-size:13px;line-height:20px}
.sf__talk{grid-column:1/-1;display:flex;gap:10px}
.sf__btn{flex:1;display:inline-flex;align-items:center;justify-content:center;gap:8px;height:46px;padding:0 18px;border-radius:14px;color:#fff;
  font:600 15px/1 var(--f-text);transition:filter .15s,transform .15s}
.sf__btn:hover{filter:brightness(1.08)}
.sf__btn:active{transform:scale(.97)}
.sf__btn .ic{width:19px;height:19px}
.sf__btn--tg{background:#1877B0}
.sf__btn--wa{background:#11823B}
/* the link groups: a button each, opening a small menu (down, or up when there is no room below) */
.sf__dds{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:16px}
.sf__dd{position:relative}
.sf__dd[open]{z-index:6}
.sf__ddbtn{display:flex;align-items:center;gap:10px;height:56px;padding:0 10px 0 12px;border:1px solid var(--line-2);border-radius:16px;
  background:var(--sunk);color:var(--ink);font:700 15px/1 var(--f-text);list-style:none;cursor:pointer;user-select:none;
  transition:border-color .15s,background-color .15s}
.sf__ddbtn::-webkit-details-marker{display:none}
.sf__ddbtn:hover{border-color:#5A4836}
.sf__ddbtn:active{background:#30261F}
.sf__ddic{width:34px;height:34px;flex:none;display:grid;place-items:center;border-radius:11px;background:var(--primary-tint);color:var(--primary)}
.sf__ddic .ic{width:18px;height:18px}
.sf__ddt{flex:1;min-width:0}
.sf__ddbtn>.ic{width:16px;height:16px;color:var(--muted);transform:rotate(90deg);transition:transform .2s var(--ease)}
.sf__dd[open]>.sf__ddbtn{border-color:var(--primary);background:#30261F}
.sf__dd[open]>.sf__ddbtn>.ic{color:var(--primary);transform:rotate(-90deg)}
.sf__menu{position:absolute;top:calc(100% + 8px);inset-inline-start:0;width:max(100%,218px);padding:6px;border:1px solid var(--line-2);
  border-radius:16px;background:#261F1A;box-shadow:0 22px 44px -14px rgba(0,0,0,.8),0 0 0 1px rgba(0,0,0,.25);transform-origin:top center}
.sf__dd:nth-child(even) .sf__menu{inset-inline-start:auto;inset-inline-end:0}
.sf__dd--up .sf__menu{top:auto;bottom:calc(100% + 8px);transform-origin:bottom center}
.sf__dd[open] .sf__menu{animation:sfmenu .16s var(--ease)}
@keyframes sfmenu{from{opacity:0;transform:translateY(-4px) scale(.97)}}
.sf__dd--up[open] .sf__menu{animation-name:sfmenuup}
@keyframes sfmenuup{from{opacity:0;transform:translateY(4px) scale(.97)}}
.sf__menu a{display:flex;align-items:center;gap:10px;min-height:46px;padding:0 12px;border-radius:11px;color:var(--ink-2);
  font-size:15px;line-height:20px;transition:background-color .12s,color .12s}
.sf__menu a .ic{width:18px;height:18px;flex:none;color:var(--muted);transition:color .12s}
.sf__menu a:hover,.sf__menu a:focus-visible{background:var(--sunk);color:var(--ink)}
.sf__menu a:hover .ic,.sf__menu a:focus-visible .ic{color:var(--primary)}
.sf__menu a[aria-current=page]{color:var(--primary)}
.sf__menu a[aria-current=page] .ic{color:var(--primary)}
/* the end: the ways to pay in a glass dock (the wallet first, hopping now and then), then the rights */
.sf__end{display:grid;justify-items:center;gap:14px;margin-top:24px;padding-top:22px;border-top:1px solid var(--line);text-align:center}
.sf__pay-h{margin:0;color:var(--ink-2);font:700 15px/22px var(--f-head)}
.sf__dock{display:flex;align-items:flex-end;gap:8px;margin:0;padding:12px 12px 10px;list-style:none;border:1px solid rgba(255,232,206,.14);
  border-radius:24px;background:linear-gradient(180deg,rgba(255,240,224,.08),rgba(255,240,224,.03));
  box-shadow:inset 0 1px 0 rgba(255,240,224,.1),0 22px 40px -22px rgba(0,0,0,.9)}
.sf__dock li{display:grid;justify-items:center;gap:6px;width:58px}
.sf__tile{width:56px;height:56px;display:grid;place-items:center;border-radius:16px;background:#FFFCF8;color:#2A1B10;
  box-shadow:0 10px 16px -10px rgba(0,0,0,.8);transform-origin:50% 100%;transition:transform .25s var(--ease)}
.sf__tile svg{width:28px;height:28px}
.sf__dock .is-wallet .sf__tile{background:linear-gradient(140deg,#E8A46E,#A85C2C);color:#1E120A}
.sf__tl{color:var(--ink-2);font:600 12px/16px var(--f-text);white-space:nowrap}
@media (hover:hover){
  .sf__dock li:hover .sf__tile{transform:translateY(-8px) scale(1.18)}
  .sf__dock li:hover+li .sf__tile,.sf__dock li:has(+li:hover) .sf__tile{transform:translateY(-3px) scale(1.07)}
}
.sf__notes{display:grid;justify-items:center;gap:6px;margin:0;padding:0;list-style:none;color:var(--muted);font-size:13px;line-height:20px}
.sf__notes li{display:flex;align-items:center;gap:7px;white-space:nowrap}
.sf__notes .ic{width:15px;height:15px;flex:none;color:var(--primary)}
.sf__copy{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:4px 10px;width:100%;margin:4px 0 0;padding-top:16px;
  border-top:1px solid var(--line);color:var(--muted);font-size:13px;line-height:20px}
.sf__copy span::before{content:"";display:inline-block;width:1px;height:12px;margin-inline-end:10px;background:var(--line-2);vertical-align:-1px}
@media (max-width:379px){.sf__dock{gap:6px;padding:10px 10px 8px}.sf__dock li{width:52px}.sf__tile{width:50px;height:50px;border-radius:14px}
  .sf__tile svg{width:25px;height:25px}.sf__tl{font-size:11px}}
.sf--idle .sf__waves use,.sf--idle .sf__help-ic::after{animation-play-state:paused}
@media (min-width:960px){
  .sf{margin-top:56px}
  .sf__waves{height:76px}
  .sf__body{padding:12px 0 32px}
  .sf__top{display:grid;grid-template-columns:minmax(0,380px) 1fr;align-items:start;gap:56px}
  .sf__dds{grid-template-columns:repeat(4,minmax(0,1fr));margin-top:0}
  .sf__dd:nth-child(even) .sf__menu{inset-inline-start:0;inset-inline-end:auto}
  .sf__dd:nth-child(n+3) .sf__menu{inset-inline-start:auto;inset-inline-end:0}
  .sf__end{margin-top:30px}
  .sf__notes{display:flex;gap:24px}
  .sf__dock{gap:14px;padding:14px 18px 12px}
  .sf__dock li{width:76px}
  .sf__tile{width:66px;height:66px;border-radius:18px}
  .sf__tile svg{width:32px;height:32px}
  .sf__tl{font-size:13px}
}
@media (prefers-reduced-motion:reduce){.sf__waves use,.sf__help-ic::after,.sf__dd[open] .sf__menu{animation:none}.sf__ddbtn>.ic,.sf__tile{transition:none}}
.badge{display:inline-flex;align-items:center;gap:4px;height:26px;padding:0 10px;border-radius:var(--r-pill);font:700 12px/1 var(--f-text);white-space:nowrap}
.badge .ic{width:14px;height:14px}
.badge--gold{background:var(--accent-tint);color:var(--warn)}
.badge--ok{background:var(--ok-bg);color:var(--ok)}
.badge--wait{background:var(--warn-bg);color:var(--warn)}
.badge--wait::before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor;animation:blink 1.4s ease-in-out infinite}
.badge--bad{background:var(--bad-bg);color:var(--bad)}
/* game cards: the picture (3:4) over the name, three to a row on phones */
.tiles{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;list-style:none;margin:0;padding:0}
.tile{display:flex;flex-direction:column;height:100%;border-radius:var(--r-card);overflow:hidden;background:var(--surface);color:var(--ink);
  border:1px solid var(--line);box-shadow:var(--shadow);transition:transform .2s var(--ease),box-shadow .2s,border-color .2s}
.tile:hover{border-color:var(--line-2);box-shadow:var(--shadow-lift);transform:translateY(-2px)}
.tile:active{transform:scale(.97)}
.tile__art{position:relative;display:grid;place-items:center;aspect-ratio:3/4;margin:6px 6px 0;border-radius:13px;overflow:hidden;
  background:linear-gradient(160deg,color-mix(in srgb,var(--c) 85%,#fff),var(--c))}
.tile__art img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.tile__mark{color:#fff;font:700 28px/1 var(--f-text);letter-spacing:.04em;text-shadow:0 2px 10px rgba(0,0,0,.25)}
.tile__name{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:46px;
  padding:9px 10px 11px;font:600 14px/20px var(--f-text);text-align:start}

/* game page */
.game-hero{display:flex;align-items:center;gap:16px;margin-bottom:26px}
.game-hero h1{font-size:28px;line-height:38px}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.tag{display:inline-flex;align-items:center;gap:4px;height:28px;padding:0 11px;border-radius:var(--r-pill);background:var(--surface);
  border:1px solid var(--line-2);color:var(--ink-2);font:500 12px/1 var(--f-text)}
.tag .ic{width:14px;height:14px;color:var(--accent)}
.step{margin-bottom:26px}
.step__t{display:flex;align-items:center;gap:10px;font-size:20px;line-height:28px;margin-bottom:14px}
.step__n{display:grid;place-items:center;width:28px;height:28px;border-radius:50%;background:var(--ink);color:var(--bg);font:700 14px/1 var(--f-num)}
/* steps count themselves, so a hidden one (the quantity of a single pack) leaves no gap */
.buy{counter-reset:step}
.buy>.step{counter-increment:step}
.buy .step__n::before{content:counter(step)}
.qty-under{margin-top:16px}
.step--qty .qty-word{display:none}  /* the step's title already says it */
.packs{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}
/* a pack is a ticket: notched sides, the price below a perforated line */
.pack{position:relative;display:grid;gap:2px;padding:14px 16px 12px;border-radius:16px;background:var(--surface);
  border:1.5px solid var(--line-2);cursor:pointer;isolation:isolate;
  transition:border-color .15s,background-color .15s,transform .15s var(--ease),box-shadow .15s}
.pack::before,.pack::after{content:"";position:absolute;top:calc(100% - 52px);width:calc(var(--notch)*2);height:calc(var(--notch)*2);
  border-radius:50%;background:var(--bg);border:1.5px solid var(--line-2);z-index:1;transition:border-color .15s}
.pack::before{inset-inline-start:calc(var(--notch)*-1 - .75px);clip-path:inset(0 0 0 50%)}
.pack::after{inset-inline-end:calc(var(--notch)*-1 - .75px);clip-path:inset(0 50% 0 0)}
[dir=rtl] .pack::before{clip-path:inset(0 50% 0 0)}
[dir=rtl] .pack::after{clip-path:inset(0 0 0 50%)}
.pack:hover{border-color:#6A5645;box-shadow:var(--shadow)}
.pack:active{transform:scale(.98)}
.pack input{position:absolute;opacity:0;pointer-events:none}
.pack__coin{width:30px;height:30px;margin-bottom:6px;border-radius:50%;display:grid;place-items:center;
  background:radial-gradient(circle at 35% 30%,#FFD58A,var(--gold) 60%,#C77F1A);color:var(--ink);
  box-shadow:inset 0 -2px 0 rgba(0,0,0,.12),0 2px 4px -2px rgba(150,90,20,.6)}
.pack__coin .ic{width:17px;height:17px}
.pack__amt{justify-self:start;font:700 26px/32px var(--f-num);font-variant-numeric:tabular-nums lining-nums;color:var(--ink)}
.pack__unit{color:var(--muted);font-size:13px;line-height:18px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pack__name{text-align:right;font:700 17px/24px var(--f-text);color:var(--ink);overflow-wrap:anywhere}
/* the owner's size for pack names (per game): small, medium (the default), large */
.pack--s .pack__amt{font-size:22px;line-height:28px}
.pack--s .pack__name{font-size:15px;line-height:22px}
.pack--l .pack__amt{font-size:32px;line-height:40px}
.pack--l .pack__name{font-size:20px;line-height:28px}
.pack__price{margin-top:10px;padding-top:9px;border-top:1.5px dashed var(--line-2);font:700 15px/22px var(--f-num);color:var(--ink);
  font-variant-numeric:tabular-nums;transition:color .15s,border-color .15s}
.pack__check{position:absolute;top:10px;inset-inline-end:10px;display:grid;place-items:center;width:24px;height:24px;border-radius:50%;
  border:1.5px solid var(--line-2);color:var(--on-primary);background:var(--surface)}
.pack__check .ic{width:14px;height:14px;opacity:0}
.pack:has(input:checked){border-color:var(--primary);background:var(--lit);box-shadow:0 0 0 3px var(--primary-tint)}
.pack:has(input:checked)::before,.pack:has(input:checked)::after{border-color:var(--primary)}
.pack:has(input:checked) .pack__price{color:var(--primary);border-color:color-mix(in srgb,var(--primary) 45%,transparent)}
.pack:has(input:checked) .pack__check{background:var(--primary);border-color:var(--primary);animation:pop .25s var(--ease)}
.pack:has(input:checked) .pack__check .ic{opacity:1}
.pack:has(input:focus-visible){outline:2.5px solid var(--primary);outline-offset:3px}
/* the eye beside a pack: its details in a sheet, without picking it */
.pack-slot{position:relative;display:grid}
.pack__info{position:absolute;z-index:2;bottom:8px;inset-inline-end:8px;display:grid;place-items:center;width:36px;height:36px;
  border:0;border-radius:50%;color:var(--ink-2);background:var(--sunk);cursor:pointer;transition:color .15s,background-color .15s}
.pack__info .ic{width:18px;height:18px}
.pack__info:hover{color:var(--primary);background:var(--primary-tint)}
/* the provider's packs: a card with the pack's picture (or its number) in a square tile,
   lit copper when picked */
.packs--cards{row-gap:24px;padding-top:12px}
.gcard{position:relative;display:grid;align-content:start;gap:8px;padding:8px 8px 14px;border-radius:22px;background:var(--surface);
  border:1.5px solid var(--line);box-shadow:inset 0 1px 0 rgba(255,255,255,.035),0 14px 26px -20px rgba(0,0,0,.9);cursor:pointer;
  transition:border-color .18s,background-color .18s,box-shadow .18s,transform .18s var(--ease)}
.gcard:hover{border-color:var(--line-2);transform:translateY(-2px)}
.gcard:active{transform:scale(.98)}
.gcard input{position:absolute;opacity:0;pointer-events:none}
.gcard__tile{position:relative;display:grid;place-items:center;aspect-ratio:1/1;border-radius:16px;overflow:hidden;
  background:radial-gradient(90% 80% at 50% 36%,#3A2C21 0%,#271E17 58%,#1A1410 100%);
  box-shadow:inset 0 0 0 1px rgba(226,150,95,.1),inset 0 -18px 28px -20px rgba(0,0,0,.7);transition:background .2s}
.gcard__num{font:700 44px/1 var(--f-num);font-variant-numeric:tabular-nums lining-nums;letter-spacing:-.02em;color:var(--ink);
  text-shadow:0 2px 14px rgba(0,0,0,.55);transition:color .18s}
.gcard--s .gcard__num{font-size:36px}
.gcard--l .gcard__num{font-size:52px}
.gcard__img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.gcard__unit{font:700 12px/16px var(--f-text);color:var(--muted);transition:color .18s}
/* the eye and the tick sit in the tile's top corners: the number and its unit keep below them */
.gcard--face .gcard__tile{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;padding-top:22%}
.gcard--face .gcard__price{justify-content:center}
.gcard:has(input:checked) .gcard__unit{color:color-mix(in srgb,var(--primary) 70%,var(--ink))}
.gcard__coin{width:56px;height:56px;border-radius:50%;display:grid;place-items:center;color:#3A2410;
  background:radial-gradient(circle at 35% 30%,#FFD58A,var(--gold) 60%,#C77F1A);box-shadow:inset 0 -3px 0 rgba(0,0,0,.16)}
.gcard__coin .ic{width:30px;height:30px}
.gcard__tick{position:absolute;top:8px;inset-inline-start:8px;display:grid;place-items:center;width:26px;height:26px;border-radius:50%;
  background:var(--primary);color:var(--on-primary);box-shadow:0 2px 8px -2px rgba(0,0,0,.6);
  opacity:0;transform:scale(.6);transition:opacity .18s,transform .18s var(--ease)}
.gcard__tick .ic{width:15px;height:15px}
.gcard__row{display:flex;align-items:center;justify-content:space-between;gap:6px;padding-inline:6px;min-width:0}
.gcard__name{flex:1;min-width:0;font:700 15px/22px var(--f-text);color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.gcard--wrap .gcard__row{flex-wrap:wrap;align-items:flex-start;row-gap:6px}
.gcard--wrap .gcard__name{flex-basis:100%;white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;line-clamp:2}
.gcard__price{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 8px;padding-inline:6px}
.gcard__price b{font:700 18px/24px var(--f-num);font-variant-numeric:tabular-nums;color:var(--ink);transition:color .18s}
.gcard__was{color:var(--muted);font:500 13px/18px var(--f-num);text-decoration:line-through;text-decoration-thickness:1.5px}
.gcard__off{position:absolute;z-index:2;top:-13px;left:50%;transform:translateX(-50%);padding:3px 11px;border-radius:10px;
  background:linear-gradient(135deg,#F2B07C,var(--primary));color:var(--on-primary);font:700 14px/20px var(--f-num);white-space:nowrap;
  box-shadow:0 6px 16px -6px rgba(226,150,95,.7)}
.gcard:has(input:checked){border-color:var(--primary);background:var(--lit);
  box-shadow:0 0 0 3px var(--primary-tint),0 0 38px -8px rgba(226,150,95,.5)}
.gcard:has(input:checked) .gcard__tile{background:radial-gradient(90% 80% at 50% 36%,#5A3E2B 0%,#33251B 58%,#211912 100%)}
.gcard:has(input:checked) .gcard__num,.gcard:has(input:checked) .gcard__price b{color:var(--primary)}
.gcard:has(input:checked) .gcard__tick{opacity:1;transform:none}
.gcard:has(input:focus-visible){outline:2.5px solid var(--primary);outline-offset:3px}
.pack-slot--card .pack__info{top:16px;bottom:auto;inset-inline-end:16px;width:32px;height:32px;color:var(--ink);
  background:rgba(21,17,14,.72);border:1px solid rgba(255,255,255,.1);box-shadow:0 2px 8px -3px rgba(0,0,0,.7);
  -webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px)}
.pack-slot--card .pack__info .ic{width:17px;height:17px}
/* three cards to a row on phones, four on wider screens: a game's packs fit on one screen.
   The card keeps its parts, smaller; how a pack is delivered is in its details (the eye) */
.packs--cards{grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;row-gap:18px}
.packs--cards .gcard{gap:5px;padding:5px 5px 9px;border-radius:16px}
.packs--cards .gcard__tile{border-radius:12px}
.packs--cards .gcard__num{font-size:28px}
.packs--cards .gcard--s .gcard__num{font-size:24px}
.packs--cards .gcard--l .gcard__num{font-size:31px}
.packs--cards .gcard__coin{width:40px;height:40px}
.packs--cards .gcard__coin .ic{width:22px;height:22px}
.packs--cards .gcard__row{flex-wrap:wrap;gap:2px 4px;padding-inline:3px}
.packs--cards .gcard__name{font-size:13px;line-height:18px}
.packs--cards .gcard__unit{font-size:11px;line-height:14px}
.packs--cards .gcard__price{padding-inline:3px;gap:0 6px}
.packs--cards .gcard__price b{font-size:14px;line-height:20px}
.packs--cards .gcard__was{font-size:11px;line-height:16px}
.packs--cards .gcard__off{top:-11px;padding:2px 8px;border-radius:8px;font-size:12px;line-height:17px}
.packs--cards .gcard__tick{top:5px;inset-inline-start:5px;width:22px;height:22px}
.packs--cards .gcard__tick .ic{width:13px;height:13px}
.packs--cards .pack-slot--card .pack__info{top:9px;inset-inline-end:9px;width:26px;height:26px}
.packs--cards .pack-slot--card .pack__info .ic{width:14px;height:14px}
/* the ID sheet: on the provider's games after «اشحن الحين», and in the cart to change an ID.
   Three quarters of a phone's height, the pack on top, the warning under the field */
.sheet--id .sheet__panel{height:95dvh;max-height:95dvh}
.sheet--id .sheet__body{display:grid;align-content:start;gap:16px;padding-top:4px}
.isheet__pick{display:flex;align-items:center;gap:12px;padding:10px;border-radius:16px;background:var(--sunk)}
.isheet__pic{flex:none;width:56px;height:56px;border-radius:12px;overflow:hidden;display:grid;place-items:center;
  background:radial-gradient(90% 80% at 50% 36%,#3A2C21 0%,#271E17 58%,#1A1410 100%)}
.isheet__pic img{width:100%;height:100%;object-fit:cover}
.isheet__pic b{font:700 17px/1 var(--f-num);color:var(--ink)}
.isheet__what{display:grid;min-width:0}
.isheet__what b{font:700 16px/24px var(--f-text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.isheet__what small{font:700 15px/22px var(--f-num);color:var(--primary)}
.isheet__card{display:grid;gap:14px}
.isheet__card.is-bare{display:none}
.isheet__card .field input{font-size:18px;height:54px;letter-spacing:.02em}
.ncheck{display:grid;gap:8px;margin-top:-4px}
.ncheck__go{justify-self:start;gap:8px}
.ncheck__go .ic{width:18px;height:18px}
.ncheck__out{margin:0;display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;font-size:15px;line-height:22px;color:var(--muted)}
.ncheck__out:empty{display:none}
.ncheck__out .ic{width:18px;height:18px;flex:none}
.ncheck__out bdi{font-weight:700}
.ncheck__out small{flex-basis:100%;color:var(--muted);font-size:13px}
.ncheck__out.ok{color:var(--ok)}
.ncheck__out.bad{color:var(--bad);font-weight:600}
.ncheck__out.warn{color:var(--warn)}
.ncheck__out a{color:var(--primary);font-weight:700;text-decoration:underline}
.warnbox{display:flex;gap:10px;padding:12px 14px;border-radius:14px;background:var(--warn-bg);color:var(--ink-2);
  border:1px solid color-mix(in srgb,var(--warn) 35%,transparent)}
.warnbox>.ic{flex:none;width:20px;height:20px;margin-top:2px;color:var(--warn)}
.warnbox b{display:block;color:var(--warn);font:700 15px/22px var(--f-text)}
.warnbox ul{margin:4px 0 0;padding-inline-start:18px;display:grid;gap:2px;font-size:14px;line-height:22px}
/* the cart: lines grouped by game, each with its picture */
.cgroups{display:grid;gap:14px}
.cgroup{border-radius:var(--r-card);background:var(--surface);border:1px solid var(--line);box-shadow:var(--shadow);overflow:hidden}
.cgroup__t{padding:12px 16px;border-bottom:1px solid var(--line);color:var(--ink-2);font:600 14px/20px var(--f-text)}
.citem{display:grid;gap:12px;padding:14px 16px}
.citem+.citem{border-top:1px solid var(--line)}
.citem--bad{background:var(--bad-bg)}
.citem__top{display:flex;align-items:center;gap:12px;min-width:0}
.citem__pic{flex:none;width:64px;height:64px;border-radius:14px;overflow:hidden;display:grid;place-items:center;
  background:radial-gradient(90% 80% at 50% 36%,#3A2C21 0%,#271E17 58%,#1A1410 100%);box-shadow:inset 0 0 0 1px rgba(226,150,95,.1)}
.citem__pic img{width:100%;height:100%;object-fit:cover}
.citem__pic b{font:700 18px/1 var(--f-num);color:var(--ink)}
.citem__pic .ic{width:24px;height:24px;color:var(--muted)}
.citem__name{flex:1;min-width:0;font:700 16px/24px var(--f-text)}
.citem__fold{flex:none;display:grid;place-items:center;width:40px;height:40px;border:0;border-radius:12px;background:transparent;color:var(--ink-2);cursor:pointer}
.citem__fold:hover{background:var(--sunk)}
.citem__fold .ic{width:20px;height:20px;transform:rotate(-90deg);transition:transform .2s var(--ease)}
.citem__fold[aria-expanded="false"] .ic{transform:rotate(90deg)}
.citem__row{display:flex;align-items:center;justify-content:space-between;gap:12px}
.citem__price{font:700 18px/24px var(--f-num);font-variant-numeric:tabular-nums;white-space:nowrap}
.cstep{display:inline-flex;align-items:center;gap:6px}
.cstep button{display:grid;place-items:center;width:38px;height:38px;border-radius:11px;border:1px solid var(--line-2);background:transparent;color:var(--ink);cursor:pointer}
.cstep button:hover:not(:disabled){border-color:var(--primary);color:var(--primary)}
.cstep button:disabled{opacity:.35;cursor:not-allowed}
.cstep button .ic{width:16px;height:16px}
.cstep output,.citem__one{display:grid;place-items:center;min-width:48px;height:38px;padding:0 12px;border-radius:11px;background:var(--sunk);
  font:700 16px/1 var(--f-num);font-variant-numeric:tabular-nums}
.citem__one small{font:500 12px/1 var(--f-text);color:var(--muted);margin-inline-end:4px}
.citem__more{display:grid;gap:4px;padding-top:10px;border-top:1px dashed var(--line-2)}
.citem__more>small{color:var(--muted);font-size:14px;line-height:22px}
.citem__more>small b{color:var(--ink);font-weight:600}
.citem__more>small.ok{color:var(--ok)}
.citem__more>small.bad{color:var(--bad);font-weight:600}
.citem__acts{display:flex;flex-wrap:wrap;gap:4px 18px;margin-top:4px}
.citem__acts button{display:inline-flex;align-items:center;gap:6px;min-height:40px;padding:0;border:0;background:none;color:var(--primary);
  font:600 14px/20px var(--f-text);cursor:pointer}
.citem__acts button .ic{width:17px;height:17px}
.citem__acts button.del{color:var(--muted)}
.citem__acts button.del:hover{color:var(--bad)}
/* how many: minus, the number, plus */
.stepper{display:grid;grid-template-columns:52px minmax(0,1fr) 52px;height:52px;border:1.5px solid var(--line-2);border-radius:var(--r-field);
  overflow:hidden;background:var(--surface);transition:border-color .15s,box-shadow .15s}
.stepper:focus-within{border-color:var(--primary);box-shadow:0 0 0 4px var(--primary-tint)}
.stepper button{display:grid;place-items:center;border:0;color:var(--primary);background:var(--sunk);cursor:pointer;transition:background-color .15s,color .15s}
.stepper button .ic{width:20px;height:20px}
.stepper button:hover{background:var(--primary-tint)}
.stepper button:disabled{color:#5E4D40;background:var(--sunk);cursor:not-allowed}
.field .stepper input{height:auto;border:0;border-radius:0;padding:0;text-align:center;font:700 19px/1 var(--f-num);box-shadow:none;
  -moz-appearance:textfield;appearance:textfield}
.stepper input::-webkit-inner-spin-button,.stepper input::-webkit-outer-spin-button{-webkit-appearance:none;margin:0}
.field small{color:var(--muted);font-weight:500}
/* a pack's details: a sheet from the bottom, about half the screen */
.sheet{position:fixed;inset:0;z-index:90;display:flex;align-items:flex-end;justify-content:center}
.sheet__scrim{position:absolute;inset:0;background:rgba(0,0,0,.62);opacity:0;transition:opacity .22s}
.sheet__panel{position:relative;outline:0;display:grid;grid-template-rows:auto minmax(0,1fr) auto;width:100%;max-width:560px;max-height:min(70vh,640px);
  border-radius:24px 24px 0 0;background:var(--surface);box-shadow:0 -16px 40px -16px rgba(0,0,0,.8);
  transform:translateY(100%);transition:transform .26s var(--ease)}
.sheet.is-open .sheet__scrim{opacity:1}
.sheet.is-open .sheet__panel{transform:none}
.sheet__grab{width:44px;height:5px;margin:10px auto 2px;border-radius:5px;background:var(--line-2)}
.sheet__x{position:absolute;top:12px;inset-inline-end:12px;display:grid;place-items:center;width:40px;height:40px;border:0;border-radius:50%;
  color:var(--ink-2);background:var(--sunk);cursor:pointer;transition:background-color .15s,color .15s}
.sheet__x:hover{background:var(--primary-tint);color:var(--primary)}
.sheet__x .ic{width:18px;height:18px}
.sheet__body{overflow-y:auto;overscroll-behavior:contain;padding:8px 20px 18px}
.sheet__t{font-size:21px;line-height:30px;padding-inline-end:48px}
.sheet__meta{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin-top:6px}
.sheet__price{font:700 19px/28px var(--f-num);color:var(--primary)}
.sheet__price small{font:500 13px/1 var(--f-text);color:var(--muted)}
.sheet__foot{padding:12px 20px calc(14px + env(safe-area-inset-bottom));border-top:1px solid var(--line);background:var(--surface)}
.sheet__foot--two{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:10px}
.sheet__foot--two .btn{padding:0 12px;white-space:nowrap}
/* the owner's description: paragraphs, a small heading, a list, a note in a box */
.rt{color:var(--ink-2);font-size:15px;line-height:25px}
.rt p+p,.rt p+ul,.rt ul+p{margin-top:8px}
.rt b{color:var(--ink);font-weight:700}
.rt-h{margin:14px 0 4px;font:700 16px/24px var(--f-text);color:var(--primary)}
.rt-h:first-child{margin-top:0}
.rt-list{margin:6px 0 0;padding-inline-start:20px}
.rt-list li{margin-top:2px}
.rt-list li::marker{color:var(--primary)}
.rt-note{margin-top:10px;padding:10px 12px;border-radius:12px;background:var(--primary-tint);color:var(--ink);font-size:14px;line-height:23px}
.sheet__desc{margin-top:14px}
.dfacts{margin:14px 0 0}
.dfacts>div{display:grid;grid-template-columns:38px minmax(0,1fr);column-gap:12px;padding:13px 0;border-top:1px solid var(--line)}
.dfacts__ic{grid-row:span 2;display:grid;place-items:center;width:38px;height:38px;border-radius:50%;background:var(--primary-tint);color:var(--primary)}
.dfacts__ic .ic{width:18px;height:18px}
.dfacts dt{font:700 15px/22px var(--f-text);color:var(--ink)}
.dfacts dd{margin:2px 0 0;color:var(--ink-2);font-size:14px;line-height:23px}
.dfacts dd a{color:var(--primary);font-weight:600;text-decoration:underline;text-underline-offset:3px}
.no-scroll,.no-scroll body{overflow:hidden}
.card{background:var(--surface);border-radius:var(--r-card);padding:18px;border:1px solid var(--line);box-shadow:var(--shadow);display:grid;gap:14px}
.buy [data-fields-box]{display:grid;gap:14px}
.buy [data-fields-box]:empty{display:none}
/* nothing to fill (a code): the card is only the note on how it arrives */
.card.is-bare{background:var(--sunk);border:1.5px dashed var(--line-2);box-shadow:none;padding:14px 16px}
.card.is-bare .hint{color:var(--ink-2)}
/* the buy bar follows the form and sticks above the tabs while it scrolls,
   so it never covers the player ID field at the end */
.buybar{position:sticky;bottom:calc(var(--tabbar) + env(safe-area-inset-bottom));z-index:25;margin:10px -16px 0;
  padding:12px 16px;background:color-mix(in srgb,var(--surface) 94%,transparent);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);
  border-top:1px solid var(--line);box-shadow:var(--shadow-bar)}
.buybar__in{display:flex;align-items:center;gap:10px}
.buybar__sum{flex:1;min-width:0;display:grid}
.buybar__sum small{color:var(--muted);font-size:13px;line-height:18px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.buybar__sum b{font:700 22px/30px var(--f-num);font-variant-numeric:tabular-nums;white-space:nowrap}
.buybar__sum .buybar__time{display:flex;align-items:center;gap:4px;margin-top:1px;color:var(--ink-2);font-size:12px}
.buybar__time .ic{width:13px;height:13px;flex:none;color:var(--primary)}
.buybar__time span{overflow:hidden;text-overflow:ellipsis}
.buybar .btn--primary{padding:0 18px;white-space:nowrap;flex:none}
.buybar .iconbtn{width:52px;height:52px;border-radius:var(--r-btn);flex:none}
.plus-dot{position:absolute;top:6px;inset-inline-start:8px;width:16px;height:16px;border-radius:50%;background:var(--accent);color:var(--ink);
  font:700 13px/16px var(--f-num);text-align:center}
.buy .field input{scroll-margin-bottom:180px;scroll-margin-top:80px}
.page:has(.buybar){padding-bottom:0}

/* cart */
.checkout{margin-top:16px}
.sum{display:flex;justify-content:space-between;align-items:baseline}
.sum span{font-weight:600}
.sum b{font:700 24px/32px var(--f-num);font-variant-numeric:tabular-nums}
.sum--muted{color:var(--muted)}
.sum--muted span{font-weight:400}
.sum--muted b{font-size:16px;line-height:24px;color:var(--ink-2)}
.pay{border:0;margin:0;padding:0;display:grid;gap:10px}
.pay legend{font:600 14px/22px var(--f-text);margin-bottom:8px;padding:0;color:var(--ink-2)}
.opt{display:flex;align-items:center;gap:12px;padding:14px;border-radius:var(--r-card);border:1.5px solid var(--line-2);background:var(--surface);
  cursor:pointer;transition:border-color .15s,background-color .15s}
.opt:hover{border-color:#6A5645}
.opt input{width:20px;height:20px;accent-color:var(--primary);margin:0;flex:none}
.opt__t{display:grid;flex:1;min-width:0}
.opt__t b{font:600 15px/22px var(--f-text)}
.opt__t small{color:var(--muted);font-size:13px;line-height:20px}
.opt .ic{color:var(--ink-2)}
.opt:has(input:checked){border-color:var(--primary);background:var(--lit);box-shadow:0 0 0 3px var(--primary-tint)}
.opt:has(input:checked) .ic{color:var(--primary)}
.opt:has(input:disabled){opacity:.5;cursor:default}
.secure{display:flex;justify-content:center;align-items:center;gap:6px;color:var(--muted);font-size:13px;line-height:20px}
.secure .ic{width:16px;height:16px;color:var(--ok)}
.consent{color:var(--muted);font-size:13px;line-height:21px;text-align:center}
.consent a{color:var(--primary);font-weight:600}

/* sign in, messages */
.narrow{max-width:460px}
.auth{display:grid;gap:18px;padding:26px 22px;border-radius:22px;background:var(--surface);border:1px solid var(--line);box-shadow:var(--shadow)}
.auth__ic{display:grid;place-items:center;width:58px;height:58px;border-radius:50%;background:var(--primary-tint);color:var(--primary);
  box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--primary) 25%,transparent)}
.auth__ic .ic{width:28px;height:28px}
.auth h1{font-size:26px;line-height:36px}
.auth form{display:grid;gap:14px}
.steps{list-style:none;margin:0;padding:0;display:grid;gap:10px;counter-reset:s}
.steps li{display:flex;gap:10px;align-items:flex-start;color:var(--ink-2);font-size:15px;line-height:24px}
.steps li::before{counter-increment:s;content:counter(s);flex:none;display:grid;place-items:center;width:24px;height:24px;border-radius:50%;
  background:var(--sunk);border:1px solid var(--line-2);font:700 12px/1 var(--f-num);color:var(--ink)}
.btn--tg{background:#1877B0;border-color:#1877B0;color:#fff}
.btn--tg:hover{background:#14659A;border-color:#14659A}
.code{letter-spacing:.5em;text-align:center;font:700 24px/1 var(--f-num)!important}
.auth__hint{font-size:13px;line-height:22px}
.auth__who{display:grid;gap:8px;padding:14px;border-radius:16px;background:var(--sunk);border:1px solid var(--line-2);font-size:15px;line-height:24px}
.auth__who b{color:var(--ink)}
.auth__warn{color:var(--warn,#E3B341);font-size:14px;line-height:22px}

/* order cards (my orders, an order, the receipts) */
.ocards{list-style:none;margin:0;padding:0;display:grid;gap:12px}
.ocard{padding:16px;border-radius:var(--r-card);background:var(--surface);border:1px solid var(--line);box-shadow:var(--shadow)}
.ocard__head{display:flex;align-items:center;gap:12px}
.ocard__head .app-ic{width:50px;height:50px;border-radius:15px;flex:none;font-size:15px}
.ocard__title{flex:1;min-width:0;display:grid;gap:2px}
.ocard__title b{font:700 16px/24px var(--f-text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ocard__title small{display:flex;align-items:center;gap:4px;color:var(--muted);font-size:13px;line-height:18px}
.ocard__title small .ic{width:14px;height:14px}
.ocard__rows{margin-top:12px;padding-top:12px;border-top:1.5px dashed var(--line-2);display:grid;gap:6px}
.ocard__row{display:flex;justify-content:space-between;gap:12px;font-size:14px;line-height:22px}
.ocard__row span{color:var(--muted);flex:none}
.ocard__row b{font-weight:600;text-align:end;word-break:break-all}
.ocard__row b.num{font-weight:700}
.ocard__note{display:flex;align-items:center;gap:6px;margin:12px 0 0;padding:9px 12px;border-radius:12px;
  background:var(--ok-bg);color:var(--ok);font-size:13px;line-height:20px}
.ocard__note .ic{width:16px;height:16px;flex:none}
.ocard__note--bad{background:var(--bad-bg);color:var(--bad)}
.ocard--link{cursor:pointer;transition:box-shadow .2s,border-color .2s,transform .15s var(--ease)}
.ocard--link:hover{border-color:var(--line-2);box-shadow:var(--shadow-lift)}
.ocard--link:active{transform:scale(.995)}
.ocard__open{display:flex;align-items:center;justify-content:center;gap:4px;margin:12px -16px -16px;padding:12px;
  border-top:1px solid var(--line);border-radius:0 0 var(--r-card) var(--r-card);color:var(--primary);font:700 14px/20px var(--f-text);
  transition:background-color .15s}
.ocard__open:hover{background:var(--primary-tint)}
.ocard__open .ic{width:18px;height:18px}
.more-orders{margin-top:16px}
.ocard--skip{opacity:.75;border-style:dashed}
.ocard--skip .ocard__head{justify-content:space-between}
/* a code is a ticket too: notched, on a copper perforated edge */
.codebox{position:relative;display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"label copy" "code code";
  align-items:center;gap:6px 10px;margin-top:12px;padding:10px 16px 14px;
  border:1.5px dashed color-mix(in srgb,var(--primary) 55%,transparent);border-radius:14px;background:var(--lit)}
.codebox::before,.codebox::after{content:"";position:absolute;top:50%;width:14px;height:14px;margin-top:-7px;border-radius:50%;
  background:var(--surface);border:1.5px dashed color-mix(in srgb,var(--primary) 55%,transparent)}
.codebox::before{inset-inline-start:-7.75px;clip-path:inset(0 0 0 50%)}
.codebox::after{inset-inline-end:-7.75px;clip-path:inset(0 50% 0 0)}
[dir=rtl] .codebox::before{clip-path:inset(0 50% 0 0)}
[dir=rtl] .codebox::after{clip-path:inset(0 0 0 50%)}
.codebox__label{grid-area:label;font-size:13px;color:var(--muted)}
.codebox .copy{grid-area:copy}
/* the code on one line; past the width it breaks at its dashes (<wbr>), only then anywhere */
.codebox b{grid-area:code;min-width:0;font:700 17px/26px var(--f-code);letter-spacing:.04em;text-align:center;
  white-space:normal;word-break:normal;overflow-wrap:anywhere;color:var(--ink)}
.codebox--text b{text-align:start;white-space:pre-wrap;font-size:15px;line-height:24px;letter-spacing:.02em}
.copy{flex:none;display:inline-flex;align-items:center;gap:4px;height:38px;padding:0 13px;border:1px solid var(--line-2);
  border-radius:var(--r-pill);background:var(--surface);color:var(--ink);font:600 12px/1 var(--f-text);cursor:pointer;
  transition:border-color .15s,color .15s}
.copy:hover{border-color:var(--primary);color:var(--primary)}
.copy .ic{width:15px;height:15px}
.ocard__more{margin-top:10px}
.ocard__more summary{cursor:pointer;color:var(--muted);font-size:13px;line-height:18px;width:max-content;padding:11px 0;margin:-11px 0}
.ocard__more summary:hover{color:var(--primary)}
.ocard__id{display:flex;align-items:center;gap:8px;margin-top:6px}
.ocard__id code{flex:1;min-width:0;font-size:12px;color:var(--muted);word-break:break-all}

/* ⭐ ratings (ratings.py): the game's under its name, the stars to pick under an order, the ones given */
.star{width:18px;height:18px;flex:none;fill:currentColor}
.grate{display:flex;align-items:center;gap:6px;margin-top:2px;font-size:14px;line-height:22px}
.grate__stars{position:relative;display:inline-flex;flex:none}
.grate__bg,.grate__fg{display:flex;gap:2px}
.grate__bg{color:#5E4E41}
.grate__fg{position:absolute;inset-block:0;inset-inline-start:0;width:var(--fill);overflow:hidden;color:var(--gold)}
.grate .star{width:17px;height:17px}
.grate b{color:var(--ink);font:700 15px/22px var(--f-num)}
.grate small{color:var(--muted);font-size:13px}
.rate{gap:14px}
/* 5 to 1 in the page, laid from the left: 1 sits on the right, and ~ lights the stars before the one picked */
.stars{display:flex;flex-direction:row-reverse;justify-content:center;gap:6px;margin:0;padding:4px 0 0;border:0;min-width:0}
.stars label{display:grid;place-items:center;width:48px;height:48px;border-radius:14px;color:#7A6757;cursor:pointer;
  transition:color .15s,transform .15s var(--ease)}
.stars label .star{width:36px;height:36px}
.stars input:checked~label{color:var(--gold)}
@media (hover:hover){
  .stars:hover label{color:#7A6757}
  .stars label:hover,.stars label:hover~label{color:var(--gold)}
}
.stars label:active{transform:scale(.9)}
.stars input:focus-visible+label{outline:2.5px solid var(--primary);outline-offset:2px}
.stars__say{min-height:22px;text-align:center;font:600 15px/22px var(--f-text);color:var(--ink)}
.stars__say span{display:none}
.stars__say [data-s="0"]{display:inline;color:var(--muted);font-weight:500;font-size:14px}
/* the word for the pick, and the note only from 3 stars down (without :has, the note always shows) */
.rate--new:has(.stars input:checked) .stars__say [data-s="0"]{display:none}
.rate--new:has(#rs1:checked) [data-s="1"],.rate--new:has(#rs2:checked) [data-s="2"],.rate--new:has(#rs3:checked) [data-s="3"],
.rate--new:has(#rs4:checked) [data-s="4"],.rate--new:has(#rs5:checked) [data-s="5"]{display:inline}
.rate--new:not(:has(.stars input:checked)) .rate__note,.rate--new:has(#rs4:checked) .rate__note,
.rate--new:has(#rs5:checked) .rate__note{display:none}
.field span small{color:var(--muted);font-weight:500;font-size:13px}
.field textarea{width:100%;min-height:96px;padding:12px 14px;border:1.5px solid var(--line-2);border-radius:var(--r-field);
  background:var(--surface);color:var(--ink);font:500 15px/24px var(--f-text);resize:vertical;transition:border-color .15s,box-shadow .15s}
.field textarea:focus{outline:none;border-color:var(--primary);box-shadow:0 0 0 4px var(--primary-tint)}
.field textarea::placeholder{color:#958373}
.rate__said{padding:9px 12px;border-radius:12px;font-size:14px;line-height:22px;text-align:center}
.rate__said--ok{background:var(--ok-bg);color:var(--ok)}
.rate__said--bad{background:var(--bad-bg);color:var(--bad)}
.rate__fine{display:flex;align-items:center;justify-content:center;gap:6px;color:var(--muted);font-size:13px;line-height:20px;text-align:center}
.rate__fine .ic{width:16px;height:16px;flex:none;color:var(--ok)}
.rate__done{display:grid;justify-items:center;gap:6px;padding:2px 0}
.rate__given [aria-hidden],.ocard__stars [aria-hidden]{display:inline-flex;gap:4px}
.rate__given .star{width:30px;height:30px;color:#5E4E41}
.rate__done b{font:700 16px/24px var(--f-text)}
.rate__more{display:grid;gap:12px;padding-top:14px;border-top:1.5px dashed var(--line-2)}
.ocard__foot{display:grid;grid-template-columns:1fr 1fr;margin:12px -16px -16px;border-top:1px solid var(--line)}
.ocard__foot .ocard__open{margin:0;border-top:0;border-radius:0}
.ocard__foot>*+*{border-inline-start:1px solid var(--line)}
.ocard__foot>:first-child{border-end-start-radius:var(--r-card)}
.ocard__foot>:last-child{border-end-end-radius:var(--r-card)}
.ocard__rate,.ocard__stars{display:flex;align-items:center;justify-content:center;gap:6px;padding:12px;font:700 14px/20px var(--f-text)}
.ocard__rate{color:var(--gold);transition:background-color .15s}
.ocard__rate:hover{background:color-mix(in srgb,var(--gold) 12%,transparent)}
.ocard__rate .star{width:17px;height:17px}
.ocard__stars [aria-hidden]{gap:2px}
.ocard__stars .star{width:16px;height:16px;color:#5E4E41}
.star.is-on{color:var(--gold)}

/* receipt: the top is torn off the roll */
/* the receipt number: one line of the receipt (copy it), and until when anyone may check it (/v) under it */
.rnum{display:grid;grid-template-columns:auto minmax(0,1fr) auto;grid-template-areas:"k v copy" "note note note";
  align-items:center;gap:2px 10px;margin:0 16px;padding:12px 0 16px;border-top:1.5px dashed var(--line-2)}
.rnum__k{grid-area:k;color:var(--muted);font-size:14px;line-height:22px}
.rnum__v{grid-area:v;justify-self:end;font:600 15px/22px var(--f-num);letter-spacing:.03em;font-variant-numeric:tabular-nums;white-space:nowrap}
.rnum .copy{grid-area:copy;height:32px;padding:0 10px}
.rnum__note{grid-area:note;margin-top:4px;color:var(--muted);font-size:12.5px;line-height:19px}
.rnum__note a{display:inline-block;padding:10px 0;margin:-10px 0;color:var(--primary);font-weight:600;text-decoration:underline;
  text-underline-offset:3px;white-space:nowrap}
.rnum__note bdi{white-space:nowrap}
/* /v: check a receipt */
.lead{margin:-8px 0 18px;color:var(--ink-2);font-size:15px;line-height:25px}
.vform{display:grid;gap:16px}
.vform__who{display:flex;gap:6px;align-items:flex-start;margin:-4px 0 0;color:var(--ink-2);font-size:13px;line-height:21px}
.vform__who .ic{width:16px;height:16px;flex:none;margin-top:2px;color:var(--primary)}
/* a page's title with one action beside it («طلباتي»: check a receipt) */
.page__head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:18px}
.page__head .page__title{margin-bottom:0}
.page__act .ic{width:17px;height:17px}
.field small{color:var(--muted);font-size:13px;line-height:20px}
.field .field__err{color:var(--bad);font-weight:600}
.field input[aria-invalid=true]{border-color:var(--bad)}
.vres{margin-top:18px;padding:18px;border-radius:var(--r-card);border:1px solid var(--line);background:var(--surface)}
.vres h2{display:flex;align-items:center;gap:8px;font-size:19px;line-height:28px}
.vres h2 .ic{width:22px;height:22px;flex:none}
.vres p{margin-top:6px;color:var(--ink-2);font-size:14px;line-height:23px}
.vres--ok{border-color:color-mix(in srgb,var(--ok) 40%,transparent);background:linear-gradient(180deg,var(--ok-bg),var(--surface) 140px)}
.vres--ok h2{color:var(--ok)}
.vres--bad{border-color:color-mix(in srgb,var(--bad) 35%,transparent);background:var(--bad-bg)}
.vres--bad h2{color:var(--bad)}
.vres--wait{border-color:color-mix(in srgb,var(--warn) 35%,transparent);background:var(--warn-bg)}
.vres--wait h2{color:var(--warn)}
.vfacts{margin-top:12px;border-top:1px dashed var(--line-2)}
.vlines{list-style:none;margin:10px 0 0;padding:0;display:grid;gap:10px}
.vline{padding:12px 14px;border-radius:14px;background:var(--bg);border:1px solid var(--line)}
.vline__head{display:flex;justify-content:space-between;align-items:center;gap:10px}
.vline__head b{font:700 15px/22px var(--f-text)}
.vres__foot{font-size:13px}
.rcpt__row .badge--ok{color:var(--ok)}
.rcpt__row .badge--wait{color:var(--warn)}
.rcpt__row .badge--bad{color:var(--bad)}
.rcpt{position:relative;border-radius:var(--r-card);background:var(--surface);border:1px solid var(--line);box-shadow:var(--shadow);overflow:hidden}
.rcpt__hero{padding:30px 20px 20px;text-align:center;background:linear-gradient(180deg,var(--primary-tint),var(--surface) 85%)}
.rcpt__hero--ok{background:linear-gradient(180deg,var(--ok-bg),var(--surface) 85%)}
.rcpt__hero--bad{background:linear-gradient(180deg,var(--bad-bg),var(--surface) 85%)}
.rcpt__check{display:inline-grid;place-items:center;width:74px;height:74px;border-radius:50%;background:var(--primary);color:var(--on-primary);
  box-shadow:0 0 0 8px color-mix(in srgb,var(--primary) 14%,transparent),0 10px 24px -10px rgba(0,0,0,.7)}
.rcpt__hero--ok .rcpt__check{background:var(--ok);box-shadow:0 0 0 8px color-mix(in srgb,var(--ok) 14%,transparent),0 10px 24px -10px rgba(0,0,0,.7)}
.rcpt__hero--bad .rcpt__check{background:var(--bad);box-shadow:0 0 0 8px color-mix(in srgb,var(--bad) 14%,transparent),0 10px 24px -10px rgba(0,0,0,.7)}
.rcpt__hero--wait .rcpt__check .ic{animation:hourglass 2.6s var(--ease) infinite}
@keyframes hourglass{0%,72%{transform:rotate(0)}100%{transform:rotate(180deg)}}
@media (prefers-reduced-motion:reduce){.rcpt__hero--wait .rcpt__check .ic{animation:none}}
.rcpt__check .ic{width:36px;height:36px;stroke-width:2.4}
.rcpt__hero h1{margin:16px 0 4px;font-size:23px;line-height:34px}
.rcpt__hero p{margin:0;color:var(--ink-2);font-size:15px;line-height:24px}
.rcpt__meta{display:flex;flex-wrap:wrap;justify-content:center;gap:8px 18px;padding:14px 16px 18px;color:var(--muted);font-size:13px;
  border-top:1.5px dashed var(--line-2);margin:0 16px}
.rcpt__meta span{display:inline-flex;align-items:center;gap:5px}
.rcpt__meta .ic{width:16px;height:16px;color:var(--primary)}
.rcpt--sum{margin-top:16px;padding:6px 18px}
.rcpt__row{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid var(--line);font-size:14px}
.rcpt__row:last-child{border-bottom:0}
.rcpt__row span{color:var(--muted)}
.rcpt__method{display:inline-flex;align-items:center;gap:6px;font-weight:600}
.rcpt__method .ic{width:18px;height:18px;color:var(--primary)}
.rcpt__total{border-top:1.5px dashed var(--line-2);border-bottom:0}
.rcpt__total span{color:var(--ink);font:700 18px/26px var(--f-head)}
.rcpt__total b{font:700 22px/30px var(--f-num)}
.rcpt__actions{display:grid;gap:10px;margin-top:18px}
.rcpt__body{margin:0 16px;padding:16px 0 2px;border-top:1.5px dashed var(--line-2)}
.rcpt__item{display:flex;align-items:center;gap:12px}
.rcpt__item .app-ic{width:52px;height:52px;flex:none}
.rcpt__what{display:grid;justify-items:start;min-width:0}
.rcpt__what b{font:700 16px/24px var(--f-text)}
.rcpt__what small{color:var(--muted);font-size:13px;line-height:20px}
.rcpt__rows{margin-top:10px}
.rcpt__rows .rcpt__row{padding:6px 0;border-bottom:0}
.rcpt__rows .rcpt__row b{font-weight:600;text-align:end;overflow-wrap:anywhere}
.rcpt__body .codebox{margin:12px 0 6px}
.rcpt__sum{margin:12px 16px 0;padding:2px 0 4px;border-top:1.5px dashed var(--line-2)}
.rcpt__sum .rcpt__row{border-bottom:0;padding:9px 0}
.rcpt__sum .rcpt__total{border-top:0;padding:2px 0 8px}
.rcpt--order .rnum{margin-top:8px}
.rcpt__old{margin:0 18px 18px}

/* the payment did not go through */
.paybad{display:flex;align-items:center;gap:12px;margin:0 0 18px;padding:14px 16px;border-radius:var(--r-card);
  background:var(--bad-bg);border:1px solid color-mix(in srgb,var(--bad) 25%,transparent);color:var(--bad)}
.paybad__ic{flex:none;display:grid;place-items:center;width:34px;height:34px;border-radius:50%;background:var(--bad);
  color:#fff;font:700 18px/1 var(--f-num)}
.paybad__txt{flex:1;min-width:0;display:grid;gap:2px}
.paybad__txt b{font:700 16px/24px var(--f-text)}
.paybad__txt small{color:var(--ink-2);font-size:13px;line-height:20px}
.paybad{flex-wrap:wrap}
.paybad__txt{flex:1 1 200px}
.paybad .btn{flex:1 0 100%}
@media (min-width:600px){.paybad{flex-wrap:nowrap}.paybad .btn{flex:none}}

/* account: the wallet is a dark card with a copper edge */
.wallet-card{position:relative;overflow:hidden;display:grid;gap:4px;padding:22px;border-radius:22px;
  background:radial-gradient(130% 120% at 0% 0%,#4F3727,#271D16 60%);color:#FBF3E8;box-shadow:inset 0 0 0 1px rgba(226,150,95,.3),0 18px 34px -18px rgba(0,0,0,.9)}
.wallet-card::before{content:"";position:absolute;inset:6px;border-radius:17px;border:1px solid rgba(214,150,103,.35);pointer-events:none}
.wallet-card::after{content:"";position:absolute;width:190px;height:190px;border-radius:50%;inset-inline-end:-60px;top:-70px;
  background:radial-gradient(circle at 40% 40%,#D9884F,#A5522A 55%,transparent 72%);opacity:.55}
.wallet-card>*{position:relative;z-index:1}
.wallet-card__label{opacity:.8;font-size:14px;display:flex;gap:6px;align-items:center}
.wallet-card__who{font-size:14px;opacity:.9}
.wallet-card .wallet-card__who b{font:700 14px/22px var(--f-text);letter-spacing:0}
.wallet-card__label .ic{width:18px;height:18px;color:#E6A374}
.wallet-card b{font:700 38px/48px var(--f-num);font-variant-numeric:tabular-nums;letter-spacing:-.01em}
.wallet-card small{opacity:.72;font-size:13px;line-height:20px}
.wallet-card .btn{margin-top:14px;justify-self:start}
.wallet-card .btn--primary{background:#E08A4C;border-color:#E08A4C;color:#2A1E16;box-shadow:none}
.wallet-card .btn--primary:hover{background:#EFA06A;border-color:#EFA06A}
.wallet-card__acts{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px}
.wallet-card .wallet-card__acts .btn{margin-top:0}
/* account: grouped links under the wallet card, like a phone's settings */
.menu{margin-top:24px}
.menu__h{margin:0 4px 8px;font:600 14px/20px var(--f-text);color:var(--muted)}
.menu__list{list-style:none;margin:0;padding:0;border-radius:var(--r-card);background:var(--surface);border:1px solid var(--line);box-shadow:var(--shadow);overflow:hidden}
.menu__item{display:flex;align-items:center;gap:12px;min-height:66px;padding:10px 14px;transition:background-color .15s}
.menu__list li+li .menu__item{border-top:1px solid var(--line)}
.menu__item:hover{background:var(--lit)}
.menu__ic{display:grid;place-items:center;width:42px;height:42px;border-radius:13px;background:var(--primary-tint);color:var(--primary);flex:none}
.menu__ic .ic{width:21px;height:21px}
.menu__t{flex:1;min-width:0;display:grid}
.menu__t b{font:600 16px/24px var(--f-text)}
.menu__t small{color:var(--muted);font-size:13px;line-height:20px}
.menu__go{width:18px;height:18px;color:var(--muted)}
.acct-out{margin-top:22px}
.wallet-card .btn--ghost{background:rgba(255,255,255,.07);border-color:rgba(230,163,116,.5);color:#FBF3E8;box-shadow:none}
.wallet-card .btn--ghost:hover{background:rgba(255,255,255,.12);border-color:#E6A374}
/* 🔄 transfers */
.seg{display:grid;grid-template-columns:1fr 1fr;gap:4px;padding:4px;border-radius:var(--r-pill);background:var(--surface);border:1px solid var(--line)}
.seg a{display:grid;place-items:center;height:42px;border-radius:var(--r-pill);font-size:15px;font-weight:600;color:var(--ink-2)}
.seg a[aria-current=page]{background:var(--primary);color:var(--on-primary)}
/* the policies: /terms, /refund, /privacy */
.pol{max-width:460px}
.pol__side{display:none}
@media (min-width:1024px){
  .pol{max-width:1010px}
  .pol__layout{display:grid;grid-template-columns:minmax(0,680px) 250px;justify-content:center;gap:56px;align-items:start}
  .pol-toc{display:none}
  .pol__side{display:block;position:sticky;top:92px;margin-top:6px;padding:18px 18px 14px;border-radius:var(--r-card);
    background:var(--surface);border:1px solid var(--line)}
  .pol__side b{display:block;margin-bottom:6px;color:var(--muted);font-size:13.5px;font-weight:600}
  .pol__side ol{display:grid;gap:1px;margin:0;padding-inline-start:22px}
  .pol__side li::marker{color:var(--muted);font:600 12px var(--f-num)}
  .pol__side a{display:block;padding:4px 0;color:var(--ink-2);font-size:14px;line-height:21px}
  .pol__side a:hover{color:var(--primary)}
}
.seg--3{grid-template-columns:repeat(3,minmax(0,1fr))}
.pol__tabs a{display:flex;align-items:center;justify-content:center;gap:6px;font-size:14.5px}
.pol__tabs .ic{width:17px;height:17px}
.pol__date{display:flex;align-items:center;gap:6px;margin:12px 4px 0;color:var(--muted);font-size:13.5px;line-height:20px}
.pol__date .ic{width:16px;height:16px}
.pol-sum{margin-top:16px;padding:18px;border-radius:var(--r-card);border:1px solid var(--line-2);
  background:linear-gradient(160deg,var(--primary-tint),var(--surface) 72%)}
.pol-sum h2{margin-bottom:10px;font-size:17px;line-height:26px;color:var(--primary)}
.pol-sum ul{display:grid;gap:10px;margin:0;padding:0;list-style:none}
.pol-sum li{display:flex;gap:10px;align-items:flex-start;color:var(--ink);font-size:15px;line-height:24px}
.pol-sum li .ic{flex:none;width:20px;height:20px;margin-top:2px;color:var(--primary);stroke-width:2.4}
.pol-toc{margin-top:12px}
.pol-toc ol{display:grid;gap:2px;margin:0;padding:0 16px 14px;padding-inline-start:38px}
.pol-toc li::marker{color:var(--muted);font:600 13px var(--f-num)}
.pol-toc a{display:block;padding:5px 0;color:var(--ink-2);font-size:15px;line-height:22px}
.pol-toc a:hover{color:var(--primary)}
.pol-sec{margin-top:28px;scroll-margin-top:84px}
.pol-sec h2{display:flex;align-items:center;gap:10px;margin-bottom:10px;font-size:18px;line-height:28px}
.pol-sec__n{display:inline-grid;place-items:center;flex:none;min-width:28px;height:28px;padding:0 6px;border-radius:9px;
  background:var(--sunk);border:1px solid var(--line-2);color:var(--primary);font:700 13px/1 var(--f-num)}
.pol-sec:target h2 .pol-sec__n{background:var(--primary);border-color:var(--primary);color:var(--on-primary)}
.pol .rt{font-size:15.5px;line-height:27px}
.pol .rt ul{display:grid;gap:8px;margin:0;padding-inline-start:20px}
.pol .rt li::marker{color:var(--primary)}
.pol .rt a{color:var(--primary);font-weight:600;text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:4px}
.pol .rt bdi{unicode-bidi:isolate;white-space:nowrap}
.pol-ask{display:flex;align-items:center;gap:12px;margin-top:34px;padding:16px;border-radius:var(--r-card);
  background:var(--surface);border:1px solid var(--line)}
.pol-ask__ic{display:grid;place-items:center;flex:none;width:44px;height:44px;border-radius:14px;background:var(--primary-tint);color:var(--primary)}
.pol-ask__ic .ic{width:24px;height:24px}
.pol-ask div{flex:1;min-width:0}
.pol-ask b{display:block;font-size:15px;line-height:22px}
.pol-ask p{color:var(--muted);font-size:13.5px;line-height:20px}
.pol-ask .btn{flex:none;min-height:44px;padding:0 18px}
.xfer-bal{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:16px;padding:14px 16px;border-radius:16px;background:var(--sunk)}
.xfer-bal span{display:flex;align-items:center;gap:6px;color:var(--muted);font-size:14px}
.xfer-bal span .ic{width:18px;height:18px;color:var(--primary)}
.xfer-bal b{font:700 20px/28px var(--f-num)}
.xfer{display:grid;gap:12px;margin-top:20px}
.xfer .hint{font-size:13px;line-height:20px}
.xfer .hint .ic{width:16px;height:16px}
.chips--fill{margin-top:0}
.xfer__note{text-align:center;font-size:13px;line-height:20px}
.xfer__warn{margin-top:16px}
.who-row{display:grid;gap:8px}
.who-row__h{font-size:13px;color:var(--muted)}
.who-row__list{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;margin:0 -16px;padding:0 16px}
.who-row__list::-webkit-scrollbar{display:none}
.who{flex:none;display:inline-flex;align-items:center;gap:8px;height:44px;padding:0 14px 0 6px;border-radius:var(--r-pill);border:1px solid var(--line-2);background:var(--surface);font-size:14px;font-weight:600}
.who:hover{border-color:var(--primary)}
.who__av{display:grid;place-items:center;width:32px;height:32px;border-radius:50%;background:var(--c,#5B2B82);color:#fff;font-size:13px;font-weight:700}
.xfers{margin-top:16px}
.mv--off{opacity:.7}
.face-img{object-fit:cover;display:block;background:var(--sunk)}
.rcpt__face{width:84px;height:84px;margin-inline:auto;font-size:28px;font-weight:700;box-shadow:0 0 0 6px rgba(226,150,95,.18)}
span.rcpt__face{background:var(--c,#5B2B82);color:#fff}
/* 🛡️ hide the balance: blurred, a tap peeks */
.wallet-card__eye{position:absolute;top:14px;inset-inline-end:14px;display:grid;place-items:center;width:44px;height:44px;border:0;border-radius:12px;
  background:rgba(255,255,255,.06);color:#E6A374;cursor:pointer;z-index:2}
.wallet-card__eye:hover{background:rgba(255,255,255,.12)}
.wallet-card__eye[aria-pressed=true]{color:#FBF3E8;background:rgba(230,163,116,.25)}
.hide-bal .bal:not(.bal--peek){filter:blur(9px);cursor:pointer;user-select:none}
.switch-row{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:14px 16px;border-radius:var(--r-card);
  background:var(--surface);border:1px solid var(--line);cursor:pointer}
.switch-row span{display:grid}
.switch-row b{font:600 16px/24px var(--f-text)}
.switch-row small{color:var(--muted);font-size:13px;line-height:20px}
.switch-row input{appearance:none;-webkit-appearance:none;flex:none;width:52px;height:30px;border-radius:15px;background:var(--line-2);position:relative;cursor:pointer;transition:background-color .2s}
.switch-row input::after{content:"";position:absolute;top:3px;inset-inline-start:3px;width:24px;height:24px;border-radius:50%;background:#FBF3E8;transition:transform .2s var(--ease)}
.switch-row input:checked{background:var(--primary)}
.switch-row input:checked::after{transform:translateX(-22px)}
[dir=ltr] .switch-row input:checked::after{transform:translateX(22px)}
.sec-h{margin:14px 0 4px;font-size:21px;line-height:30px}
.sec-acts{display:grid;gap:8px;margin-top:12px}
.mvs .mv .sid__def{flex:none}
/* «الدعم» */
.help-talk{display:grid;gap:10px;padding:0 18px 18px}
.help-talk--two{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
.btn--wa{background:#11823B;border-color:#11823B;color:#fff}
.btn--wa:hover{background:#0E6E32;border-color:#0E6E32}
.help-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px;margin-top:16px}
.help-tile{display:grid;justify-items:center;gap:8px;padding:16px 10px;border-radius:var(--r-card);background:var(--surface);border:1px solid var(--line);
  text-align:center;font-weight:600;font-size:14px;transition:border-color .15s}
.help-tile:hover{border-color:var(--primary)}
.help-tile .ic{width:26px;height:26px;color:var(--primary)}
.faqs{display:grid;gap:8px}
.faq{border-radius:16px;background:var(--surface);border:1px solid var(--line)}
.faq summary{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:54px;padding:12px 16px;cursor:pointer;font-weight:600;list-style:none}
.faq summary::-webkit-details-marker{display:none}
.faq__go{width:18px;height:18px;color:var(--muted);transform:rotate(90deg);transition:transform .2s}
.faq[open] .faq__go{transform:rotate(-90deg)}
.faq p{padding:0 16px 14px;color:var(--ink-2);font-size:15px;line-height:24px}
/* 🎮 saved IDs: chips in the purchase sheet, and their own page */
.sids{display:grid;gap:8px;margin-bottom:4px}
.sids__h{display:flex;align-items:center;justify-content:space-between;font-size:13px;color:var(--muted)}
.sids__h a{color:var(--primary);font-weight:600;min-height:32px;display:inline-flex;align-items:center}
.sids__list{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;margin:0 -2px;padding:2px}
.sids__list::-webkit-scrollbar{display:none}
.sids__one{cursor:pointer;height:50px;text-align:start}
.sids__one[aria-pressed=true]{border-color:var(--primary);background:var(--primary-tint)}
.sids__t{display:grid;line-height:1.25}
.sids__t small{color:var(--muted);font-size:12.5px;font-weight:500}
.sids-list{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.sid{border-radius:var(--r-card);background:var(--surface);border:1px solid var(--line);box-shadow:var(--shadow)}
.sid__row{display:flex;align-items:center;gap:12px;padding:12px 14px}
.sid__row .who__av{width:42px;height:42px;font-size:15px;flex:none}
.sid__t{flex:1;min-width:0;display:grid}
.sid__t b{display:flex;align-items:center;flex-wrap:wrap;gap:6px;font:600 16px/24px var(--f-text)}
.sid__t small{color:var(--muted);font-size:13px;line-height:20px}
.sid__t small.num{font:600 14px/20px var(--f-num);color:var(--ink-2);justify-self:start}
.sid__def,.sid__bad{display:inline-flex;align-items:center;height:22px;padding:0 8px;border-radius:var(--r-pill);font-size:12px;font-weight:600}
.sid__def{background:var(--accent-tint);color:var(--gold)}
.sid__bad{background:var(--bad-bg);color:var(--bad)}
.sid__more{border-top:1px solid var(--line)}
.sid__more summary{display:flex;align-items:center;gap:6px;min-height:44px;padding:0 14px;cursor:pointer;color:var(--muted);font-size:14px;list-style:none}
.sid__more summary::-webkit-details-marker{display:none}
.sid__more summary .ic{width:16px;height:16px}
.sid__more[open] summary{color:var(--primary)}
.sid__edit{display:grid;gap:10px;padding:0 14px 14px}
.sid__acts{display:flex;flex-wrap:wrap;gap:8px}
.sid__del{color:var(--bad)}
.sid-count{margin:-6px 0 6px;font-size:14px}
.sid-add{margin-top:26px}
.sid-add__card{gap:12px}
.mv__n .badge--ok{color:var(--ok)}
.mv__n .badge--wait{color:var(--warn)}
.mv__n .badge--bad{color:var(--bad)}
/* a page with a way back: the arrow sits where the line starts (the right, in Arabic) */
.page__bar{display:flex;align-items:center;gap:4px;margin-bottom:16px}
.page__bar .page__title{margin:0}
.back{display:grid;place-items:center;width:44px;height:44px;margin-inline-start:-10px;border-radius:12px;color:var(--ink);flex:none}
.back:hover{background:var(--lit)}
.back .ic{width:24px;height:24px}
/* «كشف الحساب» */
.stmt{max-width:640px}
.stmt__find .search{height:50px}
.chips{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;margin:12px -16px 0;padding:2px 16px}
.chips::-webkit-scrollbar{display:none}
.chip{flex:none;display:inline-flex;align-items:center;height:40px;padding:0 16px;border-radius:var(--r-pill);border:1px solid var(--line-2);
  background:var(--surface);color:var(--ink-2);font-size:14px;font-weight:600;transition:border-color .15s,background-color .15s}
.chip:hover{border-color:var(--primary)}
.chip[aria-current=true]{background:var(--primary);border-color:var(--primary);color:var(--on-primary)}
.chips--sm{margin-top:8px}
.chips--sm .chip{height:36px;padding:0 13px;font-weight:500;background:none}
.chips--sm .chip[aria-current=true]{background:var(--primary-tint);border-color:var(--primary);color:var(--primary)}
.stmt__sum{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px;margin-top:16px}
.sumbox{display:grid;gap:2px;padding:14px 16px;border-radius:16px;background:var(--surface);border:1px solid var(--line)}
.sumbox span{display:flex;align-items:center;gap:6px;color:var(--muted);font-size:13px;line-height:20px}
.sumbox span .ic{width:16px;height:16px}
.sumbox b{font:700 20px/30px var(--f-num);font-variant-numeric:tabular-nums;white-space:nowrap}
.sumbox--in b,.sumbox--in .ic{color:var(--ok)}
.stmt__day{margin-top:22px}
.stmt__date{margin:0 4px 8px;font:600 14px/20px var(--f-text);color:var(--muted)}
.mvs{list-style:none;margin:0;padding:0;border-radius:var(--r-card);background:var(--surface);border:1px solid var(--line);overflow:hidden}
.mv{display:flex;align-items:center;gap:12px;min-height:70px;padding:12px 14px;transition:background-color .15s}
.mvs li+li .mv{border-top:1px solid var(--line)}
.mv:hover{background:var(--lit)}
.mv__ic{display:grid;place-items:center;width:42px;height:42px;border-radius:13px;background:var(--sunk);color:var(--ink-2);flex:none}
.mv__ic .ic{width:20px;height:20px}
.mv--in .mv__ic{background:var(--ok-bg);color:var(--ok)}
.mv__t{flex:1;min-width:0;display:grid}
.mv__t b{font:600 15px/22px var(--f-text)}
.mv__t small{color:var(--muted);font-size:13px;line-height:20px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mv__n{display:grid;justify-items:end;text-align:end;flex:none}
.mv__n b{font:700 16px/24px var(--f-num);font-variant-numeric:tabular-nums;white-space:nowrap}
.mv--in .mv__n b{color:var(--ok)}
.mv__n small{color:var(--muted);font-size:13px;line-height:20px;white-space:nowrap}
.stmt__more{margin-top:16px}
.stmt .empty{margin-top:28px}
.mv__big{margin:14px 0 2px;font:700 32px/42px var(--f-num);font-variant-numeric:tabular-nums}
.rcpt__hero--ok .mv__big{color:var(--ok)}
.mv-no{display:inline-flex;align-items:center;gap:8px}
.ledger{list-style:none;margin:0;padding:0 16px;background:var(--surface);border-radius:var(--r-card);box-shadow:var(--shadow)}
.ledger li{display:grid;grid-template-columns:1fr auto;gap:2px 12px;padding:12px 0}
.ledger li+li{border-top:1px solid var(--line)}
.ledger small{color:var(--muted);font-size:13px;line-height:18px;grid-column:1}
.ledger b{grid-row:span 2;align-self:center;font:700 15px/22px var(--f-num);font-variant-numeric:tabular-nums}
.plus{color:var(--ok)}.minus{color:var(--ink-2)}

/* empty, loading, toast */
.empty{display:grid;justify-items:center;gap:14px;padding:44px 16px;text-align:center;color:var(--ink-2)}
.empty .ic{width:30px;height:30px;color:var(--primary);box-sizing:content-box;padding:18px;border-radius:50%;
  background:var(--primary-tint);box-shadow:0 0 0 8px color-mix(in srgb,var(--primary-tint) 50%,transparent)}
.empty p{max-width:26em}
.skeleton{height:84px;border-radius:var(--r-card);background:linear-gradient(90deg,#211B16 25%,#2C241D 50%,#211B16 75%);
  background-size:200% 100%;animation:shimmer 1.2s linear infinite}
.skeleton+.skeleton{margin-top:10px}
.toast{position:fixed;z-index:40;left:50%;bottom:calc(var(--tabbar) + 96px + env(safe-area-inset-bottom));transform:translate(-50%,12px);
  padding:11px 18px;border-radius:var(--r-pill);background:#F5ECE1;color:#1C130D;font:600 14px/22px var(--f-text);opacity:0;pointer-events:none;
  box-shadow:0 12px 28px -12px rgba(0,0,0,.8);transition:opacity .2s,transform .2s var(--ease);white-space:nowrap}
.toast.on{opacity:1;transform:translate(-50%,0)}

/* motion: one entrance per page, and what answers a tap */
.rise{animation:rise .45s var(--ease) both}
@keyframes rise{from{opacity:0;transform:translateY(8px)}}
@keyframes pop{50%{transform:scale(1.18)}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes shimmer{to{background-position:-200% 0}}
@keyframes blink{50%{opacity:.35}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}

/* «كذا يوصلك الشحن»: the four steps as a list. On the PUBG page with WebGL2 (/s/phone3d.js)
   the section pins while the page scrolls and a 3D phone plays them (dragged round with a mouse). */
.h3d{margin-top:34px}
.h3d__head h2{font-size:22px;line-height:30px}
.h3d__head p{margin-top:4px;color:var(--muted);font-size:15px;line-height:24px}
.h3d__rail,.h3d__say{display:none}
.h3d__steps{display:grid;gap:10px;margin:16px 0 0;padding:0}
.h3d__steps li{list-style:none;display:grid;grid-template-columns:40px minmax(0,1fr);gap:2px 12px;padding:14px 16px;border-radius:var(--r-card);background:var(--surface);border:1px solid var(--line)}
.h3d__steps b{grid-row:span 2;width:40px;height:40px;border-radius:50%;display:grid;place-items:center;background:var(--sunk);color:var(--primary);font:700 17px/1 var(--f-num)}
.h3d__steps strong{font-size:17px;line-height:24px}
.h3d__steps span{color:var(--muted);font-size:14px;line-height:22px}
.h3d.is-3d .h3d__story{position:relative;height:640svh}
.h3d--5.is-3d .h3d__story{height:780svh}
.h3d.is-3d .h3d__stage{position:sticky;top:calc(var(--bar-h) + 8px);height:calc(100svh - var(--bar-h) - var(--tabbar) - env(safe-area-inset-bottom) - 16px);
  display:grid;grid-template-rows:auto minmax(0,1fr) auto;gap:8px;padding-top:6px}
.h3d.is-3d .h3d__steps{display:none}
.h3d.is-3d .h3d__rail{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin:0;padding:0}
.h3d--5.is-3d .h3d__rail{grid-template-columns:repeat(5,minmax(0,1fr));gap:5px}
@media (max-width:399px){.h3d--5 .h3d__rail li{font-size:12px}}
.h3d__rail li{list-style:none;display:grid;gap:6px;white-space:nowrap;font:600 13px/18px var(--f-text);color:var(--muted);transition:color .3s var(--ease)}
.h3d__rail i{height:4px;border-radius:2px;background:var(--line-2);overflow:hidden}
.h3d__rail i b{display:block;height:100%;width:0;background:var(--primary)}
.h3d__rail li.on{color:var(--ink)}
.h3d__view{position:relative;min-height:0;border-radius:24px;overflow:hidden;background:radial-gradient(110% 80% at 50% 38%,#241A13,var(--bg) 72%);box-shadow:inset 0 0 0 1px var(--line)}
.h3d__view canvas{position:absolute;inset:0;width:100%;height:100%;display:block}
.h3d__labs{position:absolute;inset:0;pointer-events:none}
.h3d__lab{position:absolute;left:0;top:0;width:max-content;max-width:170px;padding:8px 14px;border-radius:16px;background:rgba(31,25,21,.92);border:1.5px solid var(--primary);
  color:var(--ink);font:600 14px/20px var(--f-text);box-shadow:0 12px 30px -12px rgba(0,0,0,.9)}
.h3d__lab small{display:block;color:var(--primary);font-size:12px;line-height:16px;font-weight:700}
.h3d__grab{position:absolute;left:0;top:0;width:0;height:0;touch-action:none;cursor:grab;border-radius:28px}
.h3d__grab.on{cursor:grabbing}
.h3d__grab:focus-visible{outline:2px solid var(--primary);outline-offset:4px}
.h3d__hint{position:absolute;top:12px;left:50%;transform:translateX(-50%);display:flex;align-items:center;gap:8px;padding:6px 14px;border-radius:var(--r-pill);
  background:rgba(31,25,21,.88);border:1px solid var(--line-2);color:var(--ink-2);font:600 13px/18px var(--f-text);white-space:nowrap;pointer-events:none;
  transition:opacity .3s var(--ease),transform .3s var(--ease)}
.h3d__hint svg{flex:none}
.h3d__hint.off{opacity:0;transform:translate(-50%,-6px)}
.h3d__ex{position:absolute;bottom:10px;right:14px;color:var(--muted);font-size:13px;line-height:18px}
.h3d.is-3d .h3d__say{display:block;min-height:64px;text-align:center}
.h3d__say b{display:block;font-size:21px;line-height:28px}
.h3d__say span{color:var(--ink-2);font-size:15px;line-height:22px}
@media (max-width:599px){.h3d__labs{display:none}}
@media (max-height:620px){.h3d.is-3d .h3d__say span{display:none}.h3d.is-3d .h3d__say{min-height:34px}}
@media (min-width:900px){
  .h3d.is-3d .h3d__stage{grid-template-columns:minmax(0,.8fr) minmax(0,1.2fr);grid-template-rows:auto minmax(0,1fr);column-gap:40px}
  .h3d.is-3d .h3d__rail{grid-column:1/-1}
  .h3d.is-3d .h3d__steps{display:grid;grid-template-columns:minmax(0,1fr);align-content:center;margin:0}
  .h3d.is-3d .h3d__steps li{color:var(--muted);transition:border-color .3s var(--ease),background-color .3s var(--ease),color .3s var(--ease)}
  .h3d.is-3d .h3d__steps li.on{border-color:var(--primary);background:var(--lit);color:var(--ink)}
  .h3d.is-3d .h3d__steps li.on b{background:var(--primary);color:var(--on-primary)}
  .h3d.is-3d .h3d__steps span{color:inherit}
  .h3d.is-3d .h3d__say{display:none}
}

/* wider phones and tablets */
.narrow .packs{grid-template-columns:repeat(2,1fr)!important}
@media (min-width:600px){
  .packs{grid-template-columns:repeat(3,1fr)}
  .packs--cards{grid-template-columns:repeat(4,minmax(0,1fr))}
  .buybar{margin-inline:0;border-radius:var(--r-card) var(--r-card) 0 0;border:1px solid var(--line);border-bottom:0}
}
@media (min-width:720px){.tiles{grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}}

/* «شحن أكواد UC»: the customer's own code as a ticket. The ID sits above the perforation, the code
   below it; confirming shows the account, waiting runs a copper line along the perforation, and the
   result is stamped onto the ticket (the one moment that moves) */
.dw-feature{position:relative;display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:14px;color:var(--ink);
  background:var(--lit);border:1.5px dashed color-mix(in srgb,var(--primary) 55%,transparent)}
.dw-feature__ic{display:grid;place-items:center;width:40px;height:40px;flex:none;border-radius:11px;background:var(--primary-tint);color:var(--primary)}
.dw-feature__t{flex:1;min-width:0;display:grid;line-height:20px}
.dw-feature__t b{font-size:15px}
.dw-feature__t small{color:var(--muted);font-size:12.5px}
.dw-feature>.ic:last-child{width:18px;height:18px;color:var(--muted)}
.dw-feature:active{background:var(--primary-tint)}
.rd__grid{display:grid;gap:28px}
.rd__main{min-width:0}
.rd__lede{color:var(--ink-2);margin:-8px 0 20px;max-width:52ch}
.rd-off{display:flex;gap:10px;padding:14px 16px;margin-bottom:16px;border-radius:14px;background:var(--warn-bg);
  border:1px solid color-mix(in srgb,var(--warn) 35%,transparent)}
.rd-off>.ic{flex:none;width:20px;height:20px;margin-top:3px;color:var(--warn)}
.rd-off b{display:block;color:var(--ink)}
.rd-off p{color:var(--ink-2);font-size:14px;line-height:22px}
.rd-tk{--notch:11px;position:relative;display:block;margin:0 0 16px;background:var(--surface);border:1px solid var(--line-2);
  border-radius:var(--r-card);box-shadow:var(--shadow)}
.rd-tk__half{display:grid;gap:14px;padding:18px}
.rd-tk__cut{position:relative;height:0;margin:0 18px;border-top:1.5px dashed var(--line-2)}
.rd-tk__cut::before,.rd-tk__cut::after{content:"";position:absolute;top:calc(var(--notch)*-1 - .75px);width:calc(var(--notch)*2);
  height:calc(var(--notch)*2);border-radius:50%;background:var(--bg);border:1px solid var(--line-2)}
.rd-tk__cut::before{right:calc(-18px - var(--notch) - 1px);clip-path:inset(0 50% 0 0)}
.rd-tk__cut::after{left:calc(-18px - var(--notch) - 1px);clip-path:inset(0 0 0 50%)}
.rd-tk__label{display:flex;align-items:baseline;justify-content:space-between;gap:8px}
.rd-count{font:600 12px/1 var(--f-num);color:var(--muted);font-variant-numeric:tabular-nums}
.rd-count.is-full{color:var(--ok)}
.rd-count.is-over{color:var(--bad)}
.field input.rd-code{height:58px;padding:0 10px;text-align:center;direction:ltr;font:700 17px/1 var(--f-code);letter-spacing:.05em;
  background:var(--lit);border-style:dashed;border-color:color-mix(in srgb,var(--primary) 55%,transparent)}
.field input.rd-code::placeholder{color:#7C6A5B;font:500 16px/1 var(--f-text);letter-spacing:0}
.field input.rd-code:focus{border-style:solid;border-color:var(--primary)}
.field input[data-rd-pid]{direction:ltr;text-align:right;font:600 18px/1 var(--f-num);letter-spacing:.02em}
.field input[data-rd-pid]::placeholder{font-weight:400;font-size:16px}
.rd-k{font:600 13px/20px var(--f-text);color:var(--muted)}
.rd-who{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 12px;margin-top:-8px}
.rd-who b{font:700 22px/32px var(--f-text);overflow-wrap:anywhere}
.rd-who bdi{font:600 15px/22px var(--f-num);color:var(--ink-2)}
.rd-mask{display:block;margin-top:-8px;font:700 18px/26px var(--f-code);letter-spacing:.1em;color:var(--ink);text-align:left}
.rd-note,.rd-warn,.rd-fee,.rd-back{display:flex;gap:8px;font-size:14px;line-height:22px;color:var(--muted)}
.rd-fee{color:var(--ink-2)}
.rd-fee b,.rd-warn b{font-family:var(--f-num);color:var(--ink);white-space:nowrap}
.rd-fee .ic,.rd-back .ic{flex:none;width:18px;height:18px;margin-top:2px;color:var(--primary)}
.rd-back{color:var(--ok)}
.rd-back .ic{color:var(--ok)}
.rd-note .ic,.rd-warn .ic{flex:none;width:18px;height:18px;margin-top:2px;color:var(--primary)}
.rd-warn{color:var(--warn)}
.rd-warn .ic{color:var(--warn)}
.rd-acts{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px}
.rd-acts .btn{white-space:nowrap;padding:0 16px}
.rd-tk--result .rd-acts{grid-template-columns:repeat(auto-fit,minmax(0,1fr))}
.rd-tk--confirm{border-color:color-mix(in srgb,var(--primary) 50%,var(--line-2))}
.rd-tk--confirm .rd-tk__cut,.rd-tk--confirm .rd-tk__cut::before,.rd-tk--confirm .rd-tk__cut::after{border-color:color-mix(in srgb,var(--primary) 50%,var(--line-2))}
.rd-tk__cut--run i{position:absolute;inset-inline:0;top:-1.75px;height:2px;border-radius:2px;background:var(--primary);
  transform-origin:right;transform:scaleX(0);animation:rdrun 24s cubic-bezier(.25,.7,.35,1) forwards}
@keyframes rdrun{to{transform:scaleX(.94)}}
.rd-steps{list-style:none;margin:0;padding:0;display:grid;gap:12px}
.rd-steps li{display:flex;align-items:center;gap:10px;color:var(--muted);font-size:15px;line-height:22px}
.rd-steps li .ic{width:20px;height:20px}
.rd-steps li.is-done{color:var(--ok)}
.rd-steps li.is-now{color:var(--ink);font-weight:600}
.rd-spin{flex:none;width:20px;height:20px;border-radius:50%;border:2px solid var(--primary);border-inline-end-color:transparent;animation:spin .8s linear infinite}
.rd-tk--result{overflow:hidden}
.rd-tk--result.is-ok{border-color:color-mix(in srgb,var(--ok) 45%,var(--line-2))}
.rd-tk--result.is-bad{border-color:color-mix(in srgb,var(--bad) 40%,var(--line-2))}
.rd-stamp{position:absolute;top:16px;left:16px;display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border:2px solid currentColor;
  border-radius:10px;font:700 15px/1 var(--f-text);transform:rotate(-7deg);animation:rdstamp .26s cubic-bezier(.2,.9,.3,1.2) both}
.rd-stamp .ic{width:18px;height:18px}
.is-ok .rd-stamp{color:var(--ok);background:var(--ok-bg)}
.is-bad .rd-stamp{color:var(--bad);background:var(--bad-bg)}
.is-wait .rd-stamp{color:var(--warn);background:var(--warn-bg)}
@keyframes rdstamp{from{opacity:0;transform:rotate(-7deg) scale(1.35)}}
.rd-big{font:700 36px/44px var(--f-num);color:var(--gold);font-variant-numeric:tabular-nums lining-nums}
.rd-title{font:700 20px/30px var(--f-text);padding-inline-end:120px}
.is-bad .rd-title{color:var(--bad)}
.rd-hint{color:var(--ink-2);font-size:15px;line-height:24px;margin-top:-6px}
.rd-facts{margin:0;display:grid;gap:8px}
.rd-facts div{display:flex;justify-content:space-between;gap:12px;font-size:14px;line-height:22px}
.rd-facts dt{color:var(--muted)}
.rd-facts dd{margin:0;font-weight:600;text-align:left;min-width:0;overflow-wrap:anywhere}
.rd-facts code{font:600 13px/22px var(--f-code);letter-spacing:.05em}
.rd-hist h2,.rd-tips h2{font-size:19px;line-height:28px;margin-bottom:12px}
.rd-list{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.rd-row{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:12px;padding:12px 14px;
  background:var(--surface);border:1px solid var(--line);border-radius:14px}
.rd-row__mark{display:grid;place-items:center;width:36px;height:36px;border-radius:50%;background:var(--sunk);color:var(--muted)}
.rd-row__mark .ic{width:18px;height:18px}
.rd-row--ok .rd-row__mark{background:var(--ok-bg);color:var(--ok)}
.rd-row--bad .rd-row__mark{background:var(--bad-bg);color:var(--bad)}
.rd-row--wait .rd-row__mark{background:var(--warn-bg);color:var(--warn)}
.rd-row__body{display:grid;gap:1px;min-width:0}
.rd-row__who{font-size:14px;line-height:22px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rd-row__who bdi{color:var(--ink-2);font-family:var(--f-num)}
.rd-row__code{font:600 12px/18px var(--f-code);color:var(--muted);letter-spacing:.06em;text-align:right}
.rd-row__what{font:700 13px/20px var(--f-text);color:var(--ink-2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rd-row--ok .rd-row__what{color:var(--gold);font-family:var(--f-num)}
.rd-row__end{display:grid;justify-items:end;gap:4px}
.rd-row__end small{color:var(--muted);font-size:12px;line-height:16px;white-space:nowrap}
.rd-row__proof{display:inline-flex;align-items:center;gap:4px;color:var(--primary);font:600 12px/16px var(--f-text);white-space:nowrap}
.rd-row__proof .ic{width:15px;height:15px}
.rd-row__proof:hover{text-decoration:underline;text-underline-offset:3px}
.rd-empty{padding:18px;border:1.5px dashed var(--line-2);border-radius:14px;color:var(--muted);font-size:14px;line-height:22px;text-align:center}
.rd-tips{margin-top:24px;padding:16px 18px;border-radius:var(--r-card);background:var(--sunk);border:1px solid var(--line)}
.rd-tips ul{list-style:none;margin:0;padding:0;display:grid;gap:12px}
.rd-tips li{display:flex;gap:10px;color:var(--ink-2);font-size:14px;line-height:22px}
.rd-tips li .ic{flex:none;width:20px;height:20px;margin-top:1px;color:var(--primary)}
@media (prefers-reduced-motion:reduce){
  .rd-tk__cut--run i,.rd-stamp,.rd-spin{animation:none}
  .rd-tk__cut--run i{transform:scaleX(.5)}
}

/* desktop: the header carries the links, the page uses the width */
@media (min-width:960px){
  :root{--wrap:1120px;--tabbar:0px}
  body{padding-bottom:0}
  .tabbar{display:none}
  .bar__menu,.drawer{display:none!important}
  .iconbtn.bar__cart{display:grid}
  .bar__in{height:70px}
  .brand__logo{height:50px;max-width:280px}
  .topnav{display:flex;gap:4px;margin-inline-start:28px;margin-inline-end:auto}
  .topnav a{display:inline-flex;align-items:center;height:40px;padding:0 14px;border-radius:var(--r-pill);color:var(--ink-2);
    font:600 15px/1 var(--f-text);transition:color .15s,background-color .15s}
  .topnav a:hover{color:var(--ink);background:var(--sunk)}
  .topnav a[aria-current=page]{color:var(--primary);background:var(--primary-tint)}
  .page{padding-top:28px;padding-bottom:64px}
  .page__title{font-size:34px;line-height:46px;margin-bottom:24px}
  .tiles{grid-template-columns:repeat(6,minmax(0,1fr));gap:18px}
  .tiles--home{grid-template-columns:repeat(4,minmax(0,1fr));gap:20px}  /* the home page: 4 big cards a row */
  .page>.search{max-width:560px}
  .rd__grid{grid-template-columns:minmax(0,600px) minmax(0,400px);justify-content:space-between;gap:48px;align-items:start}
  .rd .page__title{margin-bottom:18px}
  .rd-hist{padding-top:66px}
  .field input.rd-code{font-size:20px;letter-spacing:.08em}
  .sheet{align-items:center;padding:24px}
  .sheet__panel{border-radius:24px;max-height:min(80vh,680px);opacity:0;transform:translateY(16px);
    transition:transform .22s var(--ease),opacity .22s}
  .sheet.is-open .sheet__panel{opacity:1}
  .sheet__grab{visibility:hidden;height:2px}
  .sheet--id .sheet__panel{height:auto;max-height:min(84vh,720px)}
  /* home: the ticket gets room for its coins; the packs wrap instead of scrolling */
  .home{padding-top:28px;padding-bottom:64px}
  .hero{--pad:44px;grid-template-columns:minmax(0,1fr) auto;column-gap:40px}
  .hero__body{max-width:600px}
  .hero__t{font-size:44px;line-height:60px;margin-top:6px}
  .hero__sub{font-size:17px;line-height:28px}
  .hero .search{margin-top:24px}
  .hero__coins{position:relative;display:block;width:230px;height:200px;align-self:center}
  .hero__coins i{position:absolute;display:grid;place-items:center;border-radius:50%;color:#5A3410;
    background:radial-gradient(circle at 35% 30%,#FFD58A,var(--gold) 60%,#C77F1A);
    box-shadow:inset 0 -6px 0 rgba(0,0,0,.14),inset 0 0 0 10px rgba(255,236,190,.22),0 18px 30px -16px rgba(0,0,0,.7)}
  .hero__coins i:first-child{width:150px;height:150px;inset-inline-end:0;top:0}
  .hero__coins i:last-child{width:104px;height:104px;inset-inline-start:0;bottom:0;
    background:radial-gradient(circle at 35% 30%,#D9884F,var(--primary) 58%,#7A3A1A);color:#FFE7CF}
  .hero__coins i:first-child .ic{width:74px;height:74px}
  .hero__coins i:last-child .ic{width:50px;height:50px}
  .hero__facts{grid-column:1/-1;justify-content:flex-start;gap:10px 36px;margin-top:32px;padding:18px 0 20px}
  .hero__facts li{font-size:14px}
  .shelves{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 40px}
  .shelves>li:not([hidden])~li{margin-top:0;padding-top:0;border-top:0}
  .shelves>li{padding:22px 0;border-bottom:1px solid var(--line)}
  .shelf__row{flex-wrap:wrap;margin:16px 0 0;padding:0;overflow:visible}
  .tk{width:calc((100% - 30px)/4)}
  :root{--bar-h:70px}
  .sec{margin-top:48px}
  .h3d{margin-top:48px}
  .h3d__head h2{font-size:30px;line-height:40px}
  .h3d__steps{grid-template-columns:repeat(4,minmax(0,1fr))}
  .h3d--5 .h3d__steps{grid-template-columns:repeat(5,minmax(0,1fr))}
  .sec{margin-top:48px}
  /* game page: packs on one side, the form and the total on the other */
  .game-hero{margin-bottom:34px}
  .game-hero h1{font-size:36px;line-height:48px}
  .buy{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);grid-template-rows:auto auto 1fr;gap:0 32px;align-items:start}
  .buy>.step:first-child{grid-row:1/span 3}
  .buy>.step+.step{margin-bottom:14px}
  .buybar{position:static;margin:0;border-radius:var(--r-card);border:1px solid var(--line);box-shadow:var(--shadow);background:var(--surface);
    backdrop-filter:none;-webkit-backdrop-filter:none}
  .buy>:not(:first-child){grid-column:2}
  .packs{grid-template-columns:repeat(3,1fr)}
  .packs--cards{grid-template-columns:repeat(4,minmax(0,1fr))}
  /* cart: the lines, and the payment beside them */
  .cart-grid{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:28px;align-items:start}
  .cart-grid .checkout{margin-top:0;position:sticky;top:94px}
  .ocards--grid{grid-template-columns:repeat(2,minmax(0,1fr));align-items:start}
  .more-orders{max-width:360px;margin-inline:auto}
  .toast{bottom:32px}
}
/* ================= v2: the store redrawn, with Magic UI's effects ported to plain CSS =================
   (magicui.design, MIT License, (c) Magic UI). Same night, same copper; Readex Pro for the headings,
   and light that answers you: a ring under the pointer (Magic Card), a beam round what you picked
   (Border Beam), a spark on the button that buys (Shimmer Button), copper dots behind the tops of
   pages (Dot Pattern), a running tape of prices (Marquee), the home page's top as a Bento Grid. */
:root{--f-head:"Readex Pro","IBM Plex Sans Arabic",system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;
  --beam-a:#FFE2B8;--beam-b:#F0A53A;--copper-deep:#8E4A26}
h1,h2,.page__title,.head h2,.step__t{font-family:var(--f-head);font-weight:700}
.brand{font-family:var(--f-head)}

/* Dot Pattern: copper dots fading out from a corner */
.fx-dots{position:absolute;inset:0;z-index:0;pointer-events:none;
  background-image:radial-gradient(circle,rgba(240,165,58,.34) 1px,transparent 1.6px);background-size:18px 18px;
  -webkit-mask-image:radial-gradient(ellipse 75% 85% at 88% 0%,#000 0%,transparent 72%);
  mask-image:radial-gradient(ellipse 75% 85% at 88% 0%,#000 0%,transparent 72%)}

/* Magic Card: under a mouse, a copper ring on the card's edge and a soft light inside, following it */
.fx-card,.tile,.tk,.gcard,.pack{--mx:50%;--my:-300px;position:relative;isolation:isolate}
.fx-card{--bw:1px}
.fx-spot{position:absolute;inset:calc(var(--bw)*-1);z-index:3;border-radius:inherit;pointer-events:none;opacity:0;
  background:radial-gradient(260px circle at var(--mx) var(--my),rgba(240,165,58,.12),transparent 70%);transition:opacity .25s}
.fx-spot::before{content:"";position:absolute;inset:0;border-radius:inherit;padding:calc(var(--bw) + .5px);
  background:radial-gradient(220px circle at var(--mx) var(--my),var(--beam-a),var(--primary) 30%,transparent 68%);
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude}
@media (hover:hover) and (pointer:fine){:is(.fx-card,.tile,.tk,.gcard,.pack):hover>.fx-spot{opacity:1}}

/* Border Beam: a short light running round the edge */
@property --fx-a{syntax:"<angle>";inherits:false;initial-value:0deg}
.fx-beam{position:absolute;inset:calc(var(--bw)*-1);z-index:2;border-radius:inherit;padding:calc(var(--bw) + 1px);pointer-events:none;
  background:conic-gradient(from var(--fx-a),transparent 0deg 245deg,var(--beam-b) 305deg,var(--beam-a) 350deg,transparent 360deg);
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude;
  animation:fx-beam 5.5s linear infinite}
@keyframes fx-beam{to{--fx-a:360deg}}

/* Shimmer Button: a spark travels round the edge of the button that buys */
.btn--shimmer{--spread:90deg;--speed:2.8s;--cut:2px;position:relative;isolation:isolate;overflow:hidden;
  background:var(--copper-deep);border-color:transparent}
.btn--shimmer:hover{background:var(--copper-deep);border-color:transparent}
.btn--shimmer .shim{position:absolute;inset:0;z-index:-2;direction:ltr;container-type:size;overflow:visible;filter:blur(2px);pointer-events:none}
.btn--shimmer .shim>i{position:absolute;top:0;left:0;height:100cqh;aspect-ratio:1;animation:shim-slide var(--speed) ease-in-out infinite alternate}
.btn--shimmer .shim>i::before{content:"";position:absolute;inset:-100%;
  background:conic-gradient(from calc(270deg - var(--spread)*.5),transparent 0,#FFF3E2 var(--spread),transparent var(--spread));
  animation:shim-spin calc(var(--speed)*2) linear infinite}
.btn--shimmer .shim__bg{position:absolute;inset:var(--cut);z-index:-1;border-radius:calc(var(--r-btn) - var(--cut));
  background:linear-gradient(180deg,#EDA977,var(--primary));box-shadow:inset 0 -8px 10px rgba(255,255,255,.12);transition:box-shadow .2s}
.btn--shimmer:hover .shim__bg{box-shadow:inset 0 -6px 12px rgba(255,255,255,.26)}
.btn--shimmer:active .shim__bg{box-shadow:inset 0 -10px 12px rgba(255,255,255,.24)}
@keyframes shim-slide{to{transform:translate(calc(100cqw - 100%),0)}}
@keyframes shim-spin{0%{transform:rotate(0)}15%,35%{transform:rotate(90deg)}65%,85%{transform:rotate(270deg)}100%{transform:rotate(360deg)}}

/* Blur Fade: the top of the home page comes in once */
.fx-blur{animation:fx-blur .6s var(--ease) both}
@keyframes fx-blur{from{opacity:0;filter:blur(8px);transform:translateY(8px)}}

@media (prefers-reduced-motion:reduce){.fx-beam,.btn--shimmer .shim{display:none}}

/* ---- home: the Bento Grid ---- */
.bento{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.bt{--bw:1px;position:relative;display:grid;align-content:start;gap:2px;min-width:0;padding:16px 14px 14px;border-radius:20px;
  background:var(--surface);border:1px solid var(--line);color:var(--ink);box-shadow:var(--shadow);transition:border-color .2s,transform .15s var(--ease)}
.bt--main{grid-column:1/-1;overflow:hidden;padding:22px 18px 18px;border-color:var(--line-2);
  background:radial-gradient(130% 120% at 100% 0%,#43301F 0%,#271D16 48%,var(--surface) 100%)}
.bt--main>*:not(.fx-dots):not(.bt__glow){position:relative;z-index:1}
.bt__glow{position:absolute;z-index:0;width:240px;height:240px;top:-120px;inset-inline-start:-90px;border-radius:50%;pointer-events:none;
  background:radial-gradient(circle,rgba(226,150,95,.32),transparent 65%);filter:blur(10px)}
.bt__hi{color:#E6C3A5;font-size:14px;line-height:22px}
.bt__h{margin-top:2px;font:700 31px/46px var(--f-head);color:#FFF8F1}
.bt__sub{margin-top:4px;color:rgba(251,243,232,.78);font-size:15px;line-height:24px}
.bt--main .search{margin-top:18px;background:var(--bg);border-color:rgba(226,150,95,.24);box-shadow:0 10px 24px -14px rgba(0,0,0,.8)}
.bt--main .search:focus-within{border-color:var(--primary);box-shadow:0 0 0 4px rgba(226,150,95,.3)}
.bt__pm{display:grid;place-items:center;width:38px;height:38px;border-radius:11px;background:var(--sunk);border:1px solid var(--line-2);color:var(--ink-2)}
.bt__pm svg{width:21px;height:21px}
.bt__pm.is-wallet,.bt__pm.is-card{color:var(--primary)}

/* ---- home: Marquee of prices ---- */
.tape{--gap:10px;display:flex;gap:var(--gap);margin:16px -16px 0;padding:4px 0;overflow:hidden;
  -webkit-mask-image:linear-gradient(90deg,transparent,#000 9%,#000 91%,transparent);mask-image:linear-gradient(90deg,transparent,#000 9%,#000 91%,transparent)}
.tape__run{flex:none;display:flex;gap:var(--gap);min-width:100%;justify-content:space-around;animation:tape var(--dur,50s) linear infinite}
.tape:hover .tape__run,.tape:focus-within .tape__run{animation-play-state:paused}
@keyframes tape{to{transform:translateX(calc(100% + var(--gap)))}}
.tape__it{display:inline-flex;align-items:center;gap:9px;height:46px;padding:0 6px 0 14px;border-radius:var(--r-pill);
  background:var(--surface);border:1px solid var(--line);white-space:nowrap;transition:border-color .15s}
.tape__it:hover{border-color:var(--primary)}
.tape__it b{font:600 14px/1 var(--f-text);color:var(--ink)}
.tape__it .num{color:var(--primary);font-size:14px}
.app-ic--xs{width:34px;height:34px;border-radius:50%;font-size:11px}
@media (prefers-reduced-motion:reduce){
  .tape{overflow-x:auto;scrollbar-width:none;-webkit-mask-image:none;mask-image:none;padding-inline:16px}
  .tape__run[aria-hidden]{display:none}}

/* ---- games as posters (home: a bento with the first one big; /games: an even grid) ---- */
.tiles{gap:10px}
.tile{--bw:1px;position:relative;display:block;height:100%;overflow:visible;border-radius:18px;background:var(--surface);
  border:1px solid var(--line);box-shadow:var(--shadow)}
.tile:hover{transform:translateY(-2px)}
.tile__art{display:grid;place-items:center;height:100%;aspect-ratio:3/4;margin:0;border-radius:17px;overflow:hidden;
  background:radial-gradient(120% 90% at 80% 0%,color-mix(in srgb,var(--c) 70%,#fff 12%),var(--c) 55%,color-mix(in srgb,var(--c) 60%,#000))}
.tile__mark{font:700 30px/1 var(--f-head);letter-spacing:.02em;margin-bottom:22%}
.tile__cap{position:absolute;inset:auto 0 0;z-index:1;display:grid;gap:1px;padding:30px 10px 10px;border-radius:0 0 17px 17px;
  background:linear-gradient(to top,rgba(12,9,7,.94) 0%,rgba(12,9,7,.62) 52%,transparent)}
.tile__name{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:0;padding:0;
  font:700 13.5px/19px var(--f-text);color:#FFF6EC;text-align:start}
.tile__meta{color:#E6C3A5;font-size:12px;line-height:17px}
.tile__meta .num{font-weight:600;font-size:12px;color:#F3C9A3}
.tiles--home{grid-template-columns:repeat(3,minmax(0,1fr));grid-auto-flow:dense}
.tiles--home>li.is-big{grid-column:span 2;grid-row:span 2}
.tile--big .tile__mark{font-size:64px}
.tile--big .tile__cap{padding:60px 16px 16px}
.tile--big .tile__name{font:700 22px/32px var(--f-head);-webkit-line-clamp:2}
.tile--big .tile__meta{font-size:13.5px;line-height:20px}
.tile--big .tile__meta .num{font-size:13.5px}
.games-top{display:flex;align-items:baseline;justify-content:space-between;gap:12px}
.games-top__n{color:var(--muted);font-size:14px}

/* ---- the packs on the home page: tickets with the Magic Card's light ---- */
.tk{--bw:1.5px}
.shelf__t b{font-family:var(--f-head)}

/* ---- game page: a banner over copper dots; a beam round the picked pack ---- */
.crumb{display:inline-flex;align-items:center;gap:4px;margin-bottom:12px;color:var(--muted);font:500 14px/22px var(--f-text)}
.crumb:hover{color:var(--primary)}
.crumb .ic{width:18px;height:18px}
/* the game's head: no box. Its picture, blurred, glows behind its icon (each game its own colours);
   the name, its rating, then how it arrives and its lowest price on one line */
.ghero{position:relative;isolation:isolate;display:flex;align-items:center;gap:14px;margin:0 0 22px;padding:6px 0}
/* the glow fades out inside its own box on every side (closest-side), so no edge ever shows; it stays
   within the page's side padding, so the page never scrolls sideways */
.ghero__glow{position:absolute;z-index:-1;inset-block:-30px;inset-inline-start:-16px;width:230px;background-size:cover;
  background-position:center;filter:blur(26px) saturate(1.7);opacity:.8;pointer-events:none;
  -webkit-mask-image:radial-gradient(closest-side,#000 30%,transparent);mask-image:radial-gradient(closest-side,#000 30%,transparent)}
.ghero__glow--plain{filter:blur(26px);opacity:.3}  /* one flat colour (no picture): a quieter light */
.ghero__t{min-width:0;flex:1}
[dir=rtl] .ghero h1,[dir=rtl] .tile__name{text-align:right}
.ghero h1{font-size:21px;line-height:30px;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;
  line-clamp:2;overflow:hidden}
.ghero .app-ic--hero{width:68px;height:68px;border-radius:20px;font-size:22px;
  box-shadow:inset 0 0 0 1px rgba(255,255,255,.18),0 12px 24px -12px rgba(0,0,0,.9)}
.ghero__meta{display:flex;flex-wrap:wrap;align-items:center;gap:2px 14px;margin-top:2px;color:var(--ink-2);font-size:13px;line-height:20px}
.ghero .tag{height:auto;padding:0;border:0;border-radius:0;background:none;color:var(--ink-2);font:500 13px/20px var(--f-text)}
.ghero .tag .ic{width:15px;height:15px}
.ghero__from .num{color:var(--primary);font-weight:700}
.ghero .grate{margin-top:0;font-size:13px;line-height:20px}
.ghero .grate .star{width:14px;height:14px}
.ghero .grate b{font-size:14px;line-height:20px}
@media (min-width:600px){
  .ghero{gap:16px;margin-bottom:26px}
  .ghero h1{font-size:25px;line-height:34px}
  .ghero .app-ic--hero{width:76px;height:76px;border-radius:22px}
  .ghero__glow{width:300px;inset-inline-start:-24px}
}
/* the packs' step: their number at its end; the provider's games have only this step on the page, so no 1 */
.step--packs .step__t{font-size:18px;line-height:26px;margin-bottom:12px}
.step__count{margin-inline-start:auto;color:var(--muted);font:500 13px/20px var(--f-text)}
.step--solo .step__n{display:none}
.gcard{--bw:1.5px}
.pack{--bw:1.5px}
.gcard>.fx-beam,.pack>.fx-beam{display:none}
.gcard:has(input:checked)>.fx-beam,.pack:has(input:checked)>.fx-beam{display:block}
.step__n{font-family:var(--f-num)}
.gcard__num,.tk__amt,.pack__amt,.tk--more b{font-family:var(--f-head);font-weight:600}

/* ---- cart: the steps, lines that sit beside their picture, the summary as a ticket ---- */
.cart-head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 16px;margin-bottom:18px}
.cart-head .page__title{margin:0}
.csteps{display:flex;align-items:center;gap:6px;list-style:none;margin:0;padding:0;counter-reset:none}
.csteps li{display:inline-flex;align-items:center;gap:6px;color:var(--muted);font:600 13px/1 var(--f-text)}
.csteps li+li::before{content:"";width:16px;height:1.5px;margin-inline-end:2px;border-radius:2px;background:var(--line-2)}
.csteps span{display:grid;place-items:center;width:28px;height:28px;border-radius:50%;background:var(--sunk);border:1px solid var(--line-2)}
.csteps .ic{width:15px;height:15px}
.csteps li[aria-current]{color:var(--ink)}
.csteps li[aria-current] span{background:var(--primary);border-color:var(--primary);color:var(--on-primary);box-shadow:0 0 0 4px var(--primary-tint)}
.cgroup{border-radius:20px;border-color:var(--line);background:linear-gradient(180deg,#221B16,var(--surface))}
.cgroup__t{display:flex;align-items:center;gap:8px;padding:13px 16px;font:600 15px/22px var(--f-head);color:var(--ink)}
.cgroup__t::before{content:"";width:8px;height:8px;border-radius:50%;background:var(--primary);box-shadow:0 0 0 4px var(--primary-tint)}
.citem{grid-template-columns:58px minmax(0,1fr) auto;grid-template-areas:"pic name fold" "pic row row" "more more more";
  column-gap:12px;row-gap:2px;align-items:center;padding:14px 16px}
.citem__top{display:contents}
.citem__pic{grid-area:pic;align-self:start;width:58px;height:58px;border-radius:16px}
.citem__pic b{font:600 17px/1 var(--f-head)}
.citem__name{grid-area:name;font:600 15.5px/22px var(--f-text)}
[dir=rtl] .citem__name{text-align:right}
.citem__fold{grid-area:fold;width:36px;height:36px}
.citem__row{grid-area:row}
.citem__price{font-size:17px;color:var(--ink)}
.citem__more{grid-area:more;margin-top:10px}
.cstep output,.citem__one{height:34px;min-width:44px}
.cstep button{width:34px;height:34px}
.checkout{--pad:20px;position:relative;gap:12px;padding:20px var(--pad);border-radius:22px;border-color:var(--line-2);
  background:radial-gradient(120% 70% at 100% 0%,#33251B,var(--surface) 60%)}
.checkout__t{font-size:17px;line-height:26px;color:var(--ink-2)}
.checkout .sum b{font-size:28px;line-height:36px;color:var(--ink)}
.checkout .sum--muted b{font-size:16px;line-height:24px;color:var(--ink-2)}
/* the ticket's tear: a perforated line with a notch on each side */
.checkout__cut{position:relative;height:0;margin:4px 0;border-top:1.5px dashed var(--line-2)}
.checkout__cut::before,.checkout__cut::after{content:"";position:absolute;top:calc(var(--notch)*-1 - .75px);width:calc(var(--notch)*2);
  height:calc(var(--notch)*2);border-radius:50%;background:var(--bg);border:1px solid var(--line-2)}
.checkout__cut::before{inset-inline-start:calc(var(--pad)*-1 - var(--notch) - 1px);clip-path:inset(0 0 0 50%)}
.checkout__cut::after{inset-inline-end:calc(var(--pad)*-1 - var(--notch) - 1px);clip-path:inset(0 50% 0 0)}
[dir=rtl] .checkout__cut::before{clip-path:inset(0 50% 0 0)}
[dir=rtl] .checkout__cut::after{clip-path:inset(0 0 0 50%)}
.opt{--bw:1.5px;position:relative;isolation:isolate;padding:13px 14px;border-radius:16px}
.opt>.fx-beam{display:none}
.opt:has(input:checked)>.fx-beam{display:block}
.opt__ic{display:grid;place-items:center;flex:none;width:40px;height:40px;border-radius:12px;background:var(--sunk);color:var(--ink-2);transition:background-color .15s,color .15s}
.opt__ic .ic{width:21px;height:21px}
.opt:has(input:checked) .opt__ic{background:var(--primary)}
.opt .opt__ic .ic{color:var(--ink-2)}
.opt:has(input:checked) .opt__ic .ic{color:var(--on-primary)}
.checkout__pms{display:flex;justify-content:center;gap:6px;list-style:none;margin:2px 0 0;padding:0}
.checkout__pms .bt__pm{width:40px;height:30px;border-radius:9px}
.checkout__pms .bt__pm svg{width:19px;height:19px}
.checkout .secure{margin-top:-2px}
@media (min-width:960px){
  .cart-head{margin-bottom:24px}
  .checkout{--pad:24px;padding:24px var(--pad)}
}

/* ---- account: the wallet card with dots and a beam, shortcuts as a bento, the links beside them ---- */
.wallet-card{--bw:1px;isolation:isolate}
.wallet-card>.fx-dots,.wallet-card>.fx-beam{position:absolute}
.wallet-card>.fx-dots{-webkit-mask-image:radial-gradient(ellipse 70% 90% at 0% 100%,#000,transparent 70%);
  mask-image:radial-gradient(ellipse 70% 90% at 0% 100%,#000,transparent 70%)}
.wallet-card>.fx-beam{z-index:2;animation-duration:8s}
.wallet-card b.bal{margin-top:2px}
.wallet-card__me{display:flex;align-items:center;gap:8px;margin-top:6px;font-size:14px;line-height:22px;opacity:.92}
.wallet-card__me .who__av{width:32px;height:32px;font-size:13px}
.quick{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:12px}
.qa{--bw:1px;position:relative;isolation:isolate;display:grid;align-content:start;gap:2px;padding:14px;border-radius:18px;
  background:var(--surface);border:1px solid var(--line);box-shadow:var(--shadow);transition:transform .15s var(--ease),border-color .15s}
.qa:active{transform:scale(.97)}
.qa__ic{display:grid;place-items:center;width:40px;height:40px;margin-bottom:8px;border-radius:13px;background:var(--primary-tint);color:var(--primary)}
.qa__ic .ic{width:21px;height:21px}
.qa:last-child:nth-child(odd){grid-column:1/-1;grid-template-columns:auto minmax(0,1fr);column-gap:12px;align-items:center}
.qa:last-child:nth-child(odd) .qa__ic{grid-row:1/span 2;margin:0}
.qa:first-child .qa__ic{background:linear-gradient(140deg,#F3C07E,var(--primary));color:var(--on-primary)}
.qa b{font:600 15px/22px var(--f-head)}
.qa small{color:var(--muted);font-size:12.5px;line-height:18px}
@media (hover:hover){.qa:hover{border-color:var(--line-2)}}
.acct .menu:first-child{margin-top:24px}
/* the wallet top-up: two transfers side by side, the card under them, then its amount */
.ways{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.ways--one{grid-template-columns:1fr}
.way{padding:16px;cursor:pointer}
.way input{position:absolute;opacity:0;pointer-events:none}
.way:has(input:focus-visible){outline:3px solid var(--primary-tint);outline-offset:2px}
.way:not(.way--wide){display:grid;justify-items:start;gap:12px}
.way>b,.way .opt__t b{font:600 17px/24px var(--f-text);color:var(--ink)}
.way--wide{grid-column:1/-1}
.way__ok{display:grid;place-items:center;flex:none;width:24px;height:24px;border-radius:50%;border:1.5px solid var(--line-2)}
.way:not(.way--wide) .way__ok{position:absolute;inset-inline-end:14px;top:14px}
.way .way__ok .ic{width:14px;height:14px;color:var(--on-primary);opacity:0}
.way:has(input:checked) .way__ok{background:var(--primary);border-color:var(--primary)}
.way:has(input:checked) .way__ok .ic{opacity:1}
.way__off{flex:none;padding:3px 10px;border-radius:99px;background:var(--sunk);color:var(--ink-2);font:600 12px/18px var(--f-text);white-space:nowrap}
.way__amt{margin-top:16px}
[data-topup] .btn,[data-manual] .btn{margin-top:18px}
.amt{position:relative;display:block}
.field .amt input{text-align:right;font-size:20px;font-weight:600;padding-left:56px}
.field .amt input::placeholder{font-size:16px;font-weight:500}
.amt i{position:absolute;left:16px;top:50%;transform:translateY(-50%);font:500 15px/20px var(--f-text);color:var(--ink-2);pointer-events:none}
.mwait{display:flex;align-items:center;gap:12px;margin-top:14px;padding:12px 14px;border:1px solid var(--line-2);border-radius:16px;background:var(--surface);color:var(--ink)}
.mwait .opt__ic{color:var(--primary)}
.mwait>.ic{width:18px;height:18px;color:var(--muted)}
/* a transfer: the account, then the form, then how it is going */
.mpay{border:1px solid var(--line-2);border-radius:20px;background:var(--surface);overflow:hidden}
.mpay small{display:block;color:var(--muted);font:500 13px/20px var(--f-text)}
.mpay b{font:600 17px/26px var(--f-text);color:var(--ink)}
.mpay__top{display:grid;gap:4px;padding:18px;background:radial-gradient(120% 130% at 100% 0,color-mix(in srgb,var(--primary) 30%,transparent),transparent 62%)}
.mpay__top>span{color:var(--ink-2);font:500 14px/22px var(--f-text)}
.mpay__num{display:flex;align-items:center;justify-content:space-between;gap:12px}
.mpay__num b{min-width:0;font:600 27px/38px var(--f-head);font-variant-numeric:tabular-nums lining-nums;overflow-wrap:anywhere}
.mpay__num.is-long b{font-size:18px;line-height:28px}
.mpay__row{padding:13px 18px;border-top:1px dashed var(--line-2)}
.mpay--two{display:grid;grid-template-columns:1fr 1fr;margin:14px 0 18px;padding:14px 18px}
.mpay--two>div:last-child{text-align:end}
.mpay--two~.btn+.btn{margin-top:10px}
.page__title .nw{white-space:nowrap}
.mpay__tip{display:flex;gap:8px;margin-top:12px;color:var(--ink-2);font-size:13.5px;line-height:21px}
.mpay__tip .ic{flex:none;width:17px;height:17px;margin-top:2px;color:var(--primary)}
.up{display:flex;align-items:center;gap:14px;margin:14px 0;padding:12px 14px;border:1.5px dashed #6A5645;border-radius:16px;background:var(--surface);cursor:pointer}
.up:hover,.up:focus-within{border-color:var(--primary)}
.up__pic{display:grid;place-items:center;flex:none;width:56px;height:70px;border-radius:10px;background:var(--sunk);color:var(--primary);overflow:hidden}
.up__pic .ic{width:26px;height:26px}
.up__pic img{width:100%;height:100%;object-fit:cover;object-position:top}
.up>i{flex:none;font:600 14px/20px var(--f-text);color:var(--primary)}
.mstate{display:grid;justify-items:center;gap:6px;padding:14px 0 4px;text-align:center}
.mstate__ic{display:grid;place-items:center;width:74px;height:74px;margin-bottom:14px;border-radius:50%;background:var(--lit);color:var(--primary);box-shadow:0 0 0 8px var(--primary-tint)}
.mstate__ic .ic{width:34px;height:34px}
.mstate h1{margin:0;font:600 25px/34px var(--f-head);color:var(--ink)}
.mstate p{max-width:34ch;margin:0;color:var(--ink-2);font-size:15px;line-height:24px}
.mstate.is-no .mstate__ic{color:var(--bad);box-shadow:0 0 0 8px color-mix(in srgb,var(--bad) 14%,transparent)}
.msteps{display:grid;margin:24px 0 0;padding:18px;list-style:none;border:1px solid var(--line-2);border-radius:20px;background:var(--surface)}
.msteps li{position:relative;display:grid;grid-template-columns:28px minmax(0,1fr) auto;gap:12px;padding-bottom:20px;color:var(--muted)}
.msteps li:last-child{padding-bottom:0}
.msteps li:not(:last-child)::before{content:"";position:absolute;inset-inline-start:13px;top:28px;bottom:0;width:2px;background:var(--line-2)}
.msteps li.is-ok:not(:last-child)::before{background:var(--primary)}
.msteps i{display:grid;place-items:center;width:28px;height:28px;border-radius:50%;border:2px solid var(--line-2);background:var(--surface)}
.msteps i .ic{width:15px;height:15px}
.msteps b{font:600 15px/28px var(--f-text)}
.msteps small{font:500 13px/28px var(--f-text)}
.msteps .is-ok i{border-color:var(--primary);background:var(--primary);color:var(--on-primary)}
.msteps .is-now i{border-color:var(--primary);color:var(--primary);box-shadow:0 0 0 4px var(--primary-tint)}
.msteps .is-no i{border-color:var(--bad);color:var(--bad)}
.msteps :is(.is-ok,.is-now,.is-no) b{color:var(--ink)}
@media (min-width:960px){
  .acct{max-width:1000px}
  .acct__grid{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:40px;align-items:start}
  .acct .menu:first-child{margin-top:64px}
  .quick{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
}

/* ---- UC codes, orders, support, sign in ---- */
.rd-tk--wait{--bw:1px}
.rd-tk--wait>.fx-beam{border-radius:inherit}
.btn--shimmer:disabled .shim{display:none}
.btn--shimmer:disabled .shim__bg{background:var(--sunk);box-shadow:none}
.btn--shimmer:disabled{background:var(--sunk);color:var(--muted);opacity:1}
.ocard{--bw:1px;position:relative;isolation:isolate}
.ocard>.fx-beam{z-index:3}
/* copper dots behind the top of the receipt-style heroes (security, support, receipts) */
.rcpt__hero{position:relative;isolation:isolate}
.rcpt__hero::before{content:"";position:absolute;inset:0;z-index:-1;pointer-events:none;
  background-image:radial-gradient(circle,rgba(240,165,58,.3) 1px,transparent 1.6px);background-size:18px 18px;
  -webkit-mask-image:radial-gradient(ellipse 70% 90% at 50% 0%,#000,transparent 72%);mask-image:radial-gradient(ellipse 70% 90% at 50% 0%,#000,transparent 72%)}
.help-tile{--bw:1px;position:relative;isolation:isolate}
.auth{position:relative;isolation:isolate;overflow:hidden;border-color:var(--line-2)}
.auth::before{content:"";position:absolute;inset:0 0 auto;height:200px;z-index:-1;pointer-events:none;
  background-image:radial-gradient(circle,rgba(240,165,58,.28) 1px,transparent 1.6px);background-size:18px 18px;
  -webkit-mask-image:radial-gradient(ellipse 70% 100% at 85% 0%,#000,transparent 70%);mask-image:radial-gradient(ellipse 70% 100% at 85% 0%,#000,transparent 70%)}
.auth__ic{background:linear-gradient(140deg,#F3C07E,var(--primary));color:var(--on-primary);box-shadow:0 0 0 6px var(--primary-tint)}
.login-split{max-width:460px}
.login-side{display:none}
@media (min-width:960px){
  .login-split{max-width:1000px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,460px);gap:28px;align-items:stretch}
  .login-side{position:relative;overflow:hidden;display:grid;align-content:center;gap:10px;padding:44px;border-radius:24px;
    border:1px solid var(--line-2);background:radial-gradient(130% 120% at 100% 0%,#43301F 0%,#271D16 48%,var(--surface) 100%)}
  .login-side>*:not(.fx-dots):not(.bt__glow){position:relative;z-index:1}
  .login-side__k{color:var(--primary);font:600 15px/22px var(--f-text)}
  .login-side__h{font:700 34px/50px var(--f-head);color:#FFF8F1;max-width:420px}
  .login-side ul{display:grid;gap:12px;list-style:none;margin:14px 0 0;padding:0}
  .login-side li{display:flex;align-items:center;gap:10px;color:var(--ink-2);font-size:15px;line-height:24px}
  .login-side li .ic{width:20px;height:20px;color:var(--primary)}
}
.confetti{position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:90}

/* ---- حاسبة معركة الشعبية: two sides across a VS, the winner with the beam ---- */
.vs-page{max-width:560px}
.vs-head{position:relative;overflow:hidden;display:flex;align-items:center;gap:14px;margin-bottom:16px;padding:18px;border-radius:22px;
  border:1px solid var(--line-2);background:radial-gradient(130% 130% at 100% 0%,#43301F 0%,#271D16 50%,var(--surface) 100%)}
.vs-head>*:not(.fx-dots){position:relative;z-index:1}
.vs-head__ic{display:grid;place-items:center;flex:none;width:52px;height:52px;border-radius:16px;
  background:linear-gradient(140deg,#F3C07E,var(--primary));color:var(--on-primary);box-shadow:0 0 0 6px var(--primary-tint)}
.vs-head__ic .ic{width:28px;height:28px}
.vs-head .page__title{margin:0;font-size:24px;line-height:34px}
.vs-head p{color:var(--ink-2);font-size:14px;line-height:22px}
.vs-modes{border:0;margin:0 0 14px;padding:4px;min-width:0}
.vs-modes label{position:relative;cursor:pointer}
.vs-modes label>span{display:flex;align-items:center;justify-content:center;gap:6px;height:42px;border-radius:12px;color:var(--ink-2);
  font:600 14.5px/1 var(--f-text);transition:background-color .15s,color .15s}
.vs-modes .ic{width:18px;height:18px}
.vs-modes input:checked+span{background:var(--primary);color:var(--on-primary)}
.vs-modes input:focus-visible+span{outline:2.5px solid var(--primary);outline-offset:2px}
.vs-arena{position:relative;display:grid;grid-template-columns:1fr 1fr;gap:12px}
.vs-side{--bw:1px;position:relative;isolation:isolate;display:grid;align-content:start;gap:10px;min-width:0;padding:14px 12px 14px;
  border-radius:20px;background:var(--surface);border:1px solid var(--line);transition:opacity .2s,border-color .2s}
.vs-side>.fx-beam{display:none}
.vs-side.is-win{border-color:color-mix(in srgb,var(--primary) 55%,var(--line));background:radial-gradient(120% 90% at 50% 0%,#3A2716,var(--surface) 70%)}
.vs-side.is-win>.fx-beam{display:block}
.vs-side.is-lose{opacity:.78}
.vs-side__who{justify-self:start;padding:3px 10px;border-radius:var(--r-pill);background:var(--sunk);color:var(--ink-2);font:600 12.5px/18px var(--f-text)}
.vs-side--opp .vs-side__who{justify-self:end}
.vs-side.is-win .vs-side__who{background:var(--primary);color:var(--on-primary)}
.vs-in{display:grid;gap:6px}
.vs-in span{color:var(--muted);font-size:12.5px;line-height:18px}
.vs-in input{width:100%;height:52px;padding:0 10px;border-radius:14px;border:1.5px solid var(--line-2);background:var(--bg);color:var(--ink);
  font:700 20px/1 var(--f-num);font-variant-numeric:tabular-nums;text-align:center;transition:border-color .15s,box-shadow .15s}
.vs-in input:focus{outline:none;border-color:var(--primary);box-shadow:0 0 0 4px var(--primary-tint)}
.vs-out{display:grid;gap:6px;padding-top:10px;border-top:1.5px dashed var(--line-2)}
.vs-pts{color:var(--muted);font-size:13px;line-height:20px}
.vs-pts b{color:var(--ink-2);font-size:15px}
.vs-res{display:grid}
.vs-res small{color:var(--muted);font-size:12px;line-height:18px}
.vs-res b{font:700 34px/42px var(--f-head);color:var(--ink)}
.vs-side.is-win .vs-res b{color:var(--primary)}
.vs-badge{position:absolute;top:50%;left:50%;z-index:4;display:grid;place-items:center;width:44px;height:44px;margin:-22px 0 0 -22px;
  border-radius:50%;background:var(--bg);border:1.5px solid var(--line-2);color:var(--primary);font:700 14px/1 var(--f-head);letter-spacing:.04em;
  box-shadow:0 0 0 5px var(--bg)}
.vs-verdict{display:flex;align-items:center;gap:12px;margin-top:12px;padding:14px 16px;border-radius:18px;border:1px solid var(--line);background:var(--surface)}
.vs-verdict[hidden]{display:none}
.vs-verdict__ic{display:grid;place-items:center;flex:none;width:40px;height:40px;border-radius:50%}
.vs-verdict__ic .ic{width:22px;height:22px;stroke-width:2.4}
.vs-verdict p{display:grid}
.vs-verdict b{font:700 18px/26px var(--f-head)}
.vs-verdict span{color:var(--ink-2);font-size:14px;line-height:22px}
.vs-verdict.is-win{border-color:color-mix(in srgb,var(--ok) 40%,var(--line))}
.vs-verdict.is-win .vs-verdict__ic{background:var(--ok-bg);color:var(--ok)}
.vs-verdict.is-win b{color:var(--ok)}
.vs-verdict.is-lose .vs-verdict__ic{background:var(--bad-bg);color:var(--bad)}
.vs-verdict.is-lose b{color:var(--bad)}
.vs-go{margin-top:14px}
.vs-page.is-live .vs-go{display:none}
.vs-share{margin-top:10px}
.vs-share[hidden]{display:none}
.vs-tiers{margin-top:18px}
.vs-tiers__in{padding:0 16px 16px}
.vs-table{width:100%;border-collapse:collapse;font-size:14px;line-height:22px}
.vs-table[hidden]{display:none}
.vs-table th{padding:8px 10px;background:var(--sunk);color:var(--muted);font-weight:600;text-align:start}
.vs-table th:first-child{border-start-start-radius:10px;border-end-start-radius:10px}
.vs-table th:last-child{border-start-end-radius:10px;border-end-end-radius:10px;text-align:end}
.vs-table td{padding:8px 10px;border-bottom:1px solid var(--line)}
.vs-table td:last-child{text-align:end;color:var(--primary);font-weight:700}
.vs-table tr.is-hit td{background:var(--primary-tint)}
.vs-rule{margin-top:10px;color:var(--muted);font-size:13px;line-height:20px}
.dw-feature--vs{border-style:solid}
@media (min-width:960px){
  .vs-head{padding:24px 26px}
  .vs-head .page__title{font-size:30px;line-height:42px}
  .vs-arena{gap:20px}
  .vs-side{padding:20px 18px}
  .vs-in input{height:58px;font-size:24px}
  .vs-res b{font-size:42px;line-height:52px}
  .vs-badge{width:54px;height:54px;margin:-27px 0 0 -27px;font-size:16px}
}

/* ---- home: the owner's offers above the games (banners.py). One fills the row; more swipe on a
   phone or a tablet and sit side by side on a wide screen. Nothing moves on its own. Type sizes
   follow the card's size, so the words always fit (2 lines of title, 1 or 2 of text, the button). ---- */
.promos{margin:0 0 22px}
.promos__pv{margin:0 0 10px;padding:10px 12px;border-radius:12px;background:var(--warn-bg);color:var(--warn);font-size:13.5px;line-height:21px}
.promos__row{display:grid;grid-auto-flow:column;grid-auto-columns:88%;gap:10px;margin:0 -16px;padding:0 16px 4px;list-style:none;
  overflow-x:auto;overscroll-behavior-x:contain;scroll-snap-type:x mandatory;scroll-padding-inline:16px;scrollbar-width:none}
.promos__row::-webkit-scrollbar{display:none}
.promos--1 .promos__row{grid-auto-columns:100%;overflow:visible}
.promo{min-width:0;scroll-snap-align:start}
.promo__card{position:relative;isolation:isolate;display:block;overflow:hidden;aspect-ratio:2/1;border-radius:20px;color:#FFF6EC;
  background:radial-gradient(130% 130% at 100% 0%,#4A3321 0%,#2A1F17 52%,var(--surface) 100%);border:1px solid var(--line-2);
  box-shadow:0 16px 32px -22px rgba(0,0,0,.9);transition:border-color .15s}
.promo__img{position:absolute;inset:0;z-index:-2;width:100%;height:100%;object-fit:cover}
.promo__card>.fx-dots{z-index:-2;-webkit-mask-image:radial-gradient(ellipse 80% 95% at 0% 0%,#000,transparent 70%);
  mask-image:radial-gradient(ellipse 80% 95% at 0% 0%,#000,transparent 70%)}
.promo__shade{position:absolute;inset:0;z-index:-1;
  background:linear-gradient(to left,rgba(12,9,7,.88) 0%,rgba(12,9,7,.62) 46%,rgba(12,9,7,.06) 82%,transparent)}
.promo__body{position:absolute;inset-block:0;inset-inline-start:0;display:flex;flex-direction:column;justify-content:center;
  justify-content:safe center;align-items:flex-start;gap:4px;width:74%;padding:12px 14px}
.promo__body>*{flex-shrink:0;max-width:100%}
.promo__body--end{justify-content:flex-end;width:auto}
.promo__t{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;
  font:700 17px/24px var(--f-head);overflow-wrap:anywhere;text-shadow:0 1px 10px rgba(0,0,0,.45)}
.promo__x{display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;overflow:hidden;color:#EAD7C4;font-size:13px;line-height:19px}
.promo__go{display:inline-flex;align-items:center;gap:4px;height:32px;margin-top:4px;padding:0 10px 0 12px;border-radius:var(--r-pill);
  background:var(--primary);color:var(--on-primary);font:700 13.5px/1 var(--f-text);box-shadow:0 6px 16px -8px rgba(226,150,95,.7)}
.promo__go .ic{width:16px;height:16px}
.promo__tag{position:absolute;bottom:10px;inset-inline-end:10px;padding:3px 10px;border-radius:var(--r-pill);
  background:rgba(12,9,7,.8);border:1px solid rgba(240,181,96,.35);color:var(--warn);font:600 12px/18px var(--f-text)}
/* one offer alone: the whole row, a little more room for the words */
.promos--1 .promo__body{width:68%;padding:14px 16px;gap:5px}
.promos--1 .promo__t{font-size:19px;line-height:27px}
.promos--1 .promo__x{-webkit-line-clamp:2;font-size:13.5px;line-height:20px}
.promos--1 .promo__go{height:36px;padding:0 12px 0 14px;font-size:14px}
a.promo__card:focus-visible{outline:2px solid var(--primary);outline-offset:3px}
@media (hover:hover){a.promo__card:hover{border-color:color-mix(in srgb,var(--primary) 60%,var(--line-2))}}
/* the motion the owner picked: a light running round each card (Border Beam, out of step from one
   card to the next), a shine across the button, and on phones the cards turn every 4 seconds */
.promo__card>.fx-beam{--bw:0px;inset:0;z-index:1;padding:2px;animation-duration:6s}
.promo:nth-child(2) .fx-beam{animation-delay:-2s}
.promo:nth-child(3) .fx-beam{animation-delay:-4s}
.promo__go{position:relative;overflow:hidden}
.promo__go::after{content:"";position:absolute;inset:0;pointer-events:none;transform:translateX(130%);
  background:linear-gradient(100deg,transparent 30%,rgba(255,255,255,.55) 50%,transparent 70%);
  animation:promo-shine 3.4s ease-in-out infinite}
.promo:nth-child(2) .promo__go::after{animation-delay:1.1s}
.promo:nth-child(3) .promo__go::after{animation-delay:2.2s}
@keyframes promo-shine{0%,55%{transform:translateX(130%)}100%{transform:translateX(-130%)}}
.promos__dots{display:none;justify-content:center;gap:4px;margin-top:6px}
.promos.is-live .promos__dots{display:flex}
.promos__dot{width:30px;height:24px;padding:9px 4px;border:0;background:var(--line-2);background-clip:content-box;
  border-radius:6px;cursor:pointer}
.promos__dot i{display:block;width:0;height:6px;border-radius:3px;background:var(--primary)}
.promos__dot.is-on i{width:100%}
.promos.is-auto .promos__dot.is-on i{animation:promo-fill 4s linear both}
@keyframes promo-fill{from{width:0}to{width:100%}}
@media (prefers-reduced-motion:reduce){
  .promo__card{transition:none}
  .promo__go::after{display:none;animation:none}
  .promos.is-auto .promos__dot.is-on i{animation:none}
}
@media (min-width:600px){  /* tablets: the column is still narrow, so the cards keep swiping */
  .promos__row{grid-auto-columns:84%}
  .promos--1 .promos__row{grid-auto-columns:100%}
  .promo__body{width:min(68%,440px);padding:14px 18px;gap:5px}
  .promo__t{font-size:19px;line-height:27px}
  .promo__x{-webkit-line-clamp:2;font-size:13.5px;line-height:20px}
  .promo__go{height:36px;padding:0 12px 0 14px;font-size:14px}
  .promos--1 .promo__card{aspect-ratio:5/2}
  .promos--1 .promo__body{width:min(60%,520px);padding:18px 24px}
  .promos--1 .promo__t{font-size:22px;line-height:31px}
}
@media (min-width:600px) and (max-width:959px){  /* the strip ends at the column: a soft edge, not a cut */
  .promos:not(.promos--1) .promos__row{-webkit-mask-image:linear-gradient(to right,transparent,#000 16px,#000 calc(100% - 16px),transparent);
    mask-image:linear-gradient(to right,transparent,#000 16px,#000 calc(100% - 16px),transparent)}
}
@media (min-width:960px){
  .promos{margin-bottom:30px}
  .promos__row{grid-auto-flow:row;grid-template-columns:repeat(var(--n,1),minmax(0,1fr));gap:18px;margin:0;padding:0;overflow:visible}
  .promos.is-live .promos__dots{display:none}
  .promos--2 .promos__row{--n:2}
  .promos--3 .promos__row{--n:3}
  .promos--1 .promo__card{aspect-ratio:16/5;border-radius:24px}
  .promos--1 .promo__body{width:min(52%,560px);padding:28px 40px;gap:8px}
  .promos--1 .promo__t{font-size:32px;line-height:44px}
  .promos--1 .promo__x{font-size:16px;line-height:26px}
  .promos--1 .promo__go{height:42px;padding:0 16px 0 18px;font-size:15px}
  .promos--2 .promo__t{font-size:22px;line-height:31px}
  .promos--2 .promo__go{height:38px}
  .promos--3 .promo__body{width:74%;padding:14px 16px;gap:4px}
  .promos--3 .promo__t{font-size:17px;line-height:25px}
  .promos--3 .promo__x{-webkit-line-clamp:1}
  .promos--3 .promo__go{height:34px;font-size:13.5px}
}

/* ---- the owner's notice: a bar under the header (not on the cart and the payment steps) ---- */
.notice{background:var(--warn-bg);border-bottom:1px solid rgba(240,181,96,.28)}
.notice__in{display:flex;align-items:flex-start;gap:10px;padding-top:10px;padding-bottom:10px}
.notice__in>.ic{flex:none;width:20px;height:20px;margin-top:2px;color:var(--warn)}
.notice p{flex:1;min-width:0;margin:0;color:var(--ink-2);font-size:14px;line-height:23px}
.notice b{color:var(--ink);font-weight:700}
.notice__x{margin-inline-start:6px}
.notice__go{margin-inline-start:8px;color:var(--warn);font-weight:700;text-decoration:underline;text-underline-offset:3px;white-space:nowrap}
.notice__tag{flex:none;align-self:center;padding:2px 10px;border-radius:var(--r-pill);background:rgba(12,9,7,.5);color:var(--warn);
  font:600 12px/18px var(--f-text)}

/* wider screens */
@media (min-width:600px){
  .tiles--home{grid-template-columns:repeat(4,minmax(0,1fr))}
}
@media (min-width:960px){
  .bento{grid-template-columns:1fr}
  .bt--main{padding:44px 48px 40px;align-content:center}
  .bt__h{font-size:48px;line-height:70px}
  .bt__sub{font-size:17px;line-height:28px;max-width:520px}
  .bt--main .search{margin-top:26px;max-width:560px}
  .tape{margin:22px 0 0}
  .tiles{gap:16px}
  .tiles--home{grid-template-columns:repeat(6,minmax(0,1fr))}
  .tile__name{font-size:14.5px;line-height:21px}
  .tile--big .tile__name{font-size:28px;line-height:40px}
  .ghero{gap:20px;padding:8px 0;margin-bottom:30px}
  .ghero h1{font-size:28px;line-height:38px}
  .ghero .app-ic--hero{width:84px;height:84px;border-radius:24px}
  .ghero__glow{width:420px;inset-inline-start:-70px;inset-block:-40px}
}
"""

APP_JS = r"""
(function () {
  // the provider's player ID: English digits only (Arabic ones become English), 7 to 15
  var ID_ATTRS = ' maxlength="15" inputmode="numeric" pattern="[0-9]*" dir="ltr" data-id', ID_OK = /^[0-9]{7,15}$/;
  var digits = function (v) {
    return String(v).replace(/[\u0660-\u0669\u06F0-\u06F9]/g, function (d) { return String(d.charCodeAt(0) & 15); })
      .replace(/[^0-9]/g, "").slice(0, 15);
  };
  document.addEventListener("input", function (e) {
    var f = e.target;
    if (!f.hasAttribute || !f.hasAttribute("data-id")) return;
    var v = digits(f.value);
    if (v !== f.value) f.value = v;  // letters, spaces and signs never stay in the field
    var box = f.closest("[data-isheet], [data-esheet]"), msg = box && box.querySelector("[data-error], [data-esheet-error]");
    if (msg) msg.textContent = "";  // the old complaint goes once they type again
  });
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
  var PLUS = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>', MINUS = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M5 12h14"/></svg>';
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
      return r.json().catch(function () { return { error: "صار خطأ، حاول مرة ثانية" }; })
        .then(function (d) { d._status = r.status; return d; });
    }).catch(function () { return { error: "تأكد من اتصالك بالإنترنت" }; });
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
        if (d.error || d.html === undefined) { moreErr.textContent = d.error || "صار خطأ، حاول مرة ثانية"; return; }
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

  // wallet top-up: a transfer (its own page), or the card with an amount written here
  var topup = document.querySelector("[data-topup]");
  if (topup) {
    var tamt = topup.querySelector("[name=amount]"), terr = topup.querySelector("[data-error]");
    var way = function () { return (topup.querySelector("[name=way]:checked") || {}).value; };
    var showWay = function () {
      var card = way() === "card";
      topup.querySelector("[data-amt]").hidden = !card;
      topup.querySelector("[data-go]").textContent = card ? "متابعة للدفع" : "متابعة";
      terr.textContent = "";
    };
    topup.querySelectorAll("[name=way]").forEach(function (r) { r.addEventListener("change", showWay); });
    window.addEventListener("pageshow", showWay);  // back from the next page: the browser kept the choice
    topup.addEventListener("input", function () { terr.textContent = ""; });
    topup.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!way()) { terr.textContent = "اختر طريقة الشحن"; return; }
      if (way() !== "card") { location.href = "/wallet/" + way(); return; }
      var amount = tamt.value.trim();
      if (!amount) { terr.textContent = "اكتب المبلغ"; tamt.focus(); return; }
      var btn = topup.querySelector("[type=submit]");
      btn.disabled = true; terr.textContent = "";
      api("/api/topup", { amount: amount }).then(function (d) {
        if (d.url) { location.href = d.url; return; }
        btn.disabled = false; terr.textContent = d.error || "صار خطأ، حاول مرة ثانية";
      });
    });
  }

  // a transfer to the owner: the picture is made smaller here, then it all goes together
  var manual = document.querySelector("[data-manual]");
  if (manual) (function () {
    var file = manual.querySelector("[name=proof]"), merr = manual.querySelector("[data-error]");
    var mbtn = manual.querySelector("[type=submit]"), mgo = manual.querySelector("[data-go]");
    var pic = manual.querySelector("[data-up-pic]"), utext = manual.querySelector("[data-up-text]");
    var proof = null, ugo = manual.querySelector("[data-up-go]");
    function smaller(f) {
      return new Promise(function (ok, no) {
        var reader = new FileReader();
        reader.onerror = no;
        reader.onload = function () {
          var im = new Image();
          im.onerror = no;
          im.onload = function () {
            var k = Math.min(1, 1400 / im.naturalWidth, 2200 / im.naturalHeight), c = document.createElement("canvas");
            c.width = Math.max(1, Math.round(im.naturalWidth * k)); c.height = Math.max(1, Math.round(im.naturalHeight * k));
            var g = c.getContext("2d");
            g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(im, 0, 0, c.width, c.height);
            c.toBlob(function (b) { if (b) ok({ blob: b, url: c.toDataURL("image/jpeg", 0.5) }); else no(); }, "image/jpeg", 0.82);
          };
          im.src = reader.result;
        };
        reader.readAsDataURL(f);
      });
    }
    file.addEventListener("change", function () {
      var f = file.files && file.files[0];
      if (!f) return;
      merr.textContent = ""; proof = null; utext.textContent = "نجهّز الصورة…";
      smaller(f).then(function (r) {
        proof = r.blob; pic.textContent = "";
        var im = new Image(); im.alt = ""; im.src = r.url; pic.appendChild(im);
        utext.textContent = "الصورة جاهزة"; ugo.textContent = "تغيير";
      }).catch(function () {
        utext.textContent = "اضغط واختر الصورة من جوالك"; ugo.textContent = "اختيار";
        merr.textContent = "ما قدرنا نقرأ الصورة. جرّب صورة ثانية (PNG أو JPG)";
      });
    });
    function send() {
      var d = new FormData();
      d.append("rid", manual.dataset.rid); d.append("way", manual.dataset.way);
      d.append("amount", manual.elements.amount.value.trim()); d.append("sender", manual.elements.sender.value.trim());
      d.append("proof", proof, "proof.jpg");
      return fetch("/api/wallet/manual", { method: "POST", credentials: "same-origin", cache: "no-store",
        headers: { "X-Requested-With": "tr" }, body: d })
        .then(function (r) { return r.json().catch(function () { return { retry: true }; }); }, function () { return { retry: true }; });
    }
    manual.addEventListener("input", function () { merr.textContent = ""; });
    manual.addEventListener("submit", function (e) {
      e.preventDefault();
      var miss = !manual.elements.amount.value.trim() ? ["اكتب المبلغ اللي حوّلته", manual.elements.amount]
        : !proof ? ["ارفع صورة التحويل", file]
        : manual.elements.sender.value.trim().length < 2 ? ["اكتب الاسم اللي حوّلت منه", manual.elements.sender] : null;
      if (miss) { merr.textContent = miss[0]; miss[1].focus(); return; }
      mbtn.disabled = true; merr.textContent = ""; mgo.textContent = "جاري الإرسال…";
      send().then(function (d) {  // a server that just restarted forgot this page was open: open it again, once
        if (!d.retry) return d;
        return fetch(location.href, { credentials: "same-origin", cache: "no-store" }).then(send, function () { return d; });
      }).then(function (d) {
        if (d.url) { location.replace(d.url); return; }
        mbtn.disabled = false; mgo.textContent = "أرسلت التحويل";
        merr.textContent = d.error || "ما انرسل. تأكد من اتصالك وحاول مرة ثانية";
      });
    });
  })();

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
      var none = document.querySelector("[data-search-empty]");
      if (none) none.hidden = !q || !!document.querySelector("[data-searchable] li:not([hidden])");
      document.querySelectorAll("[data-search-hide]").forEach(function (el) { el.hidden = !!q; });
    });
  });

  // the home page's offers, on a phone or a tablet (where they swipe): they turn by themselves
  // every 4 seconds, only while on screen, not for someone who asked for less motion, and never
  // again once the customer touches them; the dots show which one and take you to one
  var promos = document.querySelector(".promos:not(.promos--1)");
  var prow = promos && promos.querySelector(".promos__row");
  if (prow) (function () {
    var cards = [].slice.call(prow.querySelectorAll(".promo"));
    var dots = [].slice.call(promos.querySelectorAll(".promos__dot"));
    if (cards.length < 2) return;
    var still = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    var seen = true, stopped = still, cur = 0, wait = 0, timer = 0;
    var rtl = getComputedStyle(prow).direction === "rtl";
    function scrolls() { return prow.scrollWidth > prow.clientWidth + 2; }
    function pad() { return parseFloat(getComputedStyle(prow).getPropertyValue("scroll-padding-inline-start")) || 16; }
    function nearest() {
      var r = prow.getBoundingClientRect(), edge = rtl ? r.right - pad() : r.left + pad(), best = 0, gap = Infinity;
      cards.forEach(function (c, i) {
        var b = c.getBoundingClientRect(), d = Math.abs((rtl ? b.right : b.left) - edge);
        if (d < gap) { gap = d; best = i; }
      });
      return best;
    }
    function mark(i) {
      cur = i;
      dots.forEach(function (d, n) {
        d.classList.toggle("is-on", n === i);
        if (n === i) d.setAttribute("aria-current", "true"); else d.removeAttribute("aria-current");
        var bar = d.firstElementChild;
        if (n === i && bar) { bar.style.animation = "none"; void bar.offsetWidth; bar.style.animation = ""; }
      });
    }
    function go(i) {
      var r = prow.getBoundingClientRect(), b = cards[i].getBoundingClientRect();
      var delta = rtl ? b.right - (r.right - pad()) : b.left - (r.left + pad());
      prow.scrollBy({ left: delta, behavior: still ? "auto" : "smooth" });
      mark(i);
    }
    function stop() {
      if (stopped) return;
      stopped = true;
      clearInterval(timer);
      promos.classList.remove("is-auto");
    }
    promos.classList.add("is-live");
    if (!stopped) {
      promos.classList.add("is-auto");
      timer = setInterval(function () {
        if (stopped || !seen || document.hidden || !scrolls()) return;
        go((nearest() + 1) % cards.length);
      }, 4000);
    }
    prow.addEventListener("scroll", function () {
      clearTimeout(wait);
      wait = setTimeout(function () { var n = nearest(); if (n !== cur) mark(n); }, 90);
    }, { passive: true });
    ["pointerdown", "touchstart", "wheel", "keydown"].forEach(function (t) {
      prow.addEventListener(t, stop, { passive: true });
    });
    dots.forEach(function (d, n) { d.addEventListener("click", function () { stop(); go(n); }); });
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (es) { seen = es[0].isIntersecting; }, { threshold: 0.5 }).observe(prow);
    }
  })();

  // the footer's waves move only while it is on screen
  var sf = document.querySelector(".sf");
  if (sf && "IntersectionObserver" in window) {
    sf.classList.add("sf--idle");
    new IntersectionObserver(function (es) { sf.classList.toggle("sf--idle", !es[0].isIntersecting); }).observe(sf);
  }

  // the footer's groups: one menu open at a time, upward when there is no room under it,
  // closed by a tap outside or Escape, arrows move through its links
  var dds = [].slice.call(document.querySelectorAll(".sf__dd"));
  if (dds.length) {
    var here = location.pathname.replace(/\/+$/, "") || "/";
    var bar = document.querySelector(".tabbar");
    var place = function (d) {
      var r = d.getBoundingClientRect(), need = d.querySelectorAll(".sf__menu a").length * 46 + 28;
      var floor = bar && bar.getClientRects().length ? bar.getBoundingClientRect().top : window.innerHeight;  // above the phone's tab bar
      d.classList.toggle("sf__dd--up", floor - r.bottom < need && r.top > need);
    };
    dds.forEach(function (d) {
      d.querySelectorAll(".sf__menu a").forEach(function (a) {
        if (a.getAttribute("href") === here) a.setAttribute("aria-current", "page");
      });
      d.querySelector("summary").addEventListener("click", function () { if (!d.open) place(d); });
      d.addEventListener("toggle", function () {
        if (d.open) dds.forEach(function (o) { if (o !== d) o.open = false; });
      });
      d.addEventListener("keydown", function (e) {
        if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
        var items = [].slice.call(d.querySelectorAll(".sf__menu a"));
        if (!items.length) return;
        e.preventDefault();
        if (!d.open) { place(d); d.open = true; }
        var i = items.indexOf(document.activeElement);
        i = e.key === "ArrowDown" ? (i + 1) % items.length : (i <= 0 ? items.length - 1 : i - 1);
        items[i].focus();
      });
    });
    document.addEventListener("click", function (e) {
      dds.forEach(function (d) { if (d.open && !d.contains(e.target)) d.open = false; });
    });
    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      dds.forEach(function (d) {
        if (!d.open) return;
        d.open = false;
        d.querySelector("summary").focus();
      });
    });
  }

  // game page: pick a package, fill the ID, buy or add to the cart
  var buy = document.querySelector("[data-buy]");
  if (buy) {
    var err = buy.querySelector("[data-error]"), fieldsBox = buy.querySelector("[data-fields-box]");
    var qtyBox = buy.querySelector("[data-qty]"), priceEl = document.querySelector("[data-price]");
    var selTime = document.querySelector("[data-sel-time]");  // how long this pack takes, when it is known
    var selName = document.querySelector("[data-sel-name]"), card = buy.querySelector("[data-buy-card]"), go = "buy", timer;
    var shape = function (p) { return p.dataset.fields + "|" + p.dataset.delivery; };
    var qtyStep = buy.querySelector("[data-qty-step]");
    var fit = function (p) {  // the wording and the card for this pack's kind (a top-up, a code, a service)
      document.querySelectorAll("[data-show-for]").forEach(function (el) {
        el.hidden = el.dataset.showFor !== p.dataset.delivery || (!!el.dataset.ifSlow && el.dataset.ifSlow !== (p.dataset.slow || "0"));
      });
      qtyBox.hidden = p.dataset.kind === "one";
      if (qtyStep) qtyStep.hidden = qtyBox.hidden;  // the owner put the quantity in a step of its own
      card.classList.toggle("is-bare", !fieldsBox.children.length && (qtyBox.hidden || !card.contains(qtyBox)));
    };
    var picked = function () { return buy.querySelector("input[name=pid]:checked"); };
    var drawFields = function (p) {
      var labels = JSON.parse(p.dataset.fields || "[]"), old = [];
      fieldsBox.querySelectorAll("input").forEach(function (i) { old.push(i.value); });
      var html = "";
      labels.forEach(function (l, i) {
        // the provider's player ID (and the ID field of a product delivered inside the game); the owner's fields keep their own words
        var pid = (i === 0 && p.dataset.delivery === "id") || String(i) === p.dataset.idat;
        html += '<label class="field"><span>' + esc(l) + '</span><input name="f' + i + '" required autocomplete="off"' +
          (pid ? ID_ATTRS : ' maxlength="120" dir="auto"') + ' placeholder="' + esc(pid ? "مثال: 5123456789" : l) + '" value="' + esc(pid ? digits(old[i] || "") : old[i] || "") + '"></label>' +
          (i === 0 && p.dataset.delivery === "id" && buy.dataset.names === "1" ? ncheck(ID_OK.test(digits(old[i] || "")) && !ncResting) : "");
      });
      fieldsBox.innerHTML = html;
      var kind = p.dataset.kind;
      if (kind === "range") {
        qtyBox.innerHTML = '<div class="field"><span id="qty-l"><span class="qty-word">الكمية </span><small>(من ' + p.dataset.min + " إلى " + p.dataset.max + ')</small></span>' +
          '<div class="stepper"><button type="button" data-step="1" aria-label="زيادة">' + PLUS + '</button>' +
          '<input name="qty" type="number" inputmode="numeric" aria-labelledby="qty-l" min="' + p.dataset.min + '" max="' + p.dataset.max +
          '" value="' + p.dataset.min + '"><button type="button" data-step="-1" aria-label="نقص">' + MINUS + "</button></div></div>";
      } else if (kind === "choices") {
        var opts = JSON.parse(p.dataset.choices || "[]").map(function (n) { return '<option value="' + n + '">' + n + "</option>"; }).join("");
        qtyBox.innerHTML = '<label class="field"><span>الكمية</span><select name="qty">' + opts + "</select></label>";
      } else {
        qtyBox.innerHTML = '<input type="hidden" name="qty" value="1">';
      }
      var q = buy.elements.qty;
      if (q && q.type !== "hidden") { q.addEventListener("input", reprice); q.addEventListener("change", reprice); q.addEventListener("input", ends); }
      ends();
    };
    // the stepper's buttons stop at the limits
    var ends = function () {
      var q = buy.elements.qty;
      if (!q || q.type !== "number") return;
      var n = parseInt(q.value, 10) || 0;
      qtyBox.querySelectorAll("[data-step]").forEach(function (b) {
        b.disabled = +b.dataset.step > 0 ? n >= +q.max : n <= +q.min;
      });
    };
    buy.addEventListener("click", function (e) {
      var b = e.target.closest("[data-step]");
      if (!b) return;
      var q = buy.elements.qty, n = (parseInt(q.value, 10) || +q.min) + +b.dataset.step;
      q.value = Math.max(+q.min, Math.min(+q.max, n));
      q.dispatchEvent(new Event("input", { bubbles: true }));
    });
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
        var probe = { pid: it.pid, qty: it.qty, values: it.values.map(function () { return "1000000"; }) };
        api("/api/quote", { items: [probe], names: false }).then(function (d) {
          if (d.lines && d.lines[0] && priceEl) priceEl.textContent = d.lines[0].total_text;
        });
      }, 350);
    }
    var select = function (p) {
      if (!p) return;
      priceEl.textContent = p.dataset.priceText;
      selName.textContent = p.dataset.name;
      if (selTime) { selTime.hidden = !p.dataset.time; selTime.lastElementChild.textContent = p.dataset.time; }
      if (shape(p) !== fieldsBox.dataset.current || p.dataset.kind !== "one" || qtyBox.dataset.kind !== "one") {
        drawFields(p); fieldsBox.dataset.current = shape(p); qtyBox.dataset.kind = p.dataset.kind;
      }
      fit(p);
      if (history.replaceState) history.replaceState(null, "", "/i/" + p.value);
    };
    buy.addEventListener("change", function (e) { if (e.target.name === "pid") { err.textContent = ""; select(e.target); } });
    buy.addEventListener("click", function (e) { var b = e.target.closest("button[name=go]"); if (b) go = b.value; });
    // the provider's games ask for the ID in a sheet (three quarters of a phone) after the
    // pack is picked: «اشحن الآن» opens it; «متابعة للدفع» goes to pay, «أكمل التسوق» puts
    // the pack and its ID in the cart, shuts the sheet and leaves the visitor to pick more
    var isheet = buy.querySelector("[data-isheet]"), isGo, isOpener = null, isTimer;
    var fail = function (msg) {  // the message by the field, or a toast when the sheet is shut
      err.textContent = msg;
      if (isheet && isheet.hidden) toast(msg);
    };
    var BOLT = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 3v7h6l-8 11v-7H5l8-11"/></svg>';
    var BAG = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6.33 8h11.34a2 2 0 0 1 1.98 2.3l-1.26 8.16A3 3 0 0 1 15.43 21H8.57a3 3 0 0 1-2.96-2.54L4.35 10.3A2 2 0 0 1 6.33 8z"/><path d="M9 11V6a3 3 0 0 1 6 0v5"/></svg>';
    var closeI = function () {
      if (!isheet || isheet.hidden) return;
      isheet.classList.remove("is-open");
      document.documentElement.classList.remove("no-scroll");
      clearTimeout(isTimer);
      isTimer = setTimeout(function () { isheet.hidden = true; }, 260);
      if (isOpener) isOpener.focus();
    };
    var openI = function (btn) {
      var p = picked();
      if (!p) { toast("اختر الباقة أول"); return; }
      var holder = p.closest(".gcard, .pack"), pic = isheet.querySelector("[data-isheet-pic]");
      var img = holder && holder.querySelector(".gcard__img"), num = holder && holder.querySelector(".gcard__num");
      pic.innerHTML = img ? '<img src="' + esc(img.getAttribute("src")) + '" alt="">' : "<b>" + esc(num ? num.textContent : "") + "</b>";
      isheet.querySelector("[data-isheet-name]").textContent = p.dataset.name;
      isheet.querySelector("[data-isheet-price]").textContent = priceEl.textContent;
      err.textContent = ""; clearTimeout(isTimer); isOpener = btn;
      isheet.hidden = false;
      document.documentElement.classList.add("no-scroll");
      requestAnimationFrame(function () { requestAnimationFrame(function () { isheet.classList.add("is-open"); }); });
      var f = fieldsBox.querySelector("input");
      (f || isheet.querySelector(".sheet__panel")).focus({ preventScroll: true });  // the keyboard comes up for the ID
    };
    if (isheet) {
      isGo = isheet.querySelector("[data-isheet-go]");
      buy.querySelector(".buybar").addEventListener("click", function (e) {
        var b = e.target.closest("button[name=go]");
        if (!b) return;
        e.preventDefault(); openI(b);
      });
      // shutting it (the ×, the dim area, Escape) drops what was typed: the next pack starts empty
      var cancelI = function () { clearForm(); err.textContent = ""; closeI(); };
      isheet.addEventListener("click", function (e) { if (e.target.closest("[data-isheet-close]")) cancelI(); });
      document.addEventListener("keydown", function (e) {
        if (isheet.hidden) return;
        if (e.key === "Escape") { cancelI(); return; }
        if (e.key !== "Tab") return;  // keep the keyboard inside the sheet while it is open
        var f = [].slice.call(isheet.querySelectorAll("button, input, select")).filter(function (x) { return !x.disabled && x.offsetParent; });
        var first = f[0], last = f[f.length - 1], at = document.activeElement;
        if (e.shiftKey && (at === first || at === isheet.querySelector(".sheet__panel"))) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && at === last) { e.preventDefault(); first.focus(); }
      });
    }
    // «تحقق من الاسم» under the provider's player ID (shop.check_player): signed-in customers; the
    // answer stays under the button until the ID changes; the button rests 5 seconds after a press
    var NC_ICON = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="M21 21l-6-6"/></svg>';
    var NC_OK = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l5 5L20 7"/></svg>';
    var ncResting = false;
    function ncheck(on) {
      return '<div class="ncheck" data-ncheck><button type="button" class="btn btn--sm ncheck__go" data-ncheck-go' + (on ? "" : " disabled") + ">" +
        NC_ICON + 'تحقق من الاسم</button><p class="ncheck__out" data-ncheck-out aria-live="polite"></p></div>';
    }
    var ncButton = function () {
      var go = fieldsBox.querySelector("[data-ncheck-go]"), f = fieldsBox.querySelector("[data-id]");
      if (go) go.disabled = ncResting || !(f && ID_OK.test(digits(f.value)));
    };
    var ncReset = function () {
      var out = fieldsBox.querySelector("[data-ncheck-out]");
      if (out) { out.innerHTML = ""; out.className = "ncheck__out"; delete out.dataset.state; delete out.dataset.sure; }
      ncButton();
    };
    var ncShow = function (d) {
      var out = fieldsBox.querySelector("[data-ncheck-out]");
      if (!out) return;
      var st = d.state || (d._status === 401 ? "login" : "down"), cls = "warn", html;
      if (st === "found") { cls = "ok"; html = NC_OK + 'اسم اللاعب: <bdi>' + esc(d.name || "") + "</bdi>"; }
      else if (st === "unknown") { cls = "bad"; html = "ما لقينا لاعب بهذا الآيدي، تأكد منه"; }
      else if (st === "limit") {
        html = d.why === "wrong" ? "وقف التحقق لحسابك لأن آيديات كثيرة طلعت بدون لاعب. جرّب بعد " + d.wait + " دقيقة"
                                 : "وصلت حد التحقق (" + (d.per_hour || 10) + " مرات بالساعة). جرّب بعد " + d.wait + " دقيقة";
      }
      else if (st === "login") { html = 'سجّل دخول عشان تتحقق من الاسم <a href="/login?next=' + encodeURIComponent(location.pathname) + '">دخول</a>'; }
      else if (st === "bad") { html = "ادخل الايدي بشكل صحيح"; }
      else { html = "التحقق مو متاح الحين، تقدر تكمل"; }
      if ((st === "found" || st === "unknown") && typeof d.left === "number" && d.left <= 3) html += "<small>باقي لك " + d.left + " تحقق هالساعة</small>";
      out.className = "ncheck__out " + cls; out.innerHTML = html; out.dataset.state = st;
    };
    buy.addEventListener("input", function (e) { if (e.target.hasAttribute && e.target.hasAttribute("data-id")) ncReset(); });
    buy.addEventListener("click", function (e) {
      var go = e.target.closest("[data-ncheck-go]");
      if (!go) return;
      e.preventDefault();
      var f = fieldsBox.querySelector("[data-id]"), p = picked();
      if (!f || !p || !ID_OK.test(f.value)) return;
      if (buy.dataset.in !== "1") { ncShow({ state: "login" }); return; }
      var v = f.value, out = fieldsBox.querySelector("[data-ncheck-out]");
      ncResting = true; go.disabled = true;
      setTimeout(function () { ncResting = false; ncButton(); }, 5000);
      out.className = "ncheck__out"; out.textContent = "جاري التحقق…"; out.dataset.state = "wait";
      api("/api/name", { pid: +p.value, id: v }).then(function (d) { if (f.isConnected && f.value === v) ncShow(d); });
    });
    buy.addEventListener("submit", function (e) {
      e.preventDefault(); err.textContent = "";
      var it = item();
      if (!it.pid) { fail("اختر الباقة أول"); return; }
      for (var i = 0; i < it.values.length; i++) {
        var p0 = picked(), isPid = (i === 0 && p0.dataset.delivery === "id") || String(i) === p0.dataset.idat;
        if (!it.values[i]) {
          var label = JSON.parse(p0.dataset.fields || "[]")[i] || "";
          fail(isPid ? "اكتب ايدي اللاعب" : "عبّ خانة «" + label + "»");
          buy.elements["f" + i].focus(); return;
        }
        if (isPid && !ID_OK.test(it.values[i])) { fail("ادخل الايدي بشكل صحيح"); buy.elements["f" + i].focus(); return; }
      }
      var nout = fieldsBox.querySelector("[data-ncheck-out]");
      if (nout && nout.dataset.state === "unknown" && !nout.dataset.sure) {  // asked once, then it goes on
        nout.dataset.sure = "1"; fail("ما لقينا لاعب بهذا الآيدي. لو متأكد منه اضغط مرة ثانية"); return;
      }
      var q = buy.elements.qty;
      if (q.type === "number" && (it.qty < +q.min || it.qty > +q.max)) { fail("الكمية من " + q.min + " إلى " + q.max + "."); return; }
      var c = load();
      if (c.length >= 10) { fail("السلة ممتلئة (10 منتجات)"); return; }
      var chosen = picked();
      if (chosen && chosen.dataset.stock !== undefined) {  // codes left of this product
        var have = c.reduce(function (n, x) { return n + (x.pid === it.pid ? x.qty : 0); }, 0);
        if (have + it.qty > +chosen.dataset.stock) {
          fail(+chosen.dataset.stock > have ? "الكمية المتوفرة " + chosen.dataset.stock + " فقط"
                                            : "أضفت كل الكمية المتوفرة (" + chosen.dataset.stock + ")"); return;
        }
      }
      c.push(it); save(c);
      try { sessionStorage.removeItem(CHECKOUT); } catch (e2) {}
      if (go === "buy") location.href = "/cart"; else { clearForm(); closeI(); toast("انضاف للسلة ✓"); }
    });
    // once a pack is in the cart, the next one starts empty: it may be for someone else (switching
    // packs before that keeps what was typed)
    var clearForm = function () {
      fieldsBox.querySelectorAll("input").forEach(function (i) { i.value = ""; });
      buy.querySelectorAll("[data-use-id]").forEach(function (x) { x.setAttribute("aria-pressed", "false"); });
      ncReset();
      var q = buy.elements.qty;
      if (q && q.type === "number" && q.value !== q.min) { q.value = q.min; q.dispatchEvent(new Event("input", { bubbles: true })); }
      else if (q && q.tagName === "SELECT" && q.selectedIndex) { q.selectedIndex = 0; q.dispatchEvent(new Event("change", { bubbles: true })); }
    };
    var first = picked();
    if (first) { fieldsBox.dataset.current = shape(first); qtyBox.dataset.kind = first.dataset.kind; if (first.dataset.kind !== "one") drawFields(first); fit(first); }
  }

  // a pack's details (the eye): a sheet from the bottom; "pick this pack" picks it and closes
  var sheet = document.querySelector("[data-sheet]");
  if (sheet) {
    var sheetBody = sheet.querySelector("[data-sheet-body]"), opener = null, sheetPid = "", sheetTimer;
    var closeSheet = function () {
      if (sheet.hidden) return;
      sheet.classList.remove("is-open");
      document.documentElement.classList.remove("no-scroll");
      clearTimeout(sheetTimer);
      sheetTimer = setTimeout(function () { sheet.hidden = true; sheetBody.innerHTML = ""; }, 260);
      if (opener) opener.focus();
    };
    var openSheet = function (btn) {
      var t = document.querySelector('template[data-sheet-for="' + btn.dataset.sheetOpen + '"]');
      if (!t) return;
      clearTimeout(sheetTimer);
      opener = btn; sheetPid = btn.dataset.sheetOpen;
      sheetBody.innerHTML = ""; sheetBody.appendChild(t.content.cloneNode(true)); sheetBody.scrollTop = 0;
      sheet.hidden = false;
      document.documentElement.classList.add("no-scroll");
      requestAnimationFrame(function () { requestAnimationFrame(function () { sheet.classList.add("is-open"); }); });
      sheet.querySelector(".sheet__panel").focus();  // the reader hears the pack's name; Tab goes on from here
    };
    document.addEventListener("click", function (e) {
      var open = e.target.closest("[data-sheet-open]");
      if (open) { e.preventDefault(); openSheet(open); return; }
      if (e.target.closest("[data-sheet-close]")) closeSheet();
    });
    sheet.querySelector("[data-sheet-pick]").addEventListener("click", function () {
      var r = document.querySelector('input[name=pid][value="' + sheetPid + '"]');
      if (r && !r.checked) { r.checked = true; r.dispatchEvent(new Event("change", { bubbles: true })); }
      closeSheet();
    });
    document.addEventListener("keydown", function (e) {
      if (sheet.hidden) return;
      if (e.key === "Escape") { closeSheet(); return; }
      if (e.key !== "Tab") return;  // keep the keyboard inside the sheet while it is open
      var f = sheet.querySelectorAll("button, a[href]"), first = f[0], last = f[f.length - 1];
      var at = document.activeElement;
      if (e.shiftKey && (at === first || at === sheet.querySelector(".sheet__panel"))) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && at === last) { e.preventDefault(); first.focus(); }
    });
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

    var SVG = function (d) { return '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + d + "</svg>"; };
    var I = {
      chev: SVG('<path d="M9 6l6 6-6 6"/>'), edit: SVG('<path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="M13.5 6.5l4 4"/>'),
      trash: SVG('<path d="M4 7h16M10 11v6M14 11v6M5 7l1 12a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/>'),
      box: SVG('<path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/>')
    };
    var lines = {}, folded = {};
    var pic = function (l) {  // the pack's picture, else the game's, else the number in its name
      if (l && l.image) return '<img src="' + esc(l.image) + '" alt="" loading="lazy">';
      var m = l && /\d[\d,.]*/.exec(l.name);
      return m ? "<b>" + esc(m[0]) + "</b>" : I.box;
    };
    var draw = function (c, d) {
      var errs = {}, groups = [], byGame = {};
      lines = {};
      (d.errors || []).forEach(function (e) { errs[e.index] = e.message; });
      (d.lines || []).forEach(function (l) { lines[l.index] = l; });
      c.forEach(function (it, i) {  // one card per game, in the order they were added
        var g = lines[i] ? lines[i].game : "";
        if (!(g in byGame)) { byGame[g] = groups.length; groups.push({ game: g, items: [] }); }
        groups[byGame[g]].items.push(i);
      });
      var html = '<div class="cgroups">';
      groups.forEach(function (g) {
        html += '<section class="cgroup">' + (g.game ? '<h2 class="cgroup__t" dir="auto">' + esc(g.game) + "</h2>" : "");
        g.items.forEach(function (i) {
          var l = lines[i], it = c[i], open = !folded[i];
          html += '<article class="citem' + (errs[i] ? " citem--bad" : "") + '">' +
            '<div class="citem__top"><span class="citem__pic">' + pic(l) + '</span><b class="citem__name" dir="auto">' + esc(l ? l.name : "منتج") + "</b>" +
            '<button type="button" class="citem__fold" data-fold="' + i + '" aria-expanded="' + open + '" aria-controls="cd' + i + '" aria-label="التفاصيل">' + I.chev + "</button></div>" +
            '<div class="citem__row"><b class="citem__price">' + (l ? esc(l.total_text) : "") + "</b>";
          if (l && l.qty_kind === "range") {
            html += '<span class="cstep" role="group" aria-label="الكمية"><button type="button" data-cqty="' + i + '" data-d="1" aria-label="زيادة"' + (it.qty >= l.qty_max ? " disabled" : "") + ">" + PLUS + "</button>" +
              '<output aria-live="polite">' + it.qty + '</output><button type="button" data-cqty="' + i + '" data-d="-1" aria-label="نقص"' + (it.qty <= l.qty_min ? " disabled" : "") + ">" + MINUS + "</button></span>";
          } else {
            html += '<span class="citem__one"><span><small>الكمية</small>' + (it.qty || 1) + "</span></span>";
          }
          html += '</div><div class="citem__more" id="cd' + i + '"' + (open ? "" : " hidden") + ">";
          if (l) {
            l.values.forEach(function (v, j) { html += "<small>" + esc(l.labels[j] || "") + ': <b dir="ltr">' + esc(v) + "</b></small>"; });
            if (l.player_name) html += '<small class="ok">اسم اللاعب: <span dir="auto">' + esc(l.player_name) + "</span></small>";
          }
          if (errs[i]) html += '<small class="bad">' + esc(errs[i]) + "</small>";
          html += '<div class="citem__acts">' + ((l ? l.labels.length : it.values.length) ? '<button type="button" data-edit="' + i + '">' + I.edit + "تعديل</button>" : "") +
            '<button type="button" class="del" data-remove="' + i + '">' + I.trash + "حذف</button></div></div></article>";
        });
        html += "</section>";
      });
      body.innerHTML = html + "</div>";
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
      errC.textContent = hasErr ? "عدّل أو احذف المنتجات المعلّمة بالأحمر" : "";
    };
    var asked = 0, qtyTimer;
    var render = function (quiet) {
      var c = load(), n = ++asked;
      if (!c.length) {
        body.innerHTML = cartEl.querySelector("[data-empty]").innerHTML;
        box.hidden = true; return;
      }
      if (!quiet) body.innerHTML = '<div class="skeleton"></div>';
      api("/api/quote", { items: c, names: true }).then(function (d) {
        if (n !== asked) return;  // a newer change is on its way
        if (d.error) { body.innerHTML = '<p class="form-error">' + esc(d.error) + "</p>"; box.hidden = true; return; }
        quote = d; draw(c, d);
      });
    };
    var changed = function () { try { sessionStorage.removeItem(CHECKOUT); } catch (e2) {} };
    body.addEventListener("click", function (e) {
      var b = e.target.closest("[data-remove]");
      if (b) {
        var c = load(); c.splice(+b.dataset.remove, 1); save(c); folded = {};
        changed(); render(); return;
      }
      var f = e.target.closest("[data-fold]");
      if (f) {
        var i = +f.dataset.fold, more = document.getElementById("cd" + i);
        folded[i] = !folded[i]; more.hidden = folded[i]; f.setAttribute("aria-expanded", String(!folded[i])); return;
      }
      var q = e.target.closest("[data-cqty]");
      if (q) {  // the number changes at once, the price follows when the taps stop
        var k = +q.dataset.cqty, c2 = load(), l = lines[k];
        if (!c2[k] || !l) return;
        var n = Math.max(l.qty_min, Math.min(l.qty_max, (c2[k].qty || 1) + +q.dataset.d));
        c2[k].qty = n; save(c2); changed();
        var step = q.parentNode;
        step.querySelector("output").textContent = n;
        step.querySelector('[data-d="1"]').disabled = n >= l.qty_max;
        step.querySelector('[data-d="-1"]').disabled = n <= l.qty_min;
        payBtn.disabled = true;
        clearTimeout(qtyTimer); qtyTimer = setTimeout(function () { render(true); }, 450);
        return;
      }
      var ed = e.target.closest("[data-edit]");
      if (ed) openE(+ed.dataset.edit, ed);
    });

    // change a line's ID (or the owner's fields) in a sheet like the game page's
    var es = cartEl.querySelector("[data-esheet]"), esForm = es.querySelector("[data-esheet-form]");
    var esFields = es.querySelector("[data-esheet-fields]"), esErr = es.querySelector("[data-esheet-error]");
    var esAt = -1, esOpener = null, esTimer;
    var closeE = function () {
      if (es.hidden) return;
      es.classList.remove("is-open");
      document.documentElement.classList.remove("no-scroll");
      clearTimeout(esTimer); esTimer = setTimeout(function () { es.hidden = true; }, 260);
      if (esOpener && document.body.contains(esOpener)) esOpener.focus();
    };
    var openE = function (i, btn) {
      var l = lines[i], it = load()[i];
      if (!it) return;
      var labels = l ? l.labels : it.values.map(function (v, j) { return "خانة " + (j + 1); });
      var isId = l && l.delivery === "id", html = "";
      labels.forEach(function (lab, j) {
        var num = j === 0 && isId;
        html += '<label class="field"><span>' + esc(lab) + '</span><input name="v' + j + '" required autocomplete="off"' +
          (num ? ID_ATTRS : ' maxlength="120" dir="auto"') + ' placeholder="' + esc(num ? "مثال: 5123456789" : lab) + '" value="' + esc(num ? digits(it.values[j] || "") : it.values[j] || "") + '"></label>';
      });
      esFields.innerHTML = html;
      es.querySelector("[data-esheet-warn]").hidden = !isId;
      es.querySelector("[data-esheet-pic]").innerHTML = pic(l);
      es.querySelector("[data-esheet-name]").textContent = l ? l.name : "منتج";
      es.querySelector("[data-esheet-game]").textContent = l ? l.game : "";
      esErr.textContent = ""; esAt = i; esOpener = btn; clearTimeout(esTimer);
      es.hidden = false;
      document.documentElement.classList.add("no-scroll");
      requestAnimationFrame(function () { requestAnimationFrame(function () { es.classList.add("is-open"); }); });
      var f = esFields.querySelector("input");
      if (f) f.focus({ preventScroll: true });
    };
    es.addEventListener("click", function (e) { if (e.target.closest("[data-esheet-close]")) closeE(); });
    esForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var c = load(), it = c[esAt], vals = [];
      if (!it) { closeE(); return; }
      var inputs = esFields.querySelectorAll("input");
      for (var j = 0; j < inputs.length; j++) {
        var v = inputs[j].value.trim();
        if (!v) { esErr.textContent = "عبّ خانة «" + inputs[j].previousElementSibling.textContent + "»"; inputs[j].focus(); return; }
        if (inputs[j].hasAttribute("data-id") && !ID_OK.test(v)) { esErr.textContent = "ادخل الايدي بشكل صحيح"; inputs[j].focus(); return; }
        vals.push(v);
      }
      it.values = vals; save(c); changed();
      closeE(); render(true); toast("انحفظ ✓");
    });
    document.addEventListener("keydown", function (e) {
      if (es.hidden) return;
      if (e.key === "Escape") { closeE(); return; }
      if (e.key !== "Tab") return;
      var f = [].slice.call(es.querySelectorAll("button, input")), first = f[0], last = f[f.length - 1], at = document.activeElement;
      if (e.shiftKey && (at === first || at === esForm)) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && at === last) { e.preventDefault(); first.focus(); }
    });
    payBtn.addEventListener("click", function () {
      errC.textContent = "";
      var m = box.querySelector("input[name=method]:checked");
      if (!m) { errC.textContent = "اختر طريقة الدفع"; return; }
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
        if (d.state === "price_changed") { quote = d.quote; draw(load(), d.quote); errC.textContent = d.message || "راجع السلة"; return; }
        if (d._status === 401) { location.href = "/login?next=/cart"; return; }
        errC.textContent = d.error || "صار خطأ، حاول مرة ثانية";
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
      if (!/^[0-9٠-٩]{5,15}$/.test(tg)) { target.textContent = "اكتب رقم الآيدي أرقام فقط"; return; }
      btn.disabled = true; btn.classList.add("busy");
      api("/api/login/start", { telegram_id: tg }).then(function (d) {
        btn.disabled = false; btn.classList.remove("busy");
        if (d.ok) { f1.hidden = true; f2.hidden = false; f2.elements.code.focus(); toast("إذا الآيدي مسجّل عندنا يوصلك كود في البوت"); }
        else target.textContent = d.error || "تعذّر الإرسال";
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
      if (!/^[0-9٠-٩]{6}$/.test(code)) { er.textContent = "الكود 6 أرقام"; return; }
      b.disabled = true; b.classList.add("busy");
      api("/api/login/verify", { telegram_id: tg, code: code }).then(function (d) {
        b.disabled = false; b.classList.remove("busy");
        if (!d.ok) { er.textContent = d.error || "تعذّر الدخول"; return; }
        var n = auth.dataset.next || "/";
        // this site's paths only: no //x, no /\x, and no spaces, tabs or newlines (a browser drops them: "/<tab>/x" is //x)
        location.href = /^\/(?![\/\\])[!-~]*$/.test(n) && n.indexOf("\\") < 0 ? n : "/";
      });
    });
  }

  // sign out
  // 🔄 transfers: a preset amount fills the field; the confirm button sends it once
  document.querySelectorAll("[data-fill]").forEach(function (b) {
    b.addEventListener("click", function () {
      var f = b.form && b.form.elements[b.getAttribute("data-fill")];
      if (f) { f.value = b.getAttribute("data-value"); f.focus(); }
    });
  });
  var xf = document.querySelector("[data-transfer]");
  if (xf) xf.addEventListener("click", function () {
    var err = document.querySelector("[data-error]");
    xf.disabled = true; xf.classList.add("busy"); if (err) err.textContent = "";
    api("/api/transfer", { to: xf.getAttribute("data-to"), amount: xf.getAttribute("data-amount"),
                           tid: xf.getAttribute("data-tid") }).then(function (d) {
      if (d._status === 401) { location.href = "/login?next=/transfer"; return; }
      if (d.error) { xf.disabled = false; xf.classList.remove("busy"); if (err) err.textContent = d.error; return; }
      location.href = d.url;
    });
  });

  // 🎮 saved IDs: a tap puts one in the ID field; add, rename, default and delete on «آيدياتي المحفوظة»
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-use-id]");
    if (!b) return;
    var box = b.closest("[data-buy-card]") || document, f = box.querySelector("[data-id]");
    if (!f) return;
    f.value = b.getAttribute("data-use-id");
    f.dispatchEvent(new Event("input", { bubbles: true }));
    box.querySelectorAll("[data-use-id]").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
  });
  var sadd = document.querySelector("[data-sid-add]");
  if (sadd) sadd.addEventListener("submit", function (e) {
    e.preventDefault();
    var err = sadd.querySelector("[data-error]"), v = sadd.elements.value.value;
    if (!ID_OK.test(v)) { err.textContent = "ادخل الايدي بشكل صحيح"; sadd.elements.value.focus(); return; }
    var btn = sadd.querySelector("[type=submit]"); btn.classList.add("busy"); err.textContent = "";
    api("/api/ids", { op: "add", game: sadd.elements.game.value, label: sadd.elements.label.value, value: v }).then(function (d) {
      btn.classList.remove("busy");
      if (d._status === 401) { location.href = "/login?next=/ids"; return; }
      if (d.error) { err.textContent = d.error; return; }
      location.reload();
    });
  });
  document.querySelectorAll("[data-sid-op]").forEach(function (b) {
    b.addEventListener("click", function () {
      var li = b.closest("[data-sid]"), op = b.getAttribute("data-sid-op"), err = li.querySelector("[data-error]");
      if (op === "del" && !b.hasAttribute("data-armed")) { b.setAttribute("data-armed", ""); b.lastChild.textContent = "اضغط مرة ثانية للحذف"; return; }
      b.classList.add("busy"); err.textContent = "";
      api("/api/ids", { op: op, k: li.getAttribute("data-sid"), label: (li.querySelector("[name=label]") || {}).value || "" }).then(function (d) {
        b.classList.remove("busy");
        if (d.error) { err.textContent = d.error; return; }
        location.reload();
      });
    });
  });

  // 🛡️ sign out of one device, the others, or all of them
  document.querySelectorAll("[data-signout]").forEach(function (b) {
    b.addEventListener("click", function () {
      var which = b.getAttribute("data-signout"), err = document.querySelector("[data-error]");
      if (which === "all" && !b.hasAttribute("data-armed")) { b.setAttribute("data-armed", ""); b.lastChild.textContent = "اضغط مرة ثانية، وتطلع من هذا الجهاز بعد"; return; }
      b.classList.add("busy"); if (err) err.textContent = "";
      api("/api/sessions", { which: which, id: b.getAttribute("data-id") || "" }).then(function (d) {
        b.classList.remove("busy");
        if (d._status === 401) { location.href = "/"; return; }
        if (d.error) { if (err) err.textContent = d.error; return; }
        if (d.url) { location.href = d.url; return; }
        location.reload();
      });
    });
  });
  // hide the balance on this device: blurred until tapped
  var HIDE = "trs_hide_balance", hidden = false;
  try { hidden = localStorage.getItem(HIDE) === "1"; } catch (e) {}
  var setHidden = function (on) {
    hidden = on;
    document.documentElement.classList.toggle("hide-bal", on);
    document.querySelectorAll("[data-hide-bal]").forEach(function (x) {
      x.setAttribute("aria-pressed", String(on)); x.setAttribute("aria-label", on ? "إظهار الرصيد" : "إخفاء الرصيد");
    });
    document.querySelectorAll("[data-hide-bal-switch]").forEach(function (x) { x.checked = on; });
    try { localStorage.setItem(HIDE, on ? "1" : "0"); } catch (e) {}
  };
  setHidden(hidden);
  document.querySelectorAll("[data-hide-bal]").forEach(function (x) { x.addEventListener("click", function () { setHidden(!hidden); }); });
  document.querySelectorAll("[data-hide-bal-switch]").forEach(function (x) { x.addEventListener("change", function () { setHidden(x.checked); }); });
  document.addEventListener("click", function (e) {
    var b = hidden && e.target.closest && e.target.closest(".bal");
    if (b) { e.preventDefault(); b.classList.toggle("bal--peek"); }
  });

  document.querySelectorAll("[data-logout]").forEach(function (lo) {  // the account page's and the side menu's
    lo.addEventListener("click", function () { api("/api/logout", {}).then(function () { location.href = "/"; }); });
  });

  // the phone's side menu (☰): from the right; ×, the dim area, Escape or a swipe right close it
  var dw = document.querySelector("[data-drawer]"), dwOpen = document.querySelector("[data-drawer-open]");
  if (dw && dwOpen) {
    var dwPanel = dw.querySelector(".drawer__panel"), dwTimer = 0, dwX = null;
    var openD = function () {
      clearTimeout(dwTimer); dw.hidden = false; document.body.classList.add("dw-lock");
      dwOpen.setAttribute("aria-expanded", "true");
      requestAnimationFrame(function () { requestAnimationFrame(function () { dw.classList.add("is-open"); dwPanel.focus(); }); });
    };
    var closeD = function (quiet) {
      dw.classList.remove("is-open"); document.body.classList.remove("dw-lock");
      dwOpen.setAttribute("aria-expanded", "false");
      dwTimer = setTimeout(function () { dw.hidden = true; }, 280);
      if (!quiet) dwOpen.focus();
    };
    dwOpen.addEventListener("click", openD);
    dw.addEventListener("click", function (e) { if (e.target.closest("[data-drawer-close]")) closeD(); });
    document.addEventListener("keydown", function (e) {
      if (dw.hidden) return;
      if (e.key === "Escape") { closeD(); return; }
      if (e.key !== "Tab") return;
      var f = dwPanel.querySelectorAll("a[href],button:not([disabled])");
      if (!f.length) return;
      if (e.shiftKey && (document.activeElement === f[0] || document.activeElement === dwPanel)) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    });
    dwPanel.addEventListener("touchstart", function (e) { dwX = e.touches[0].clientX; }, { passive: true });
    dwPanel.addEventListener("touchend", function (e) {
      if (dwX !== null && e.changedTouches[0].clientX - dwX > 70) closeD(true);
      dwX = null;
    }, { passive: true });
    window.addEventListener("pageshow", function () { if (!dw.hidden) { closeD(true); dw.hidden = true; } });  // back to a page left open
  }

  // «شحن أكواد UC»: ID + code → the name to confirm → sent → the stamped result. The code is
  // grouped in fours as it is typed; a code on its way is followed until it ends, here and in «شحناتي»
  var rdForm = document.querySelector("[data-redeem]");
  if (rdForm) {
    var rdPid = rdForm.querySelector("[data-rd-pid]"), rdCode = rdForm.querySelector("[data-rd-code]"),
      rdGo = rdForm.querySelector("[data-rd-go]"), rdErr = rdForm.querySelector("[data-error]"),
      rdCount = rdForm.querySelector("[data-rd-count]"), rdConfirm = document.querySelector("[data-rd-confirm]"),
      rdWait = document.querySelector("[data-rd-wait]"), rdResult = document.querySelector("[data-rd-result]"),
      rdList = document.querySelector("[data-rd-list]"), rdBusy = false, rdChecked = "";
    // the code as the customer wrote it, without spaces, dashes and invisible marks (as spark.py's NOT_CODE)
    var rdRaw = function () { return rdCode.value.replace(/[\s\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\-_.\u2010-\u2015]/g, ""); };
    var rdOk = function (c) { return /^[A-Za-z0-9]{18}$/.test(c); };
    var rdId = function () {
      return rdPid.value.replace(/[\u0660-\u0669\u06F0-\u06F9]/g, function (d) { return String(d.charCodeAt(0) & 15); })
        .replace(/[^0-9]/g, "").slice(0, 20);
    };
    var rdMask = function (c) { return c.slice(0, 4) + "••••••••••" + c.slice(-4); };
    var rdShow = function (which) {
      rdForm.hidden = which !== "form"; rdConfirm.hidden = which !== "confirm";
      rdWait.hidden = which !== "wait"; rdResult.hidden = which !== "result";
      var el = { form: rdForm, confirm: rdConfirm, wait: rdWait, result: rdResult }[which];
      if (el && which !== "form" && el.getBoundingClientRect().top < 70) el.scrollIntoView({ block: "start" });
    };
    var rdRefresh = function () {
      var c = rdRaw();
      rdCount.textContent = c.length + " / 18"; rdCount.classList.toggle("is-full", rdOk(c));
      rdCount.classList.toggle("is-over", c.length > 18);
      rdGo.disabled = !(rdId().length >= 5 && rdOk(c)) || rdPid.disabled;
    };
    rdPid.addEventListener("input", function () {
      var v = rdId(); if (rdPid.value !== v) rdPid.value = v;
      rdErr.textContent = ""; rdRefresh();
    });
    rdCode.addEventListener("input", function () {  // what was typed stays as it is
      rdErr.textContent = /[^A-Za-z0-9]/.test(rdRaw()) ? "الكود حروف إنجليزية وأرقام بس" : "";
      rdRefresh();
    });
    rdForm.addEventListener("submit", function (e) {
      e.preventDefault();
      if (rdBusy || rdGo.disabled) return;
      var pid = rdId();
      rdBusy = true; rdGo.classList.add("busy");
      api("/api/redeem/name", { player_id: pid }).then(function (d) {
        rdBusy = false; rdGo.classList.remove("busy");
        if (d.login) { location.href = "/login?next=/redeem"; return; }
        var why = {
          bad: "اكتب آيدي اللاعب صحيح", not_found: "ما لقينا حساب بهذا الآيدي. تأكد منه",
          banned: "هذا الحساب مقيّد وما يقدر يستقبل UC", off: "الخدمة متوقفة الحين",
          limit: "تحققت من أسماء كثير. جرّب بعد " + (d.wait || 1) + " دقيقة"
        }[d.state];
        if (d.error || why) { rdErr.textContent = d.error || why; return; }
        rdChecked = pid;
        rdConfirm.querySelector("[data-rd-cname]").textContent = d.name || "";
        rdConfirm.querySelector("[data-rd-cid]").textContent = pid;
        rdConfirm.querySelector("[data-rd-cwarn]").hidden = d.state === "found";
        rdConfirm.querySelector("[data-rd-cmask]").textContent = rdMask(rdRaw());
        rdConfirm.querySelector("[data-rd-cerror]").textContent = "";
        // the fee and the wallet after it; a wallet too short for it can't confirm
        var feeBox = rdConfirm.querySelector("[data-rd-cfee]"), shortBox = rdConfirm.querySelector("[data-rd-cshort]"),
          topup = rdConfirm.querySelector("[data-rd-topup]"), yes = rdConfirm.querySelector("[data-rd-yes]");
        rdConfirm.querySelector("[data-rd-cfeev]").textContent = d.fee || "";
        rdConfirm.querySelector("[data-rd-cfeev2]").textContent = d.fee || "";
        rdConfirm.querySelector("[data-rd-cafter]").textContent = d.after || "";
        feeBox.hidden = !d.fee || !!d.short; shortBox.hidden = !d.short; topup.hidden = !d.short;
        rdConfirm.querySelector("[data-rd-cfree]").hidden = !d.owner;
        yes.disabled = !!d.short;
        rdShow("confirm");
        (d.short ? topup : yes).focus();
      });
    });
    var rdBal = function (d) {  // the wallet in the header and the side menu, after the fee (or its return)
      if (!d.balance) return;
      document.querySelectorAll(".pill .bal, .dw-who__t small .num").forEach(function (x) { x.textContent = d.balance; });
    };
    var rdRow = function (d) {
      rdBal(d);
      if (!rdList || !d.row) return;
      var empty = rdList.querySelector("[data-rd-empty]"); if (empty) empty.remove();
      var old = rdList.querySelector('[data-rd-row][data-id="' + d.id + '"]');
      var box = document.createElement("ul"); box.innerHTML = d.row;
      var row = box.firstElementChild; if (!row) return;
      if (old) old.replaceWith(row); else rdList.insertBefore(row, rdList.firstChild);
    };
    var rdEnd = function (d) {
      rdResult.className = "rd-tk rd-tk--result " + (d.tone || "");
      rdResult.innerHTML = d.card;
      rdShow("result");
      if (d.state === "done") fxConfetti(rdResult);  // the code went through
      var first = rdResult.querySelector("a,button"); if (first) first.focus({ preventScroll: true });
    };
    // one code at a time is watched on screen; the server waits up to 20s for each look
    var rdFollow = function (id, onScreen, tries) {
      var t0 = Date.now();
      api("/api/redeem/state", { id: id }).then(function (d) {
        if (d.error && d._status !== 429 && d._status) { if (onScreen) { rdShow("form"); rdErr.textContent = d.error; } return; }
        if (d.row) rdRow(d);
        if (d.state && d.state !== "wait") { if (onScreen) rdEnd(d); return; }
        if (tries > 40) { if (onScreen) { rdShow("form"); toast("النتيجة تطلع في «شحناتي»"); } return; }
        // a look that waited on Spark goes again at once; one that came straight back (a try again later) slows down
        setTimeout(function () { rdFollow(id, onScreen, tries + 1); }, d.error ? 6000 : (Date.now() - t0 > 5000 ? 300 : 4000));
      });
    };
    rdConfirm.querySelector("[data-rd-yes]").addEventListener("click", function () {
      var btn = this, err = rdConfirm.querySelector("[data-rd-cerror]");
      if (rdBusy) return;
      if (rdChecked !== rdId()) { rdShow("form"); return; }
      rdBusy = true; btn.classList.add("busy"); err.textContent = "";
      api("/api/redeem/start", { player_id: rdChecked, code: rdRaw() }).then(function (d) {
        rdBusy = false; btn.classList.remove("busy");
        if (d.login) { location.href = "/login?next=/redeem"; return; }
        if (d.error) {
          err.textContent = d.error;
          if (d.topup) { rdConfirm.querySelector("[data-rd-topup]").hidden = false; btn.disabled = true; }
          return;
        }
        rdRow(d);
        if (d.state !== "wait") { rdEnd(d); return; }
        rdWait.querySelector("[data-rd-wname]").textContent = rdConfirm.querySelector("[data-rd-cname]").textContent;
        rdWait.querySelector("[data-rd-wid]").textContent = rdChecked;
        var cut = rdWait.querySelector(".rd-tk__cut--run"); cut.innerHTML = "<i></i>";  // the line starts again
        rdShow("wait");
        rdFollow(d.id, true, 0);
      });
    });
    document.addEventListener("click", function (e) {
      var t = e.target.closest && e.target.closest("[data-rd-edit],[data-rd-again]");
      if (!t) return;
      if (t.hasAttribute("data-rd-again")) { rdCode.value = ""; }
      rdErr.textContent = ""; rdRefresh(); rdShow("form");
      (t.hasAttribute("data-rd-again") ? rdCode : rdPid).focus();
    });
    // codes still on their way when the page opened
    var waiting = [].slice.call(document.querySelectorAll('[data-rd-row][data-state="wait"]'));
    (function next(i) { if (i < waiting.length && i < 3) { rdFollow(waiting[i].getAttribute("data-id"), false, 30); setTimeout(function () { next(i + 1); }, 400); } })(0);
    rdRefresh();
  }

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
        else w.querySelector("[data-wait-text]").textContent = "التنفيذ أخذ وقت أطول من العادة. تابع طلباتك هنا أو في البوت";
      });
    };
    poll();
  }
  // Confetti (as Magic UI's, drawn here without a library): a short burst of copper and gold from
  // an element when something lands (a UC code redeemed). Not with reduced motion.
  function fxConfetti(from) {
    if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    var c = document.createElement("canvas"), x = c.getContext && c.getContext("2d");
    if (!x || !window.requestAnimationFrame) return;
    var k = Math.min(window.devicePixelRatio || 1, 2), W = innerWidth, H = innerHeight;
    c.width = W * k; c.height = H * k; c.className = "confetti"; c.setAttribute("aria-hidden", "true");
    document.body.appendChild(c); x.scale(k, k);
    var r = from && from.getBoundingClientRect ? from.getBoundingClientRect() : null;
    var ox = r ? r.left + r.width / 2 : W / 2, oy = r ? Math.max(40, Math.min(H - 40, r.top + 60)) : H / 3;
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
  }

  // حاسبة معركة الشعبية: the result as you type, from the tables the page carries (battle.py)
  var vs = document.querySelector("[data-battle]");
  if (vs) {
    var vsT = JSON.parse(vs.getAttribute("data-tiers") || "{}"), vsM = JSON.parse(vs.getAttribute("data-modes") || "{}");
    var vsForm = vs.querySelector("[data-vs]"), vsA = vs.querySelector("[data-vs-a]"), vsB = vs.querySelector("[data-vs-b]");
    var vsQ = function (n) { return vs.querySelector("[data-vs-" + n + "]"); };
    var vsDigits = function (v) {
      return String(v || "").replace(/[\u0660-\u0669]/g, function (d) { return d.charCodeAt(0) - 1632; })
        .replace(/[\u06F0-\u06F9]/g, function (d) { return d.charCodeAt(0) - 1776; })
        .replace(/[^0-9]/g, "").replace(/^0+(?=[0-9])/, "").slice(0, 12);
    };
    var vsGroup = function (d) { return d.replace(/\B(?=(\d{3})+(?!\d))/g, ","); };
    var vsPts = function (n, rows) {
      for (var i = 0; i < rows.length; i++) if (rows[i][0] <= n && (rows[i][1] === null || n <= rows[i][1])) return rows[i][2];
      return 0;
    };
    var vsShow = function (x) { return x % 1 === 0 ? String(x) : x.toFixed(1); };
    var vsDraw = function () {
      var m = (vsForm.querySelector("input[name=m]:checked") || {}).value || "i", L = vsM[m] || vsM.i;
      vsQ("me-side").textContent = L.meSide; vsQ("opp-side").textContent = L.oppSide;
      vsQ("me-ask").textContent = L.me; vsQ("opp-ask").textContent = L.opp;
      vs.querySelectorAll("[data-vs-res-label]").forEach(function (el) { el.textContent = L.res; });
      vs.querySelectorAll("[data-vs-table]").forEach(function (t) { t.hidden = (t.getAttribute("data-vs-table") === "t") !== (m === "t"); });
      var a = vsDigits(vsA.value), b = vsDigits(vsB.value);
      if (vsA.value !== vsGroup(a)) vsA.value = vsGroup(a);
      if (vsB.value !== vsGroup(b)) vsB.value = vsGroup(b);
      var me = vs.querySelector(".vs-side--me"), op = vs.querySelector(".vs-side--opp"), verdict = vsQ("verdict"), share = vsQ("share");
      vs.querySelectorAll(".vs-table tr.is-hit").forEach(function (r) { r.classList.remove("is-hit"); });
      if (!a || !b) {
        ["me-pts", "opp-pts", "me-res", "opp-res"].forEach(function (n) { vsQ(n).textContent = "—"; });
        me.className = "vs-side vs-side--me"; op.className = "vs-side vs-side--opp";
        verdict.hidden = true; share.hidden = true;
        if (history.replaceState) history.replaceState(null, "", "/battle" + (m !== "i" ? "?m=" + m : ""));
        return;
      }
      var my = +a, opp = +b, rows = vsT[m] || vsT.i, mp = vsPts(my, rows), oq = vsPts(opp, rows), win = my > opp;
      var mr = win ? mp + oq / 2 : mp / 2, orr = win ? oq / 2 : oq + mp / 2;
      vsQ("me-pts").textContent = mp; vsQ("opp-pts").textContent = oq;
      vsQ("me-res").textContent = vsShow(mr); vsQ("opp-res").textContent = vsShow(orr);
      me.className = "vs-side vs-side--me " + (win ? "is-win" : "is-lose");
      op.className = "vs-side vs-side--opp " + (win ? "is-lose" : "is-win");
      verdict.hidden = false; verdict.className = "vs-verdict " + (win ? "is-win" : "is-lose");
      vsQ("word").textContent = win ? "فوز" : "خسارة"; vsQ("note").textContent = win ? L.win : L.lose;
      var ic = verdict.querySelector(".vs-verdict__ic");
      if (ic) ic.innerHTML = win ? '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>'
        : '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>';
      var table = vs.querySelector('[data-vs-table="' + (m === "t" ? "t" : "i") + '"]');
      if (table) rows.forEach(function (r, i) { if (r[2] === mp && table.tBodies[0].rows[i]) table.tBodies[0].rows[i].classList.add("is-hit"); });
      var link = "/battle?m=" + m + "&a=" + a + "&b=" + b;
      share.hidden = false; share.setAttribute("data-copy", location.origin + link);
      if (history.replaceState) history.replaceState(null, "", link);
    };
    vs.classList.add("is-live");
    vsForm.addEventListener("input", vsDraw);
    vsForm.addEventListener("change", vsDraw);
    vsForm.addEventListener("submit", function (e) { e.preventDefault(); vsDraw(); });
    vsDraw();
  }

  // Magic Card (Magic UI, ported): the copper ring and light follow a mouse over a card
  if (window.matchMedia && matchMedia("(hover: hover) and (pointer: fine)").matches) {
    document.addEventListener("pointermove", function (e) {
      var c = e.target && e.target.closest ? e.target.closest(".fx-card, .tile, .tk, .gcard, .pack") : null;
      if (!c) return;
      var r = c.getBoundingClientRect();
      c.style.setProperty("--mx", Math.round(e.clientX - r.left) + "px");
      c.style.setProperty("--my", Math.round(e.clientY - r.top) + "px");
    }, { passive: true });
  }

  // Number Ticker (Magic UI, ported): the home page's balance counts up to itself the first time it shows
  var tickers = document.querySelectorAll("[data-ticker]");
  var still = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (tickers.length && !still && "IntersectionObserver" in window && window.requestAnimationFrame) {
    var tick = new IntersectionObserver(function (list) {
      list.forEach(function (en) {
        if (!en.isIntersecting) return;
        tick.unobserve(en.target);
        // the text that holds the number (the element may wrap it, e.g. in a <bdi>): only it changes
        var walk = document.createTreeWalker(en.target, NodeFilter.SHOW_TEXT), el = null, m = null, text = "";
        while (walk.nextNode()) {
          m = walk.currentNode.nodeValue.match(/[0-9][0-9,]*(?:\.([0-9]+))?/);
          if (m) { el = walk.currentNode; text = el.nodeValue; break; }
        }
        if (!el) return;
        var to = parseFloat(m[0].replace(/,/g, "")), dec = m[1] ? m[1].length : 0, t0 = null;
        if (!(to > 0)) return;
        var fmt = { minimumFractionDigits: dec, maximumFractionDigits: dec, useGrouping: m[0].indexOf(",") > -1 };
        var step = function (t) {
          if (t0 === null) t0 = t;
          var k = Math.min(1, (t - t0) / 900);
          el.nodeValue = k < 1 ? text.replace(m[0], (to * (1 - Math.pow(1 - k, 3))).toLocaleString("en-US", fmt)) : text;
          if (k < 1) requestAnimationFrame(step);
        };
        requestAnimationFrame(step);
      });
    }, { threshold: 0.6 });
    tickers.forEach(function (el) { tick.observe(el); });
  }
})();
"""


# «كذا يوصلك الشحن» in 3D: served as /s/phone3d.js, loaded only by the pages that show it
PHONE3D_JS = r"""/* «كذا يوصلك الشحن» on the PUBG page: a 3D phone that plays the store's own screens while
   the visitor scrolls past the section. WebGL2, no libraries. The section's data-cfg holds the
   game, its packs and prices and the four steps. On a game of the owner's products that he sends
   by hand inside PUBG (cfg.flow "friend", «كذا يوصلك طلبك») there are five: the store's three, with
   the very fields and quantity the customer fills in, the order waiting for him, then the phone
   turns sideways into the game and plays his own screenshots (cfg.shots): the player found by ID,
   the friend request, the squad in the mode, the item sent; then back in the store, complete. With a mouse the phone can be dragged round;
   on touch screens it only plays. Without WebGL2 or with reduced motion this file does nothing
   and the section stays a plain list of the four steps. */
(function () {
"use strict";
const sec = document.querySelector("[data-h3d]");
if (!sec || sec.hasAttribute("data-on")) return;
if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) return;
// spinning the phone is for a mouse; on a touch screen the finger always scrolls the page
const canSpin = matchMedia("(hover: hover) and (pointer: fine)").matches;
let cfg;
try { cfg = JSON.parse(sec.getAttribute("data-cfg") || ""); } catch (e) { return; }
if (!cfg || !cfg.packs || !cfg.packs.length) return;
const view = sec.querySelector("[data-h3d-view]"), story = sec.querySelector("[data-h3d-story]"), stage = sec.querySelector(".h3d__stage");
const cv = document.createElement("canvas");
const gl = cv.getContext("webgl2", {antialias: true, alpha: false, powerPreference: "high-performance"});
if (!gl || !view || !story || !stage) return;
sec.setAttribute("data-on", "");
cv.setAttribute("aria-hidden", "true");
view.innerHTML = '<div class="h3d__labs" aria-hidden="true"></div>' +
  '<div class="h3d__grab" tabindex="0" role="img" aria-label="الجوال: اسحبه لتلفه، أو استخدم الأسهم"></div>' +
  '<span class="h3d__hint"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-3-6.7"/><path d="M21 4v5h-5"/></svg>اسحب الجوال ولفّه</span>' +
  '<small class="h3d__ex">مثال للتوضيح</small>';
view.insertBefore(cv, view.firstChild);
const GIFT = cfg.flow === "friend", MODE = String(cfg.mode || ""), SAY = {pick: "", sent: "", done: "", ...(cfg.say || {})};
const steps = cfg.steps, short = cfg.short, ID = GIFT ? "51297504332" : "5123456789";  /* a gift: the ID in the screenshots */
/* ============ a small WebGL2 engine ============ */
/* ============ a small WebGL2 engine: meshes, metal light, glow, fog ============ */
const clamp=(v,a=0,b=1)=>Math.min(b,Math.max(a,v)),seg=(p,a,b)=>clamp((p-a)/(b-a)),lerp=(a,b,t)=>a+(b-a)*t;
const eo=t=>1-(1-t)**3,eio=t=>t<.5?4*t**3:1-(-2*t+2)**3/2,back=t=>1+2.2*(t-1)**3+1.2*(t-1)**2;
const S=GIFT?[0,.12,.25,.5,.75,1]:[0,.16,.34,.8,1],LAST=S.length-2;
const stepOf=p=>{const i=S.findIndex((s,j)=>p<S[j+1]);return i<0?LAST:Math.min(LAST,i)};
/* a gift's first three steps are the store's three, in less of the scroll, then its paid screen stays under
   the game; at the end the store's last screen, the order complete: its share of the store's timeline */
const ST=p=>!GIFT?p:p<.12?p/.12*.16:p<.25?.16+(p-.12)/.13*.18:p<.5?.34+(p-.25)/.25*.45:p<.92?.79:Math.min(1,.8+(p-.92)/.055*.2);
const turns=p=>[.25,.5,.74].reduce((a,b)=>a+eio(seg(p,b-.07,b+.03)),0);
const lin=h=>{const n=parseInt(h.slice(1),16);return [((n>>16)&255)/255,((n>>8)&255)/255,(n&255)/255].map(c=>c**2.2)};
/* math */
const M4={
 id:()=>new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]),
 mul(a,b){const o=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++){let s=0;for(let k=0;k<4;k++)s+=a[k*4+r]*b[c*4+k];o[c*4+r]=s}return o},
 persp(f,asp,n,fa){const t=1/Math.tan(f/2),o=new Float32Array(16);o[0]=t/asp;o[5]=t;o[10]=(fa+n)/(n-fa);o[11]=-1;o[14]=2*fa*n/(n-fa);return o},
 look(e,c,u=[0,1,0]){let z=norm(sub(e,c)),x=norm(cross(u,z)),y=cross(z,x);return new Float32Array([x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,e),-dot(y,e),-dot(z,e),1])},
 trs(p,r,s){const [cx,cy,cz]=r.map(Math.cos),[sx,sy,sz]=r.map(Math.sin);
  /* R = Ry * Rx * Rz */
  const m00=cy*cz+sy*sx*sz,m01=-cy*sz+sy*sx*cz,m02=sy*cx,m10=cx*sz,m11=cx*cz,m12=-sx,m20=-sy*cz+cy*sx*sz,m21=sy*sz+cy*sx*cz,m22=cy*cx;
  return new Float32Array([m00*s[0],m10*s[0],m20*s[0],0,m01*s[1],m11*s[1],m21*s[1],0,m02*s[2],m12*s[2],m22*s[2],0,p[0],p[1],p[2],1])}
};
function sub(a,b){return [a[0]-b[0],a[1]-b[1],a[2]-b[2]]}function dot(a,b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]}
function cross(a,b){return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]}function norm(a){const l=Math.hypot(...a)||1;return [a[0]/l,a[1]/l,a[2]/l]}
/* shaders */
const VS=`#version 300 es
layout(location=0) in vec3 aP;layout(location=1) in vec3 aN;layout(location=2) in vec2 aU;uniform mat4 uPV,uM;out vec3 vP;out vec3 vN;out vec2 vU;
void main(){vec4 w=uM*vec4(aP,1.);vP=w.xyz;vN=mat3(uM)*aN;vU=aU;gl_Position=uPV*w;}`;
const FS=`#version 300 es
precision highp float;in vec3 vP;in vec3 vN;in vec2 vU;
uniform vec3 uCam,uCol,uEmit,uBg,uPL[4],uPC[4];uniform float uMet,uRgh,uA,uTexGlow,uFog,uFlat,uUnlit,uFade;uniform int uTex,uNP;uniform sampler2D uS;out vec4 o;
vec3 env(vec3 r){vec3 c=mix(vec3(.012,.009,.007),vec3(.16,.105,.07),smoothstep(-.4,.7,r.y));
 c+=vec3(2.2,1.6,1.1)*smoothstep(.93,.99,dot(r,normalize(vec3(-.55,.6,.55))));
 c+=vec3(1.3,.7,.35)*smoothstep(.9,.985,dot(r,normalize(vec3(.85,.25,-.1))));
 c+=vec3(.5,.32,.2)*smoothstep(.8,1.,dot(r,normalize(vec3(.1,-.2,1.))));return c;}
vec3 lit(vec3 n,vec3 v,vec3 L,vec3 C,vec3 dc,vec3 f0,float rg){vec3 h=normalize(L+v);float nl=max(dot(n,L),0.),e=2./(rg*rg)-2.;
 float sp=pow(max(dot(n,h),0.),e)*(e+8.)/25.;vec3 F=f0+(1.-f0)*pow(1.-max(dot(h,v),0.),5.);return (dc*nl+F*sp*nl)*C;}
void main(){vec4 tx=uTex==1?texture(uS,vU):vec4(0.);
 if(uUnlit>.5){o=vec4(mix(uCol,tx.rgb,tx.a),(uTex==1?tx.a:1.)*uA);return;}
 tx.rgb=pow(tx.rgb,vec3(2.2));vec3 base=mix(uCol,tx.rgb,tx.a);
 vec3 n=normalize(vN);if(uFlat>.5)n=normalize(cross(dFdx(vP),dFdy(vP)));vec3 v=normalize(uCam-vP);if(dot(n,v)<0.)n=-n;
 float rg=clamp(uRgh,.06,1.);vec3 f0=mix(vec3(.04),base,uMet),dc=base*(1.-uMet);
 vec3 c=dc*mix(vec3(.035,.028,.024),vec3(.2,.15,.11),n.y*.5+.5);
 c+=lit(n,v,normalize(vec3(-.5,.8,.6)),vec3(2.4,2.,1.6),dc,f0,rg);
 c+=lit(n,v,normalize(vec3(.9,.2,-.6)),vec3(1.4,.75,.4),dc,f0,rg);
 for(int i=0;i<4;i++){if(i>=uNP)break;vec3 L=uPL[i]-vP;float d=length(L);c+=lit(n,v,L/d,uPC[i]/(1.+d*d*.25),dc,f0,rg);}
 vec3 Fv=f0+(1.-f0)*pow(1.-max(dot(n,v),0.),5.);c+=env(reflect(-v,n))*Fv*(1.-rg*.75);
 c+=uEmit+tx.rgb*tx.a*uTexGlow;
 c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);c=pow(clamp(c,0.,1.),vec3(1./2.2));
 float f=1.-exp(-length(uCam-vP)*uFog);float a=uA;if(uFade>0.)a*=1.-smoothstep(uFade*.35,uFade,length(vP.xz));o=vec4(mix(c,uBg,f),a);}`;
const SVS=`#version 300 es
layout(location=0) in vec2 aC;layout(location=1) in vec4 aI;layout(location=2) in vec4 aK;uniform mat4 uPV;uniform vec3 uR,uUp;out vec2 vC;out vec4 vK;
void main(){vC=aC;vK=aK;vec3 p=aI.xyz+(uR*aC.x+uUp*aC.y)*aI.w;gl_Position=uPV*vec4(p,1.);}`;
const SFS=`#version 300 es
precision highp float;in vec2 vC;in vec4 vK;out vec4 o;void main(){float d=length(vC);float a=pow(clamp(1.-d,0.,1.),2.2)*vK.a;o=vec4(vK.rgb*a,1.);}`;
function prog(vs,fs){const p=gl.createProgram();for(const [t,s] of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){const sh=gl.createShader(t);gl.shaderSource(sh,s);gl.compileShader(sh);if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw gl.getShaderInfoLog(sh);gl.attachShader(p,sh)}gl.linkProgram(p);
 const u={};const n=gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);for(let i=0;i<n;i++){const a=gl.getActiveUniform(p,i);u[a.name.replace("[0]","")]=gl.getUniformLocation(p,a.name)}return {p,u}}
/* geometry: interleaved position, normal, uv */
function mesh(v,ix){const vao=gl.createVertexArray();gl.bindVertexArray(vao);const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(v),gl.STATIC_DRAW);
 for(const [i,n,o] of [[0,3,0],[1,3,12],[2,2,24]]){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,n,gl.FLOAT,false,32,o)}
 const e=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,e);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint32Array(ix),gl.STATIC_DRAW);gl.bindVertexArray(null);return {vao,n:ix.length,bufs:[b,e]}}
const G={
 cyl(r,h,s=64,cap=1,r2=r){const v=[],ix=[];for(let i=0;i<=s;i++){const a=i/s*Math.PI*2,c=Math.cos(a),sn=Math.sin(a);v.push(c*r2,-h/2,sn*r2,c,0,sn,i/s,0,c*r,h/2,sn*r,c,0,sn,i/s,1)}
  for(let i=0;i<s;i++){const a=i*2;ix.push(a,a+1,a+2,a+1,a+3,a+2)}const side=mesh(v,ix);if(!cap)return {side};
  const capm=(y,dir)=>{const v=[0,y,0,0,dir,0,.5,.5],ix=[];for(let i=0;i<=s;i++){const a=i/s*Math.PI*2,x=Math.cos(a)*(y>0?r:r2),z=Math.sin(a)*(y>0?r:r2);v.push(x,y,z,0,dir,0,.5+(dir>0?x:-x)/(2*(y>0?r:r2)),.5-z/(2*(y>0?r:r2)))}
   for(let i=1;i<=s;i++)dir>0?ix.push(0,i+1,i):ix.push(0,i,i+1);return mesh(v,ix)};
  return {side,top:capm(h/2,1),bot:capm(-h/2,-1)}},
 torus(R,r,a=64,b=20){const v=[],ix=[];for(let i=0;i<=a;i++){const u=i/a*Math.PI*2;for(let j=0;j<=b;j++){const w=j/b*Math.PI*2,cx=Math.cos(u),sx=Math.sin(u),cw=Math.cos(w),sw=Math.sin(w);
  v.push((R+r*cw)*cx,(R+r*cw)*sx,r*sw,cw*cx,cw*sx,sw,i/a,j/b)}}for(let i=0;i<a;i++)for(let j=0;j<b;j++){const p=i*(b+1)+j,q=p+b+1;ix.push(p,q,p+1,q,q+1,p+1)}return mesh(v,ix)},
 sphere(r,s=32){const v=[],ix=[];for(let i=0;i<=s;i++){const t=i/s*Math.PI;for(let j=0;j<=s*2;j++){const f=j/(s*2)*Math.PI*2,x=Math.sin(t)*Math.cos(f),y=Math.cos(t),z=Math.sin(t)*Math.sin(f);v.push(x*r,y*r,z*r,x,y,z,j/(s*2),1-i/s)}}
  for(let i=0;i<s;i++)for(let j=0;j<s*2;j++){const p=i*(s*2+1)+j,q=p+s*2+1;ix.push(p,p+1,q,q,p+1,q+1)}return mesh(v,ix)},
 ico(r,detail=0){const t=(1+Math.sqrt(5))/2;let V=[[-1,t,0],[1,t,0],[-1,-t,0],[1,-t,0],[0,-1,t],[0,1,t],[0,-1,-t],[0,1,-t],[t,0,-1],[t,0,1],[-t,0,-1],[-t,0,1]].map(norm);
  let F=[[0,11,5],[0,5,1],[0,1,7],[0,7,10],[0,10,11],[1,5,9],[5,11,4],[11,10,2],[10,7,6],[7,1,8],[3,9,4],[3,4,2],[3,2,6],[3,6,8],[3,8,9],[4,9,5],[2,4,11],[6,2,10],[8,6,7],[9,8,1]];
  const v=[],ix=[];F.forEach(f=>{const [a,b,c]=f.map(i=>V[i]),n=norm(cross(sub(b,a),sub(c,a)));[a,b,c].forEach((p,k)=>{v.push(p[0]*r,p[1]*r,p[2]*r,...n,k/2,k%2)});const o=ix.length;ix.push(o,o+1,o+2)});return mesh(v,ix)},
 /* a flat shape pushed into a slab: front and back faces carry the shape's uv */
 extrude(pts,d){const v=[],ix=[],n=pts.length;let mnx=1e9,mny=1e9,mxx=-1e9,mxy=-1e9;pts.forEach(([x,y])=>{mnx=Math.min(mnx,x);mny=Math.min(mny,y);mxx=Math.max(mxx,x);mxy=Math.max(mxy,y)});
  const U=x=>(x-mnx)/(mxx-mnx),Vv=y=>(y-mny)/(mxy-mny),tri=ear(pts);
  pts.forEach(([x,y])=>v.push(x,y,d/2,0,0,1,U(x),Vv(y)));tri.forEach(t=>ix.push(...t));
  pts.forEach(([x,y])=>v.push(x,y,-d/2,0,0,-1,1-U(x),Vv(y)));tri.forEach(([a,b,c])=>ix.push(c+n,b+n,a+n));
  const base=2*n;for(let i=0;i<n;i++){const a=pts[i],b=pts[(i+1)%n],pa=pts[(i-1+n)%n],nb=pts[(i+2)%n];
   const en=(p,q)=>norm([q[1]-p[1],-(q[0]-p[0]),0]),na=norm(en(pa,a).map((x,k)=>x+en(a,b)[k])),nbb=norm(en(a,b).map((x,k)=>x+en(b,nb)[k]));
   const k=base+i*4,q=.002;v.push(a[0],a[1],d/2,...na,q,q,a[0],a[1],-d/2,...na,q,q,b[0],b[1],d/2,...nbb,q,q,b[0],b[1],-d/2,...nbb,q,q);ix.push(k,k+1,k+2,k+2,k+1,k+3)}
  return mesh(v,ix)},
 quad(w,h){return mesh([-w/2,-h/2,0,0,0,1,0,0,w/2,-h/2,0,0,0,1,1,0,w/2,h/2,0,0,0,1,1,1,-w/2,h/2,0,0,0,1,0,1],[0,1,2,0,2,3])}
};
function ear(P){const idx=P.map((_,i)=>i),out=[];let area=0;for(let i=0;i<P.length;i++){const a=P[i],b=P[(i+1)%P.length];area+=a[0]*b[1]-b[0]*a[1]}if(area<0)idx.reverse();
 const inT=(p,a,b,c)=>{const s=(x,y,z)=>(x[0]-z[0])*(y[1]-z[1])-(y[0]-z[0])*(x[1]-z[1]);const d1=s(p,a,b),d2=s(p,b,c),d3=s(p,c,a);return !((d1<0||d2<0||d3<0)&&(d1>0||d2>0||d3>0))};
 let guard=0;while(idx.length>3&&guard++<5000){let cut=false;for(let i=0;i<idx.length;i++){const i0=idx[(i-1+idx.length)%idx.length],i1=idx[i],i2=idx[(i+1)%idx.length],a=P[i0],b=P[i1],c=P[i2];
  if((b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])<=1e-9)continue;let ok=true;for(const j of idx){if(j===i0||j===i1||j===i2)continue;if(inT(P[j],a,b,c)){ok=false;break}}
  if(ok){out.push([i0,i1,i2]);idx.splice(i,1);cut=true;break}}if(!cut)break}if(idx.length===3)out.push(idx);return out}
function rrect(w,h,r,s=10,notch=0){const pts=[],cs=[[w/2-r,h/2-r,0],[-w/2+r,h/2-r,Math.PI/2],[-w/2+r,-h/2+r,Math.PI],[w/2-r,-h/2+r,Math.PI*1.5]];
 cs.forEach(([cx,cy,a0],k)=>{for(let i=0;i<=s;i++){const a=a0+i/s*Math.PI/2;pts.push([cx+Math.cos(a)*r,cy+Math.sin(a)*r])}
  if(notch&&(k===1||k===3)){const x=k===1?-w/2:w/2,dir=k===1?1:-1;for(let i=0;i<=14;i++){const a=Math.PI/2-i/14*Math.PI;pts.push([x+dir*Math.cos(a)*notch*1,dir*Math.sin(a)*notch])}}});return pts}
/* canvas pictures for faces, screens and words */
function tex(w,h,draw,mip=true){const c=document.createElement("canvas");c.width=w;c.height=h;const t=gl.createTexture();const o={c,t,draw,ctx:c.getContext("2d"),
 up(){const x=this.ctx;if(x.reset)x.reset();else{x.setTransform(1,0,0,1,0,0);x.globalAlpha=1;x.setLineDash([])}x.clearRect(0,0,w,h);try{this.draw(x,w,h)}catch(e){console.error(e);if(x.reset)x.reset()}gl.bindTexture(gl.TEXTURE_2D,t);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,c);if(mip)gl.generateMipmap(gl.TEXTURE_2D);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,mip?gl.LINEAR_MIPMAP_LINEAR:gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
  const an=gl.getExtension("EXT_texture_filter_anisotropic");if(an)gl.texParameterf(gl.TEXTURE_2D,an.TEXTURE_MAX_ANISOTROPY_EXT,8);return this}};return o.up()}
const F='"IBM Plex Sans Arabic",system-ui,sans-serif';
function words(ctx,txt,x,y,size,col,wt=700,al="center"){ctx.font=`${wt} ${size}px ${F}`;ctx.fillStyle=col;ctx.textAlign=al;ctx.textBaseline="middle";ctx.direction=/[\u0600-\u06FF]/.test(txt)?"rtl":"ltr";ctx.fillText(txt,x,y)}
function tick(c,x,y,r,col,lw){c.strokeStyle=col;c.lineWidth=lw;c.lineCap="round";c.lineJoin="round";c.beginPath();c.moveTo(x-r,y);c.lineTo(x-r*.35,y+r*.6);c.lineTo(x+r,y-r*.65);c.stroke()}
function rnd(ctx,x,y,w,h,r){ctx.beginPath();ctx.roundRect(x,y,w,h,r)}
/* scene graph */
class N{constructor(m,mat,o={}){this.m=m;this.mat=mat;this.p=o.p||[0,0,0];this.r=o.r||[0,0,0];this.s=o.s||[1,1,1];this.k=[];this.vis=true;
  if(m&&!m.vao&&m.side){this.m=null;this.add(...[m.side,m.top,m.bot].filter(Boolean).map(g=>{const c=new N(g,mat);c._part=1;return c}))}}
 add(...c){this.k.push(...c);return this}
 set mat(v){this._m=v;this.k&&this.k.forEach(c=>{if(c._part)c.mat=v})}get mat(){return this._m}}
const mat=(hex,met=1,rgh=.35,o={})=>({col:lin(hex),met,rgh,emit:o.emit||[0,0,0],a:o.a??1,tex:o.tex||null,glow:o.glow||0,flat:o.flat||0,unlit:o.unlit||0,fade:o.fade||0,add:o.add||0});
const P=prog(VS,FS),SP=prog(SFS.length?SVS:SVS,SFS);
/* glow sprites: one instanced quad */
const sq=gl.createVertexArray();gl.bindVertexArray(sq);const sqb=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,sqb);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,1,1,-1,-1,1,1,-1,1]),gl.STATIC_DRAW);
gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);const ib=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,ib);
gl.enableVertexAttribArray(1);gl.vertexAttribPointer(1,4,gl.FLOAT,false,32,0);gl.vertexAttribDivisor(1,1);gl.enableVertexAttribArray(2);gl.vertexAttribPointer(2,4,gl.FLOAT,false,32,16);gl.vertexAttribDivisor(2,1);gl.bindVertexArray(null);
const BG=[21/255,17/255,14/255];
function render(W){const {cam,root,pl,spr}=W;const asp=cv.width/cv.height,f=cam.fov*Math.PI/180,vf=asp<1?Math.min(2*Math.atan(Math.tan(f/2)/Math.pow(asp,W.fitPow??1)),1.75):f,PV=M4.mul(M4.persp(vf,asp,.1,200),M4.look(cam.e,cam.t));
 gl.viewport(0,0,cv.width,cv.height);gl.clearColor(...BG,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);gl.useProgram(P.p);
 const u=P.u;gl.uniformMatrix4fv(u.uPV,false,PV);gl.uniform3fv(u.uCam,cam.e);gl.uniform3fv(u.uBg,BG);gl.uniform1f(u.uFog,W.fog??.035);
 const pls=new Float32Array(12),pcs=new Float32Array(12);(pl||[]).slice(0,4).forEach((l,i)=>{pls.set(l.p,i*3);pcs.set(l.c,i*3)});gl.uniform3fv(u.uPL,pls);gl.uniform3fv(u.uPC,pcs);gl.uniform1i(u.uNP,(pl||[]).length);
 const opaque=[],trans=[];const walk=(n,pm)=>{if(!n.vis)return;const m=M4.mul(pm,M4.trs(n.p,n.r,n.s));if(n.m&&n.mat)(n.mat.a<1||n.mat.unlit||n.mat.fade?trans:opaque).push([n,m]);n.k.forEach(c=>walk(c,m))};walk(root,M4.id());
 const draw=([n,m])=>{const t=n.mat;gl.uniformMatrix4fv(u.uM,false,m);gl.uniform3fv(u.uCol,t.col);gl.uniform1f(u.uMet,t.met);gl.uniform1f(u.uRgh,t.rgh);gl.uniform3fv(u.uEmit,t.emit);gl.uniform1f(u.uA,t.a);
  gl.uniform1f(u.uTexGlow,t.glow);gl.uniform1f(u.uFlat,t.flat);gl.uniform1f(u.uUnlit,t.unlit);gl.uniform1f(u.uFade,t.fade);gl.uniform1i(u.uTex,t.tex?1:0);if(t.tex){gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,t.tex.t);gl.uniform1i(u.uS,0)}
  if(t.add)gl.blendFunc(gl.SRC_ALPHA,gl.ONE);gl.bindVertexArray(n.m.vao);gl.drawElements(gl.TRIANGLES,n.m.n,gl.UNSIGNED_INT,0);if(t.add)gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)};
 gl.disable(gl.BLEND);gl.depthMask(true);opaque.forEach(draw);
 const dd=m=>(m[12]-cam.e[0])**2+(m[13]-cam.e[1])**2+(m[14]-cam.e[2])**2;trans.sort((a,b)=>(b[0].mat.fade?1e9:dd(b[1]))-(a[0].mat.fade?1e9:dd(a[1])));
 gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);gl.depthMask(false);trans.forEach(draw);
 if(spr&&spr.length){gl.useProgram(SP.p);gl.uniformMatrix4fv(SP.u.uPV,false,PV);const V=M4.look(cam.e,cam.t);gl.uniform3fv(SP.u.uR,[V[0],V[4],V[8]]);gl.uniform3fv(SP.u.uUp,[V[1],V[5],V[9]]);
  const d=new Float32Array(spr.length*8);spr.forEach((s,i)=>{d.set([s.p[0],s.p[1],s.p[2],s.s,s.c[0],s.c[1],s.c[2],s.a??1],i*8)});gl.bindBuffer(gl.ARRAY_BUFFER,ib);gl.bufferData(gl.ARRAY_BUFFER,d,gl.DYNAMIC_DRAW);
  gl.blendFunc(gl.ONE,gl.ONE);gl.bindVertexArray(sq);gl.drawArraysInstanced(gl.TRIANGLES,0,6,spr.length);gl.bindVertexArray(null)}
 gl.depthMask(true);gl.disable(gl.BLEND);return PV}

/* ============ shared pieces ============ */
const GOLD=mat("#F0A53A",1,.28),GOLDD=mat("#B9782A",1,.4),CU=mat("#D9844A",1,.32),CUD=mat("#7A4A2E",1,.45),DARK=mat("#2A211B",.2,.6),INK=mat("#120E0B",.1,.8);
const coinFace=(label,sub)=>tex(512,512,(c,w,h)=>{const g=c.createRadialGradient(w*.38,h*.32,20,w/2,h/2,w/2);g.addColorStop(0,"#FFE6A8");g.addColorStop(.55,"#F0A53A");g.addColorStop(1,"#9C5F14");
 c.fillStyle=g;c.beginPath();c.arc(w/2,h/2,w/2,0,7);c.fill();c.strokeStyle="rgba(110,62,10,.55)";c.lineWidth=14;c.beginPath();c.arc(w/2,h/2,w/2-34,0,7);c.stroke();
 c.save();c.shadowColor="rgba(255,240,200,.8)";c.shadowOffsetY=-3;if(label==="✓")tick(c,w/2,h/2-30,78,"#6B3F0A",30);else words(c,label,w/2,h/2-(sub?24:0),label.length>4?96:170,"#6B3F0A");c.restore();if(sub)words(c,sub,w/2,h/2+92,44,"#6B3F0A",600)});
const UC=coinFace("UC");
function coin(r=1,h=.16,front=UC,backT=front){const g=G.cyl(r,h,72),n=new N(null,null);const fm=mat("#F0A53A",1,.3,{tex:front}),bm=mat("#F0A53A",1,.3,{tex:backT});
 n.add(new N(g.side,GOLDD),new N(g.top,fm),new N(g.bot,bm),new N(G.torus(r*.97,h*.55,72,12),GOLD,{p:[0,h/2,0],r:[Math.PI/2,0,0]}),new N(G.torus(r*.97,h*.55,72,12),GOLD,{p:[0,-h/2,0],r:[Math.PI/2,0,0]}));return n}
const blobT=tex(128,128,(c,w,h)=>{const g=c.createRadialGradient(w/2,h/2,0,w/2,h/2,w/2);g.addColorStop(0,"rgba(0,0,0,.75)");g.addColorStop(1,"rgba(0,0,0,0)");c.fillStyle=g;c.fillRect(0,0,w,h)});
const blob=(w,d)=>new N(G.quad(w,d),mat("#000000",0,1,{tex:blobT,unlit:1}),{r:[-Math.PI/2,0,0]});
const floorM=G.cyl(12,.1,96).top,floor=()=>new N(floorM,mat("#1E1712",.45,.42,{fade:9}),{p:[0,-.05,0]});
const dust=(n,R,H,seed=1)=>{let s=seed;const rnd=()=>(s=(s*16807)%2147483647)/2147483647;return Array.from({length:n},()=>({b:[(rnd()-.5)*R,rnd()*H,(rnd()-.5)*R],v:.2+rnd()*.6,ph:rnd()*6.28,sz:.02+rnd()*.05}))};
const dustSpr=(D,t,a=.6)=>D.map(d=>({p:[d.b[0]+Math.sin(t*.3+d.ph)*.3,(d.b[1]+t*d.v*.15)%8-1,d.b[2]],s:d.sz,c:[1,.7,.35],a}));
const glow=(p,s,c=[1,.62,.25],a=1)=>({p,s,c,a});
const orbitCam=(ang,el,dist,t,fov=40)=>({e:[t[0]+Math.sin(ang)*Math.cos(el)*dist,t[1]+Math.sin(el)*dist,t[2]+Math.cos(ang)*Math.cos(el)*dist],t,fov});




/* ============ the phone's screen: the store, drawn on a canvas ============ */
const SW = 560, SH = 1190, QW = 1.56, QH = 3.36;                 /* canvas size, and the screen's size on the phone */
const loc = (x, y, z = .09) => [(x / SW - .5) * QW, (.5 - y / SH) * QH, z]; /* canvas point -> point on the phone */
const PACKS = cfg.packs.slice(0, 4), PICK = Math.min(PACKS.length - 1, Math.max(0, cfg.pick | 0)), PK = PACKS[PICK];
const GAME = String(cfg.game || ""), FIELD = String(cfg.field || "ايدي اللاعب"), COUNT = parseInt(cfg.count, 10) || 0, UNIT = String(cfg.unit || "");
const G2 = {m: 28, gap: 18, y0: 200, tw: (SW - 56 - 18) / 2, th: 330};
const ROWS = Math.ceil(PACKS.length / 2), BUY_Y = G2.y0 + ROWS * (G2.th + G2.gap) + 16;
const tileAt = i => {const col = i % 2, row = Math.floor(i / 2); return {x: SW - G2.m - (col + 1) * G2.tw - col * G2.gap, y: G2.y0 + row * (G2.th + G2.gap)}};
/* pictures: the packs' and the game's, when the owner set them; same origin or CORS only */
const pics = {};
const pic = url => {if (!url) return null; if (pics[url]) return pics[url].ok ? pics[url].img : null;
  const img = new Image(), rec = {img, ok: false}; pics[url] = rec; img.crossOrigin = "anonymous"; img.decoding = "async";
  img.onload = () => {rec.ok = true; dirty = true}; img.onerror = () => {}; img.src = url; return null};
let dirty = true;
const cover = (c, img, x, y, w, h, r) => {c.save(); rnd(c, x, y, w, h, r); c.clip(); const s = Math.max(w / img.width, h / img.height);
  c.drawImage(img, x + (w - img.width * s) / 2, y + (h - img.height * s) / 2, img.width * s, img.height * s); c.restore()};
/* words that shrink until they fit their width */
const fit = (c, txt, x, y, size, col, wt, al, maxW) => {txt = String(txt); let s = size; c.font = `${wt} ${s}px ${F}`;
  while (s > 14 && c.measureText(txt).width > maxW) {s -= 2; c.font = `${wt} ${s}px ${F}`} words(c, txt, x, y, s, col, wt, al)};
const ripple = (c, x, y, k) => {if (k <= 0 || k >= 1) return; c.strokeStyle = `rgba(242,176,124,${1 - k})`; c.lineWidth = 6; c.beginPath(); c.arc(x, y, 24 + k * 70, 0, 7); c.stroke();
  c.fillStyle = `rgba(242,176,124,${.25 * (1 - k)})`; c.beginPath(); c.arc(x, y, 24 + k * 40, 0, 7); c.fill()};
function packTile(c, x, y, pk, sel, w = G2.tw, h = G2.th) {
  c.fillStyle = sel ? "#2A1F17" : "#211A15"; rnd(c, x, y, w, h, 30); c.fill(); c.lineWidth = sel ? 6 : 3; c.strokeStyle = sel ? "#F0A060" : "#3A2E25"; c.stroke();
  const img = pic(pk.img);
  if (img) cover(c, img, x + 10, y + 10, w - 20, w - 24, 22);
  else {const g = c.createRadialGradient(x + w / 2, y + w * .36, 10, x + w / 2, y + w * .45, w * .6); g.addColorStop(0, "#45352A"); g.addColorStop(1, "#1C1511");
    c.fillStyle = g; rnd(c, x + 10, y + 10, w - 20, w - 24, 22); c.fill();
    fit(c, pk.n, x + w / 2, y + w * .46, 88, "#FFF6EC", 700, "center", w - 50)}
  fit(c, pk.name, x + w - 20, y + w + 12, 30, "#FFF6EC", 700, "right", w - 36); fit(c, pk.price, x + w - 20, y + w + 56, 30, "#F0A060", 700, "right", w - 36)}
function btn(c, y, label, k = 0, h = 96) {c.fillStyle = "#F0A060"; rnd(c, 28, y, SW - 56, h, 28); c.fill(); if (label) words(c, label, SW / 2, y + h / 2 + 2, 36, "#1C130D"); if (k > 0 && k < 1) ripple(c, SW / 2, y + h / 2, k)}
function gameIcon(c, x, y, s) {const img = pic(cfg.icon); if (img) {cover(c, img, x, y, s, s, 16); return}
  const g = c.createLinearGradient(x, y, x + s, y + s); g.addColorStop(0, "#F2B07C"); g.addColorStop(1, "#B85E31"); c.fillStyle = g; rnd(c, x, y, s, s, 16); c.fill()}
/* when each thing happens, as a share of the section's scroll (S holds the four steps) */
const TL = {
  tapPack: [.06, .10], picked: .09, popUp: [.09, .12], popDown: [.135, .165], buyTap: [.135, .165],
  sheetUp: [.165, .205], typeId: [.205, .28], idUp: [.28, .30], idDown: [.315, .345], goTap: [.30, .33],
  payIn: [.345, .375], wallet: .38, card: .395, cardOut: [.385, .415], cardBack: [.435, .46], payTap: [.445, .47],
  infoIn: [.47, .50], name: [.50, .53], phone: [.53, .565], email: [.565, .60], agree: [.60, .62], infoTap: [.62, .64], away: [.635, .655],
  gateIn: [.655, .68], cardNo: [.68, .72], exp: [.72, .73], cvv: [.73, .74], gateTap: [.74, .755], gateSpin: [.75, .775],
  paidIn: [.775, .79], doneIn: [.80, .84], pop: [.81, .86], count: [.83, .93], chip: [.91, .94], orders: [.93, .96], coins: [.84, 1]
};
const at = (p, w) => seg(p, w[0], w[1]);
const NAME = "محمد", MOBILE = "0551234567", EMAIL = "name@gmail.com", CARDNO = "4242 4242 4242 4242", EXP = "12/28";
/* a field: its text, and a caret while it is being typed */
function field(c, x, y, w, h, txt, on, ltr, t, caret) {
  c.fillStyle = "#120E0B"; rnd(c, x, y, w, h, 20); c.fill(); c.strokeStyle = on ? "#F0A060" : "#4E3F33"; c.lineWidth = on ? 4 : 3; c.stroke();
  const size = Math.min(34, h * .42), tx = ltr ? x + 22 : x + w - 22;
  if (txt) fit(c, txt, tx, y + h / 2 + 2, size, "#FFFFFF", 700, ltr ? "left" : "right", w - 44);
  if (caret && Math.floor(t * 2) % 2 === 0) {c.font = `700 ${size}px ${F}`; const cw = txt ? c.measureText(txt).width : 0; c.fillStyle = "#F0A060";
    c.fillRect(ltr ? tx + cw + 3 : tx - cw - 7, y + h / 2 - size * .55, 4, size * 1.1)}}
const typed = (p, str, w) => str.slice(0, Math.round(at(p, w) * str.length));
const typing = (p, w) => p > w[0] - .01 && p < w[1] + .006;
/* a game the owner delivers inside PUBG: the picked product's own fields (cfg.fields, the ID one at
   cfg.idAt) typed one after another, and its quantity when it has one, like the store's sheet */
const FIELDS = GIFT ? (cfg.fields || []).slice(0, 3).map(String) : [], ID_AT = GIFT ? (Number.isInteger(cfg.idAt) ? cfg.idAt : -1) : 0;
const QTY = GIFT && cfg.qty ? cfg.qty : null, FY = 262, FSTEP = 148;
const sample = (l, i) => i === ID_AT ? ID : /اسم|name/i.test(l) ? "يناير" : "مثال";
const typeAt = i => {const n = Math.max(1, FIELDS.length), a = TL.typeId[0], d = (TL.typeId[1] - a) / n; return [a + i * d, a + (i + 1) * d - .004]};
function orderFields(c, p, t, y0, w) {
  let y = y0 + FY;
  FIELDS.forEach((l, i) => {const win = typeAt(i), now = typing(p, win);
    fit(c, l, w - 36, y + 10, 28, "#E5D6C5", 700, "right", w - 72);
    field(c, 28, y + 34, w - 56, 84, typed(p, sample(l, i), win), now, i === ID_AT, t, now); y += FSTEP});
  if (QTY) {fit(c, `الكمية (من ${QTY.min} إلى ${QTY.max})`, w - 36, y + 10, 26, "#E5D6C5", 700, "right", w - 72);
    c.fillStyle = "#120E0B"; rnd(c, 28, y + 34, w - 56, 84, 20); c.fill(); c.strokeStyle = "#4E3F33"; c.lineWidth = 3; c.stroke();
    words(c, "+", w - 76, y + 78, 46, "#F0A060"); words(c, "−", 76, y + 78, 46, "#7A6656"); words(c, String(QTY.min), w / 2, y + 78, 36, "#FFFFFF"); y += FSTEP}
  if (y - y0 > FY + FSTEP * 3) return;  /* no room for the note */
  c.fillStyle = "#33281A"; rnd(c, 28, y + 4, w - 56, 150, 24); c.fill(); c.strokeStyle = "rgba(244,190,110,.55)"; c.lineWidth = 3; c.stroke();
  words(c, "قبل لا تكمل", w - 54, y + 44, 30, "#FFC56E", 700, "right");
  fit(c, "• نضيفك داخل ببجي على نفس الآيدي", w - 54, y + 92, 26, "#EADBCB", 600, "right", w - 100);
  fit(c, "• اقبل طلب الصداقة وادخل معنا الطور", w - 54, y + 132, 26, "#EADBCB", 600, "right", w - 100)}
function box(c, x, y, on) {c.fillStyle = on ? "#F0A060" : "#120E0B"; rnd(c, x, y, 40, 40, 10); c.fill(); c.strokeStyle = on ? "#F0A060" : "#6E5A4A"; c.lineWidth = 3; c.stroke(); if (on) tick(c, x + 20, y + 21, 11, "#1C130D", 6)}
function spinner(c, x, y, r, t, col) {c.strokeStyle = col; c.lineWidth = 7; c.lineCap = "round"; c.beginPath(); c.arc(x, y, r, t * 6, t * 6 + 4.4); c.stroke()}
const blank = (c, w, h) => {c.fillStyle = "#17120F"; c.fillRect(0, 0, w, h)};
const shade = (c, k, w, h) => {if (k > 0) {c.fillStyle = `rgba(0,0,0,${.5 * k})`; c.fillRect(0, 0, w, h)}};
function screen(c, p, t, hide, g) {
  const w = SW, h = SH; c.save(); rnd(c, 0, 0, w, h, 84); c.clip(); blank(c, w, h);
  /* 1. the game's page */
  fit(c, GAME, w - 36, 122, 42, "#FFF6EC", 700, "right", w - 150); gameIcon(c, 36, 98, 54);
  words(c, GIFT ? SAY.pick : "اختر الباقة", w - 36, 170, 28, "#C9B6A3", 600, "right");
  PACKS.forEach((pk, i) => {const {x, y} = tileAt(i); if (i === PICK && hide > .3) {c.setLineDash([12, 10]); c.strokeStyle = "rgba(240,160,96,.7)"; c.lineWidth = 4; rnd(c, x, y, G2.tw, G2.th, 30); c.stroke(); c.setLineDash([]); return}
    packTile(c, x, y, pk, i === PICK && p > TL.picked)});
  btn(c, BUY_Y, String(cfg.buy || "اشحن الآن"), at(p, TL.buyTap));
  const a = tileAt(PICK); ripple(c, a.x + G2.tw / 2, a.y + G2.tw / 2, at(p, TL.tapPack));
  /* 2. the ID sheet: 95% of the screen, like the store's */
  const sh = eo(at(p, TL.sheetUp)) * (1 - at(p, TL.payIn));
  if (sh > 0) {c.fillStyle = `rgba(0,0,0,${.65 * sh})`; c.fillRect(0, 0, w, h); const H = h * .95, y0 = h - H * sh;
    c.fillStyle = "#221A15"; rnd(c, 0, y0, w, H + 60, 46); c.fill(); c.fillStyle = "#5A4838"; rnd(c, w / 2 - 36, y0 + 18, 72, 9, 5); c.fill();
    words(c, GIFT ? "بيانات الطلب" : "بيانات الشحن", w - 36, y0 + 82, 40, "#FFF6EC", 700, "right");
    c.fillStyle = "#2C221B"; rnd(c, 28, y0 + 120, w - 56, 110, 24); c.fill();
    const img = pic(PK.img); if (img) cover(c, img, w - 128, y0 + 133, 84, 84, 18); else {c.fillStyle = "#3A2D23"; rnd(c, w - 128, y0 + 133, 84, 84, 18); c.fill(); fit(c, PK.n, w - 86, y0 + 176, 32, "#FFF6EC", 700, "center", 72)}
    fit(c, PK.name, w - 148, y0 + 156, 32, "#FFF6EC", 700, "right", w - 330); fit(c, GAME, w - 148, y0 + 198, 24, "#C9B6A3", 500, "right", w - 330);
    fit(c, PK.price, 50, y0 + 176, 32, "#F0A060", 700, "left", 150);
    if (GIFT) orderFields(c, p, t, y0, w); else {
    fit(c, FIELD, w - 36, y0 + 272, 30, "#E5D6C5", 700, "right", w - 72);
    field(c, 28, y0 + 298, w - 56, 100, typed(p, ID, TL.typeId), true, true, t, typing(p, TL.typeId));
    c.fillStyle = "#33281A"; rnd(c, 28, y0 + 428, w - 56, 214, 24); c.fill(); c.strokeStyle = "rgba(244,190,110,.55)"; c.lineWidth = 3; c.stroke();
    words(c, "لا تخطئ في الآيدي", w - 54, y0 + 476, 32, "#FFC56E", 700, "right");
    words(c, "• الشحن يتم على نفس الآيدي", w - 54, y0 + 532, 28, "#EADBCB", 600, "right"); words(c, "• راجع الأرقام وحدة وحدة", w - 54, y0 + 584, 28, "#EADBCB", 600, "right")}
    btn(c, y0 + H - 130, "متابعة للدفع", at(p, TL.goTap))}
  /* 3a. paying: the wallet or a card */
  const pay = eo(at(p, TL.payIn)), on2 = eo(at(p, TL.infoIn));
  if (pay > 0 && on2 < 1) {c.save(); c.translate(-(1 - pay) * w - on2 * w * .3, 0); blank(c, w, h);
    words(c, "الدفع", w - 36, 122, 42, "#FFF6EC", 700, "right"); words(c, "‹", 48, 118, 52, "#C9B6A3", 500);
    c.fillStyle = "#221A15"; rnd(c, 28, 166, w - 56, 150, 26); c.fill(); fit(c, PK.name + " · " + GAME, w - 56, 214, 32, "#FFF6EC", 700, "right", w - 112);
    words(c, "الآيدي", w - 56, 272, 26, "#C9B6A3", 600, "right"); words(c, ID, 54, 272, 28, "#EADBCB", 700, "left");
    words(c, "الإجمالي", w - 36, 370, 32, "#E5D6C5", 700, "right"); fit(c, PK.price, 36, 370, 42, "#F0A060", 700, "left", 260);
    const sel = p >= TL.card;
    ["من المحفظة", "مدى أو Apple Pay"].forEach((l, i) => {const y = 424 + i * 138, on = (i === 1) === sel && p >= TL.wallet; c.fillStyle = on ? "#2C2119" : "#211A15"; rnd(c, 28, y, w - 56, 118, 26); c.fill();
      c.lineWidth = on ? 5 : 3; c.strokeStyle = on ? "#F0A060" : "#4E3F33"; c.stroke(); c.beginPath(); c.arc(w - 72, y + 59, 16, 0, 7); c.strokeStyle = on ? "#F0A060" : "#7A6656"; c.lineWidth = 5; c.stroke();
      if (on) {c.fillStyle = "#F0A060"; c.beginPath(); c.arc(w - 72, y + 59, 8, 0, 7); c.fill()}
      words(c, l, w - 104, y + 60, 32, "#FFF6EC", 700, "right"); if (i === 1) {c.fillStyle = "#D07A44"; rnd(c, 50, y + 38, 70, 44, 8); c.fill(); c.fillStyle = "#FFE1A0"; rnd(c, 61, y + 49, 18, 14, 3); c.fill()}});
    btn(c, h - 214, "إتمام الدفع", at(p, TL.payTap)); c.restore(); shade(c, on2, w, h)}
  /* 3b. the payment details, before the gateway: name, mobile, email, the two agreements */
  const info = eo(at(p, TL.infoIn)), on3 = eo(at(p, TL.gateIn));
  if (info > 0 && on3 < 1) {c.save(); c.translate((1 - info) * w - on3 * w * .3, 0); blank(c, w, h);
    words(c, "طلب من المتجر", w - 36, 120, 40, "#FFF6EC", 700, "right"); words(c, "الدفع للطلب", w - 36, 162, 24, "#C9B6A3", 600, "right");
    c.fillStyle = "#221A15"; rnd(c, 28, 188, w - 56, 84, 20); c.fill(); fit(c, PK.name + " · " + GAME, w - 52, 230, 26, "#FFF6EC", 700, "right", w - 250); fit(c, PK.price, 52, 230, 26, "#F0A060", 700, "left", 150);
    fit(c, PK.price, w / 2, 320, 56, "#FFFFFF", 700, "center", w - 80);
    const left = Math.max(0, 899 - Math.floor(at(p, [TL.infoIn[0], TL.gateIn[0]]) * 40)), mm = String(Math.floor(left / 60)).padStart(2, "0"), ss = String(left % 60).padStart(2, "0");
    words(c, `متبقي ${mm}:${ss}`, w / 2, 372, 24, "#C9B6A3", 600);
    [["الاسم", NAME, TL.name, false], ["الجوال", MOBILE, TL.phone, true], ["الإيميل", EMAIL, TL.email, true]].forEach(([label, val, win, ltr], i) => {
      const y = 404 + i * 136, now = typing(p, win); words(c, label, w - 36, y + 18, 26, "#E5D6C5", 700, "right");
      if (i === 1) {c.fillStyle = "#120E0B"; rnd(c, 28, y + 42, 120, 78, 20); c.fill(); c.strokeStyle = "#4E3F33"; c.lineWidth = 3; c.stroke(); words(c, "+966", 88, y + 83, 28, "#EADBCB", 700, "center");
        field(c, 160, y + 42, w - 188, 78, typed(p, val, win), now, true, t, now)}
      else field(c, 28, y + 42, w - 56, 78, typed(p, val, win), now, ltr, t, now)});
    const ag = at(p, TL.agree);
    [["أوافق على الشروط والأحكام", .3], ["أوافق على سياسة الاسترداد", .8]].forEach(([l, k], i) => {const y = 818 + i * 58; box(c, w - 72, y, ag >= k); words(c, l, w - 88, y + 22, 26, "#EADBCB", 600, "right")});
    const by = 950, away = p >= TL.away[0];
    btn(c, by, away ? "" : "إتمام الدفع", at(p, TL.infoTap)); if (away) words(c, "جاري التحويل لصفحة الدفع...", SW / 2, by + 50, 30, "#1C130D", 700);
    words(c, "مدى · Apple Pay · فيزا · ماستركارد", w / 2, 1096, 24, "#AE9C8B", 600);
    c.restore(); shade(c, on3, w, h)}
  /* 3c. the payment gateway: the card */
  const gate = eo(at(p, TL.gateIn)), on4 = eo(at(p, TL.paidIn));
  if (gate > 0 && on4 < 1) {c.save(); c.translate((1 - gate) * w, 0); blank(c, w, h);
    c.fillStyle = "#221A15"; c.fillRect(0, 84, w, 120); c.strokeStyle = "#6CCB8F"; c.lineWidth = 5; rnd(c, w - 78, 120, 34, 28, 6); c.stroke(); c.beginPath(); c.arc(w - 61, 120, 11, Math.PI, 0); c.stroke();
    words(c, "بوابة الدفع الآمنة", w - 96, 132, 32, "#FFF6EC", 700, "right"); words(c, "اتصال مشفّر", w - 96, 172, 22, "#7EE0A2", 600, "right");
    words(c, "المبلغ", w - 36, 262, 28, "#C9B6A3", 600, "right"); fit(c, PK.price, 36, 262, 40, "#FFFFFF", 700, "left", 240);
    let cx = w - 36; ["مدى", "Apple Pay", "فيزا", "ماستركارد"].forEach(l => {c.font = `700 22px ${F}`; const tw = c.measureText(l).width + 30; cx -= tw;
      c.fillStyle = "#211A15"; rnd(c, cx, 306, tw, 50, 25); c.fill(); c.strokeStyle = "#4E3F33"; c.lineWidth = 2; c.stroke(); words(c, l, cx + tw / 2, 332, 22, "#EADBCB", 700); cx -= 10});
    words(c, "رقم البطاقة", w - 36, 410, 26, "#E5D6C5", 700, "right");
    field(c, 28, 434, w - 56, 92, typed(p, CARDNO, TL.cardNo), typing(p, TL.cardNo), true, t, typing(p, TL.cardNo));
    words(c, "تاريخ الانتهاء", w - 36, 576, 26, "#E5D6C5", 700, "right"); words(c, "CVV", 250, 576, 26, "#E5D6C5", 700, "right");
    field(c, 290, 600, w - 318, 92, typed(p, EXP, TL.exp), typing(p, TL.exp), true, t, typing(p, TL.exp));
    field(c, 28, 600, 246, 92, "•••".slice(0, Math.round(at(p, TL.cvv) * 3)), typing(p, TL.cvv), true, t, typing(p, TL.cvv));
    const by = 760, sp = at(p, TL.gateSpin);
    btn(c, by, sp > 0 ? "" : "ادفع " + PK.price, at(p, TL.gateTap)); if (sp > 0) spinner(c, SW / 2, by + 48, 22, t, "#1C130D");
    words(c, "رقم بطاقتك يروح للبوابة مباشرة، والمتجر ما يشوفه", w / 2, 900, 22, "#AE9C8B", 600);
    c.restore(); shade(c, on4, w, h)}
  /* 3d. back in the store: paid, the order is being carried out */
  const paid = eo(at(p, TL.paidIn)), dn = eo(at(p, TL.doneIn));
  if (paid > 0 && dn < 1) {c.save(); c.globalAlpha = paid; blank(c, w, h);
    c.fillStyle = "rgba(108,203,143,.16)"; c.beginPath(); c.arc(w / 2, h * .3, 110, 0, 7); c.fill(); c.fillStyle = "#6CCB8F"; c.beginPath(); c.arc(w / 2, h * .3, 80, 0, 7); c.fill(); tick(c, w / 2, h * .3, 36, "#1C130D", 15);
    words(c, "تم الدفع", w / 2, h * .45, 52, "#FFFFFF", 700); words(c, GIFT ? "طلبك وصلنا، بنضيفك داخل ببجي" : "جاري تنفيذ طلبك، لحظات", w / 2, h * .51, 30, "#E5D6C5", 600);
    if (GIFT) {c.fillStyle = "#3A2A12"; rnd(c, w / 2 - 110, h * .61, 220, 60, 30); c.fill(); words(c, "قيد التنفيذ", w / 2, h * .61 + 31, 30, "#FFC56E")}
    c.fillStyle = "#2C221B"; rnd(c, 80, h * .57, w - 160, 14, 7); c.fill(); const run = (t * .8) % 1; c.fillStyle = "#F0A060"; rnd(c, 80 + (w - 160) * run * .7, h * .57, (w - 160) * .3, 14, 7); c.fill();
    c.restore()}
  /* 4. done */
  if (dn > 0) {c.globalAlpha = dn; blank(c, w, h); const pop = Math.max(0, back(clamp(at(p, TL.pop))));
    c.fillStyle = "rgba(108,203,143,.18)"; c.beginPath(); c.arc(w / 2, h * .25, 128 * pop, 0, 7); c.fill(); c.fillStyle = "#6CCB8F"; c.beginPath(); c.arc(w / 2, h * .25, 96 * pop, 0, 7); c.fill(); tick(c, w / 2, h * .25, 44 * pop, "#1C130D", 17);
    const n = Math.round(eo(at(p, TL.count)) * COUNT); if (COUNT) fit(c, `+${n}`, w / 2, h * .42, 130, "#FFFFFF", 700, "center", w - 80); else if (GIFT) {const im = pic(PK.img); if (im) cover(c, im, w / 2 - 68, h * .42 - 68, 136, 136, 26)} else tick(c, w / 2, h * .42, 50, "#FFFFFF", 16);
    fit(c, GIFT ? SAY.done : (UNIT ? UNIT + " " : "") + "وصلت لحسابك", w / 2, h * .5, 36, "#F0A060", 700, "center", w - 80);
    c.strokeStyle = "rgba(240,160,96,.7)"; c.setLineDash([14, 12]); c.lineWidth = 4; rnd(c, 48, h * .56, w - 96, 160, 28); c.stroke(); c.setLineDash([]);
    words(c, "رقم الإيصال", w / 2, h * .56 + 48, 30, "#C9B6A3", 600); words(c, "8653 5629 4643", w / 2, h * .56 + 108, 48, "#FFFFFF");
    const ch = at(p, TL.chip); c.globalAlpha = dn * ch; c.fillStyle = "#1A3324"; rnd(c, w / 2 - 90, h * .735, 180, 62, 31); c.fill(); words(c, "مكتمل", w / 2, h * .735 + 33, 32, "#7EE0A2");
    c.globalAlpha = dn; const lit = at(p, TL.orders); c.fillStyle = `rgba(240,160,96,${.16 * lit})`; rnd(c, 28, h - 200, w - 56, 92, 28); c.fill();
    c.strokeStyle = lit > .5 ? "#F0A060" : "#5A4838"; c.lineWidth = 3 + lit * 2; c.stroke(); words(c, "طلباتي", w / 2, h - 152, 34, lit > .5 ? "#F0A060" : "#FFF6EC"); c.globalAlpha = 1}
  if (GIFT) shots(c, g, t);
  /* status bar and the island on top (a game hides the status bar) */
  if (land(g) < .02) words(c, "9:41", w - 70, 48, 28, "#FFF6EC", 700); c.strokeStyle = "#FFF6EC"; c.lineWidth = 2.5; rnd(c, 46, 36, 44, 22, 6); c.stroke(); c.fillStyle = "#FFF6EC"; rnd(c, 50, 40, 30, 14, 3); if (land(g) < .02) c.fill();
  c.fillStyle = "#000"; rnd(c, w / 2 - 80, 22, 160, 50, 25); c.fill(); c.restore()}


/* ============ a gift inside PUBG: the owner's own screenshots, the phone turned sideways ============ */
/* each shot: first the whole of it (a), then closer on what matters (b, then c if any; x, y, w, h in a
   2360×1640 shot), when, the words under it, and a tap (x, y, when) */
const SHOTS = GIFT ? [
  {a: [0, 400, 2360, 1111], b: [120, 500, 2120, 998], w: [.5, .56], say: "نفتح ببجي"},
  {a: [0, 0, 2360, 1111], b: [1020, 40, 1300, 612], c: [40, 450, 1300, 612], w: [.56, .62], say: "ندوّر آيديك", tap: [1150, 710, .606, .618]},
  {a: [0, 270, 2360, 1111], b: [330, 420, 1700, 800], w: [.62, .68], say: "نرسل لك طلب صداقة", tap: [1180, 1175, .655, .672]},
  {a: [0, 0, 2360, 1111], b: [680, 20, 1100, 518], w: [.68, .75], say: "تقبله، وصرنا أصدقاء"},
  {a: [0, 330, 2360, 1111], b: [60, 860, 1360, 640], w: [.75, .83], say: "ندخل " + (MODE || "الطور") + " سوا"},
  {a: [0, 150, 2360, 1111], b: [740, 200, 900, 424], w: [.83, .935], say: SAY.sent}
].map((s, i) => ({...s, src: String((cfg.shots || [])[i] || "")})) : [];
const LAND = [.5, .535, .915, .945];
const land = p => GIFT ? eio(seg(p, LAND[0], LAND[1])) * (1 - eio(seg(p, LAND[2], LAND[3]))) : 0;
const rectAt = (s, p) => {const m = s.c ? (s.w[0] + s.w[1]) / 2 : s.w[1], k = eio(seg(p, s.w[0] + .006, m - .012));
  if (s.c && p > m - .006) {const k2 = eio(seg(p, m - .002, s.w[1] - .012)); return s.b.map((v, i) => lerp(v, s.c[i], k2))}
  return s.a.map((v, i) => lerp(v, s.b[i], k))};
function shots(c, g, t) {
  if (!GIFT || g < LAND[0] || g > LAND[3]) return;
  const W2 = SH, H2 = SW;  /* the screen held sideways */
  c.save(); c.translate(SW, 0); c.rotate(Math.PI / 2); c.globalAlpha = seg(g, LAND[0], LAND[0] + .025) * (1 - seg(g, LAND[2] + .005, LAND[3]));
  c.fillStyle = "#000"; c.fillRect(0, 0, W2, H2);
  SHOTS.forEach((s, i) => {
    if (g < s.w[0] || (i < SHOTS.length - 1 && g > SHOTS[i + 1].w[0] + .012)) return;
    const img = pic(s.src), r = rectAt(s, g); c.save(); c.globalAlpha *= i ? seg(g, s.w[0], s.w[0] + .012) : 1;
    if (img) {const f = img.width / 2360; c.drawImage(img, r[0] * f, r[1] * f, r[2] * f, r[3] * f, 0, 0, W2, H2)}
    else {c.fillStyle = "#1A1612"; c.fillRect(0, 0, W2, H2); spinner(c, W2 / 2, H2 / 2, 30, t, "#F0A060")}
    if (s.tap) ripple(c, (s.tap[0] - r[0]) / r[2] * W2, (s.tap[1] - r[1]) / r[3] * H2, seg(g, s.tap[2], s.tap[3]));
    c.restore()});
  /* the words under it: what is happening now */
  const s = SHOTS[SHOTS.reduce((a, x, i) => g >= x.w[0] ? i : a, 0)];
  c.save(); c.globalAlpha *= seg(g, s.w[0] + .004, s.w[0] + .016); c.font = `700 40px ${F}`; const tw = c.measureText(s.say).width + 84;
  c.fillStyle = "rgba(14,11,9,.9)"; rnd(c, (W2 - tw) / 2, H2 - 122, tw, 86, 43); c.fill(); c.strokeStyle = "rgba(240,160,96,.85)"; c.lineWidth = 3; c.stroke();
  words(c, s.say, W2 / 2, H2 - 77, 40, "#FFF6EC"); c.restore(); c.restore()}

/* ============ the scene ============ */
const W = {fog: .03, last: -1, lastT: 0, fitPow: .3};
const scr = tex(SW, SH, () => {}, false); W.scr = scr;
const root = new N(null, null), ph = new N(null, null);
const backT = tex(420, 880, (c, w, h) => {c.fillStyle = "#2A1F19"; c.fillRect(0, 0, w, h); const g = c.createLinearGradient(w * .36, h * .48, w * .64, h * .6); g.addColorStop(0, "#F2B07C"); g.addColorStop(1, "#B85E31");
  c.fillStyle = g; c.beginPath(); c.arc(w / 2, h * .54, 64, 0, 7); c.fill(); words(c, "TR", w / 2, h * .54 + 4, 52, "#1C130D")});
const frameM = mat("#C27445", 1, .2), glassBack = mat("#2A1F19", .3, .14, {tex: backT, glow: .15}), btnM = mat("#D08250", 1, .22);
ph.add(new N(G.extrude(rrect(1.72, 3.52, .3, 14), .16), frameM),
  new N(G.extrude(rrect(1.62, 3.42, .26, 14), .02), glassBack, {p: [0, 0, -.08]}),
  new N(G.extrude(rrect(1.66, 3.46, .28, 14), .012), mat("#050403", .2, .1), {p: [0, 0, .08]}),
  new N(G.quad(QW, QH), mat("#000000", 0, 1, {tex: scr, unlit: 1}), {p: [0, 0, .0875]}),
  new N(G.quad(QW, QH), mat("#000000", 0, .08, {a: .35, add: 1}), {p: [0, 0, .093]}),
  new N(G.extrude(rrect(.06, .42, .025, 4), .05), btnM, {p: [.875, .75, 0]}),
  new N(G.extrude(rrect(.06, .3, .025, 4), .05), btnM, {p: [-.875, .95, 0]}), new N(G.extrude(rrect(.06, .3, .025, 4), .05), btnM, {p: [-.875, .55, 0]}));
ph.add(new N(G.extrude(rrect(.7, .7, .16, 8), .05), mat("#3A2B22", .4, .2), {p: [.38, 1.3, -.105]}));
[[.24, 1.46], [.24, 1.14], [.52, 1.3]].forEach(([x, y]) => {ph.add(new N(G.cyl(.12, .06, 40), mat("#0B0908", .8, .08), {p: [x, y, -.14], r: [Math.PI / 2, 0, 0]}), new N(G.torus(.12, .018, 40, 8), frameM, {p: [x, y, -.17]}))});
/* what leaves the screen: the picked pack, the typed ID, the card, the coins */
const tileT = tex(300, 420, c => {packTile(c, 10, 10, PK, true, 280, 400)});
const pack = new N(G.extrude(rrect(.74, 1.04, .09, 8), .05), mat("#251C15", .3, .4, {tex: tileT, glow: 1.1})); ph.add(pack);
const idT = tex(560, 140, (c, w, h) => {c.fillStyle = "#15110E"; rnd(c, 6, 6, w - 12, h - 12, 28); c.fill(); c.strokeStyle = "#6CCB8F"; c.lineWidth = 6; c.stroke(); words(c, ID, 60, h / 2, 52, "#F5ECE1", 700, "left"); tick(c, w - 62, h / 2, 18, "#6CCB8F", 8)});
const idS = new N(G.extrude(rrect(1.5, .38, .08, 6), .05), mat("#15110E", .3, .4, {tex: idT, glow: 1.1})); ph.add(idS);
/* the game's two notes, cut from the screenshots, come out of the phone big enough to read */
const POPS = GIFT ? [{i: 3, box: [960, 125, 440, 80], up: [.695, .712], down: [.735, .75]},
                     {i: 5, box: [925, 298, 520, 94], up: [.85, .868], down: [.9, .915]}].map(o => {
  const [x, y, w, h] = o.box, s = SHOTS[o.i], T = tex(Math.round(120 * w / h), 120, (c, tw, th) => {const img = pic(s.src);
    c.fillStyle = "#2A2521"; c.fillRect(0, 0, tw, th); if (img) {const f = img.width / 2360; c.drawImage(img, x * f, y * f, w * f, h * f, 0, 0, tw, th)}});
  const n = new N(G.extrude(rrect(2.1, 2.1 * h / w, .04, 6), .04), mat("#2A2521", 0, .85, {tex: T, glow: .75})); n.vis = false; ph.add(n); return {...o, s, T, n}}) : [];
const cardT = tex(512, 320, (c, w, h) => {const g = c.createLinearGradient(0, 0, w, h); g.addColorStop(0, "#F2B07C"); g.addColorStop(1, "#9C4F25"); c.fillStyle = g; rnd(c, 0, 0, w, h, 30); c.fill();
  c.fillStyle = "#FFE1A0"; rnd(c, w - 130, 96, 80, 60, 10); c.fill(); words(c, "مدى · Apple Pay", w - 44, 236, 40, "#1C130D", 700, "right"); fit(c, PK.price, 40, 60, 36, "#1C130D", 700, "left", 260)});
const card = new N(G.extrude(rrect(1.3, .82, .08, 6), .03), mat("#C8743F", .8, .3, {tex: cardT, glow: .5})); ph.add(card);
const burst = Array.from({length: GIFT ? 0 : 16}, (_, i) => {const k = coin(.17, .028); let s = (i + 1) * 104729; const r = () => (s = (s * 16807) % 2147483647) / 2147483647; r(); r(); r();
  k.d = {x: (r() < .5 ? -1 : 1) * (1 + r() * .9), y: (r() - .5) * 3.2, z: .5 + r() * 1.2, sp: 2 + r() * 3, ph: r() * 6, dl: r() * .25}; ph.add(k); return k});
root.add(floor(), ph, blob(2.6, 1.2)); W.root = root; W.D = dust(70, 10, 8); W.D.forEach(d => d.b[2] = -.8 - Math.abs(d.b[2]));
/* a pose for each step: how the phone turns, how far the camera is */
const POSE = [{rx: .06, ry: -.24, rz: .02, d: 6.1, a: .12}, {rx: .02, ry: .12, rz: -.01, d: 5.6, a: -.06}, {rx: .04, ry: -.18, rz: .015, d: 5.7, a: .1}, {rx: -.1, ry: .06, rz: 0, d: 6.7, a: 0}];
if (GIFT) POSE.splice(3, 1, {rx: .03, ry: .1, rz: 0, d: 6, a: -.05}, {rx: .02, ry: -.08, rz: 0, d: 6.1, a: .04});
const pose = p => {const o = {...POSE[0]}; S.slice(1, LAST + 1).forEach((b, i) => {const k = eio(seg(p, b - .05, b + .02)); for (const key in o) o[key] = lerp(o[key], POSE[i + 1][key], k)}); return o};
const NOTES = (cfg.notes || []).slice(0, LAST + 1), SPOT = GIFT ? [[1.3, .75, .2], [-1.3, -.2, .2], [1.3, -.3, .2], [.5, 1.9, .2], [-.5, -1.9, .2]] : [[1.3, .75, .2], [-1.3, -.2, .2], [1.3, -.3, .2], [-1.3, -.9, .2]];
const worldOf = (n, q) => {const m = M4.trs(n.p, n.r, n.s); return [m[0] * q[0] + m[4] * q[1] + m[8] * q[2] + m[12], m[1] * q[0] + m[5] * q[1] + m[9] * q[2] + m[13], m[2] * q[0] + m[6] * q[1] + m[10] * q[2] + m[14]]};
const drag = {x: 0, y: 0, vx: 0, vy: 0, on: false, lx: 0, ly: 0, lt: 0, used: false};
function upd(p, t) {
  const q = ST(p), e = eo(seg(p, 0, .1)), P = pose(p), L = land(p);
  ph.p = [0, 2.05 + Math.sin(t * 1.1) * .04 + at(p, [S[LAST], S[LAST] + .1]) * .15, 0];
  ph.r = [P.rx + (1 - e) * .5 + Math.sin(t * .6) * .02 + drag.x, P.ry - (1 - e) * .6 + Math.sin(t * .45) * .04 + drag.y, P.rz + L * Math.PI / 2];
  const a = tileAt(PICK), pe = eo(at(q, TL.popUp)) * (1 - eio(at(q, TL.popDown))), pc = loc(a.x + G2.tw / 2, a.y + G2.th / 2, .1);
  pack.vis = pe > .01; pack.p = [lerp(pc[0], -.15, pe), lerp(pc[1], .95, pe), .1 + pe * .9]; pack.r = [-.12 * pe, .35 * pe, .05 * pe]; const ps = lerp(.9, 1.25, pe); pack.s = [ps, ps, ps]; W.hide = pe;
  const ie = eo(at(q, TL.idUp)) * (1 - eio(at(q, TL.idDown))), ic = loc(SW / 2, GIFT ? SH * .05 + FY + 76 + ID_AT * FSTEP : SH * .05 + 348, .1); idS.vis = ie > .01 && ID_AT >= 0; idS.p = [ic[0], ic[1] + ie * .25, .1 + ie * .8]; idS.r = [-.1 * ie, -.25 * ie, 0]; const is = lerp(.92, 1.15, ie); idS.s = [is, is, is];
  const ce = eo(at(q, TL.cardOut)) * (1 - eio(at(q, TL.cardBack))); card.vis = ce > .01; card.p = [lerp(0, -1.5, ce), lerp(-.4, -.1, ce), lerp(-.02, .5, ce)]; card.r = [.05, lerp(0, .5, ce), lerp(0, -.12, ce)];
  POPS.forEach(o => {const k = eo(at(p, o.up)) * (1 - eio(at(p, o.down))); o.n.vis = k > .01; if (!o.n.vis) return;
    const r = rectAt(o.s, p), [x, y, w, h] = o.box, b = loc(SW - (y + h / 2 - r[1]) / r[3] * SW, (x + w / 2 - r[0]) / r[2] * SH, .1), s0 = w / r[2] * QH / 2.1;
    o.n.p = [b[0] + k * .3, b[1], .1 + k * .9]; o.n.r = [0, .16 * k, -Math.PI / 2]; const s = lerp(s0, 1.1, k); o.n.s = [s, s, s]});
  const cb = at(q, TL.coins);
  burst.forEach(k => {const d = k.d, q = eo(clamp((cb - d.dl) / (1 - d.dl))); k.vis = q > .01; k.p = [d.x * q, d.y * q + Math.sin(t + d.ph) * .05 * q, .1 + d.z * q]; k.r = [Math.PI / 2 + t * d.sp * .3 + d.ph, t * d.sp * .2, d.ph * q]; const s = lerp(.3, 1, q); k.s = [s, s, s]});
  /* sideways, the phone is twice as wide: the camera steps back until it fits the view */
  const asp = cv.width / Math.max(1, cv.height), f0 = 38 * Math.PI / 180, vf = asp < 1 ? Math.min(2 * Math.atan(Math.tan(f0 / 2) / Math.pow(asp, W.fitPow)), 1.75) : f0;
  const dl = Math.max(P.d, 2.0 / Math.tan(Math.atan(Math.tan(vf / 2) * asp)));
  W.cam = orbitCam(P.a + (1 - e) * .2, .1, lerp(P.d + (1 - e) * 1.2, dl, L), [0, 2.1, 0], 38);
  W.pl = [{p: [2.4, 3.6, 3.2], c: [2.8, 1.8, 1]}, {p: [-2.6, 1.2, 1.5], c: [.9, .5, .3]}, {p: [0, 3.6, -1.2], c: [cb * 5, cb * 3, cb]}];
  W.spr = [glow([0, 2.1, -1.3], 3.4, [1, .5, .18], .5 + cb * .5), ...dustSpr(W.D, t, .45)];
  /* the screen is drawn again only when something on it changed */
  const live = (q > TL.typeId[0] && q < TL.doneIn[1]) || (GIFT && p > LAND[0] && p < LAND[3]);  /* carets blink, the spinner turns */
  if (dirty || Math.abs(p - W.last) > .0004 || (live && t - W.lastT > .12)) {if (dirty) {tileT.up(); POPS.forEach(o => o.T.up())} dirty = false; W.last = p; W.lastT = t; scr.draw = c => screen(c, q, t, W.hide, p); scr.up()}
  const k = stepOf(p), fa = clamp(Math.min(seg(p, S[k] + .03, S[k] + .07), 1 - seg(p, S[k + 1] - .05, S[k + 1] - .01))), face = clamp((Math.cos(drag.y) * Math.cos(drag.x) - .6) / .3);
  W.labels = NOTES[k] ? [{p: worldOf(ph, SPOT[k]), t: NOTES[k], h: (k + 1) + ". " + short[k], a: (k === LAST ? Math.max(fa, at(p, [.92, .95])) : fa) * face, side: SPOT[k][0] > 0 ? 1 : -1}] : []}

/* ============ grab and spin: press the phone and turn it; let go and it springs back ============ */
const labs = view.querySelector(".h3d__labs"), grab = view.querySelector(".h3d__grab"), hint = view.querySelector(".h3d__hint");
if (!canSpin) {grab.hidden = true; hint.hidden = true}
const used = () => {if (!drag.used) {drag.used = true; hint.classList.add("off")}};
const wrapPi = a => {a = (a + Math.PI) % (2 * Math.PI); if (a < 0) a += 2 * Math.PI; return a - Math.PI};
grab.addEventListener("pointerdown", e => {if (e.button > 0) return; drag.on = true; grab.setPointerCapture(e.pointerId); drag.lx = e.clientX; drag.ly = e.clientY; drag.lt = e.timeStamp; drag.vx = drag.vy = 0; grab.classList.add("on"); used(); e.preventDefault()});
grab.addEventListener("pointermove", e => {if (!drag.on) return; const dx = e.clientX - drag.lx, dy = e.clientY - drag.ly, dt = Math.max(1, e.timeStamp - drag.lt) / 1000;
  const ny = drag.y + dx * .011, nx = clamp(drag.x + dy * .009, -1.25, 1.25); drag.vy = lerp(drag.vy, (ny - drag.y) / dt, .5); drag.vx = lerp(drag.vx, (nx - drag.x) / dt, .5);
  drag.y = ny; drag.x = nx; drag.lx = e.clientX; drag.ly = e.clientY; drag.lt = e.timeStamp});
const release = () => {if (!drag.on) return; drag.on = false; grab.classList.remove("on"); drag.y = wrapPi(drag.y)};
grab.addEventListener("pointerup", release); grab.addEventListener("pointercancel", release); grab.addEventListener("lostpointercapture", release);
grab.addEventListener("keydown", e => {const k = {ArrowLeft: [0, -.5], ArrowRight: [0, .5], ArrowUp: [-.35, 0], ArrowDown: [.35, 0]}[e.key]; if (!k) return; e.preventDefault(); used(); drag.vx += k[0] * 6; drag.vy += k[1] * 6});
const spring = dt => {if (drag.on) return; for (const [x, v] of [["x", "vx"], ["y", "vy"]]) {const acc = -70 * drag[x] - 13 * drag[v]; drag[v] += acc * dt; drag[x] += drag[v] * dt;
  if (Math.abs(drag[x]) < 1e-4 && Math.abs(drag[v]) < 1e-3) {drag[x] = 0; drag[v] = 0}}};
const BOX = [-.9, .9].flatMap(x => [-1.8, 1.8].flatMap(y => [-.15, .15].map(z => [x, y, z]))), bb = {x0: 0, x1: 0};
const project = (PV, q, w, h) => {const [x, y, z] = q, cx = PV[0] * x + PV[4] * y + PV[8] * z + PV[12], cy = PV[1] * x + PV[5] * y + PV[9] * z + PV[13], cw = PV[3] * x + PV[7] * y + PV[11] * z + PV[15];
  return cw > 0 ? [(cx / cw * .5 + .5) * w, (.5 - cy / cw * .5) * h] : null};
const place = PV => {const w = view.clientWidth, h = view.clientHeight; let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  for (const q of BOX) {const s = project(PV, worldOf(ph, q), w, h); if (!s) continue; x0 = Math.min(x0, s[0]); y0 = Math.min(y0, s[1]); x1 = Math.max(x1, s[0]); y1 = Math.max(y1, s[1])}
  if (x1 < x0) return; bb.x0 = x0; bb.x1 = x1; if (drag.on) return; /* while dragging, the handle stays under the finger */
  x0 = clamp(x0 - 6, 0, w); y0 = clamp(y0 - 6, 0, h); x1 = clamp(x1 + 6, 0, w); y1 = clamp(y1 + 6, 0, h);
  grab.style.transform = `translate(${x0}px,${y0}px)`; grab.style.width = (x1 - x0) + "px"; grab.style.height = (y1 - y0) + "px"};
/* a short note beside the phone, never over its screen; no room, no note */
const pins = [];
const pin = (PV, L) => {while (pins.length < L.length) {const d = document.createElement("div"); d.className = "h3d__lab"; d.innerHTML = "<small></small><span></span>"; labs.appendChild(d); pins.push(d)}
  const w = labs.clientWidth, h = labs.clientHeight;
  pins.forEach((d, i) => {const l = L[i]; if (!l || l.a < .02 || !w) {d.style.display = "none"; return} const s = project(PV, l.p, w, h); if (!s) {d.style.display = "none"; return}
    d.style.display = ""; if (d.lastChild.textContent !== l.t) {d.firstChild.textContent = l.h; d.lastChild.textContent = l.t}
    const bw = d.offsetWidth, bh = d.offsetHeight; let sx = l.side > 0 ? bb.x1 + 12 : bb.x0 - bw - 12; if (sx < 8 || sx + bw > w - 8) sx = l.side > 0 ? bb.x0 - bw - 12 : bb.x1 + 12;
    if (sx < 8 || sx + bw > w - 8) {d.style.display = "none"; return} const sy = clamp(s[1] - bh / 2, 10, h - bh - 34);
    d.style.opacity = l.a; d.style.transform = `translate(${sx}px,${sy + (1 - l.a) * 10}px)`})};

/* ============ the section ============ */
const rail = [...sec.querySelectorAll(".h3d__rail li")], side = [...sec.querySelectorAll(".h3d__steps li")], bars = rail.map(li => li.querySelector("b"));
const sayT = sec.querySelector("[data-h3d-t]"), sayB = sec.querySelector("[data-h3d-b]");
let sp = 0, last = -1, visible = false, t0 = performance.now(), prev = performance.now();
const size = () => {const r = cv.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, innerWidth < 700 ? 1.6 : 2); cv.width = Math.max(2, Math.round(r.width * d)); cv.height = Math.max(2, Math.round(r.height * d))};
const target = () => {const r = story.getBoundingClientRect(), top = parseFloat(getComputedStyle(stage).top) || 0; return clamp((top - r.top) / Math.max(1, r.height - stage.offsetHeight))};
const frame = now => {requestAnimationFrame(frame); const gap = Math.min(.25, (now - prev) / 1000), dt = Math.min(.05, gap); prev = now; if (!visible || sec.hidden) return;
  /* the phone catches up with the scroll in about half a second, at any frame rate */
  const t = (now - t0) / 1000, p = target(); sp += (p - sp) * (1 - Math.exp(-gap * 7.5));
  spring(dt); upd(sp, t); const PV = render(W); place(PV); pin(PV, W.labels); const k = stepOf(sp);
  rail.forEach((li, i) => li.classList.toggle("on", i <= k)); side.forEach((li, i) => li.classList.toggle("on", i === k)); bars.forEach((b, i) => b.style.width = (clamp((sp - S[i]) / (S[i + 1] - S[i])) * 100) + "%");
  if (k !== last) {last = k; sayT.textContent = steps[k][0]; sayB.textContent = steps[k][1]}};
sec.classList.add("is-3d"); view.hidden = false;
new ResizeObserver(size).observe(cv); size(); sp = target();
new IntersectionObserver(es => {visible = es[0].isIntersecting}, {rootMargin: "100px 0px"}).observe(story);
(document.fonts ? document.fonts.ready : Promise.resolve()).then(() => {tileT.up(); idT.up(); cardT.up(); backT.up(); UC.up(); if (GIFT) SHOTS.forEach(s => pic(s.src)); dirty = true; requestAnimationFrame(frame)});
})();
"""
