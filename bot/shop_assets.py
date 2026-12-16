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
/* the mark is a coin: copper, with a struck inner ring */
.brand__mark{position:relative;display:grid;place-items:center;width:38px;height:38px;flex:none;border-radius:50%;
  background:radial-gradient(circle at 35% 30%,#C9743F,var(--primary) 55%,#7A3A1A);color:#FFF6EC;
  font:700 13px/1 var(--f-text);letter-spacing:.04em;box-shadow:0 2px 6px -2px rgba(122,58,26,.6)}
.brand__mark::after{content:"";position:absolute;inset:3px;border-radius:50%;border:1px solid rgba(255,236,214,.55)}
.bar__end{display:flex;align-items:center;gap:8px}
.topnav{display:none}
.pill{display:inline-flex;align-items:center;gap:6px;height:40px;padding:0 14px;border-radius:var(--r-pill);
  border:1px solid var(--line-2);background:var(--surface);font:600 14px/1 var(--f-text);transition:border-color .15s}
.pill:hover{border-color:var(--primary)}
.pill .ic{width:18px;height:18px;color:var(--primary)}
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
.gicons{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px 8px;list-style:none;margin:0;padding:0}
.gicon{display:grid;justify-items:center;gap:8px;padding:4px 2px;border-radius:16px;text-align:center}
.gicon>span:last-child{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;
  font:600 13px/18px var(--f-text);color:var(--ink-2);transition:color .15s}
.gicon .app-ic{transition:transform .2s var(--ease),box-shadow .2s}
.gicon:hover .app-ic{transform:translateY(-2px);box-shadow:inset 0 0 0 1px rgba(255,255,255,.14),0 10px 18px -8px rgba(0,0,0,.8)}
.gicon:hover>span:last-child{color:var(--primary)}
.gicon:active .app-ic{transform:scale(.95)}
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
/* a balance code: a dashed ticket that leads to the account page */
.codecard{display:grid;grid-template-columns:auto 1fr auto;gap:14px;align-items:center;margin-top:34px;padding:16px 18px;
  border-radius:var(--r-card);background:var(--sunk);border:1.5px dashed var(--line-2);transition:border-color .15s,background-color .15s}
.codecard>.ic:first-child{width:26px;height:26px;color:var(--primary)}
.codecard span{display:grid}
.codecard b{font:700 16px/24px var(--f-text)}
.codecard small{color:var(--muted);font-size:13px;line-height:20px}
.codecard>.ic:last-child{width:18px;height:18px;color:var(--primary)}
.codecard:hover{border-color:var(--primary);background:var(--primary-tint)}
.foot{display:grid;justify-items:center;gap:10px;margin-top:36px;padding-top:22px;border-top:1px solid var(--line);
  text-align:center;color:var(--muted);font-size:14px;line-height:22px}
.foot a{color:var(--primary);font-weight:600}
.foot a:hover{text-decoration:underline;text-underline-offset:4px}
.foot nav{display:flex;flex-wrap:wrap;justify-content:center;gap:4px 20px;font-size:13px}
.foot nav a{color:var(--muted);font-weight:500}
.foot__mark{width:100%;margin-top:14px;overflow:hidden;text-align:center;line-height:0}
.foot__mark span{display:inline-block;white-space:nowrap;font:700 64px/1.1 var(--f-head);color:var(--line-2);user-select:none}
.foot__mark--latin span{letter-spacing:-.04em;line-height:.9}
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
.gcard__coin{width:56px;height:56px;border-radius:50%;display:grid;place-items:center;color:#3A2410;
  background:radial-gradient(circle at 35% 30%,#FFD58A,var(--gold) 60%,#C77F1A);box-shadow:inset 0 -3px 0 rgba(0,0,0,.16)}
.gcard__coin .ic{width:30px;height:30px}
.gcard__tick{position:absolute;top:8px;inset-inline-start:8px;display:grid;place-items:center;width:26px;height:26px;border-radius:50%;
  background:var(--primary);color:var(--on-primary);box-shadow:0 2px 8px -2px rgba(0,0,0,.6);
  opacity:0;transform:scale(.6);transition:opacity .18s,transform .18s var(--ease)}
.gcard__tick .ic{width:15px;height:15px}
.gcard__row{display:flex;align-items:center;justify-content:space-between;gap:6px;padding-inline:6px;min-width:0}
.gcard__name{flex:1;min-width:0;font:700 15px/22px var(--f-text);color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.gcard__chip{flex:none;display:inline-flex;align-items:center;gap:3px;padding:1px 8px 1px 7px;border-radius:var(--r-pill);
  background:var(--sunk);color:var(--ink-2);font:600 12px/20px var(--f-text)}
.gcard__chip .ic{width:12px;height:12px;color:var(--primary)}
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
/* the ID sheet: on the provider's games after «اشحن الحين», and in the cart to change an ID.
   Three quarters of a phone's height, the pack on top, the warning under the field */
.sheet--id .sheet__panel{height:75dvh;max-height:75dvh}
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
.buybar .btn--primary{padding:0 18px;white-space:nowrap;flex:none}
.buybar .iconbtn{width:52px;height:52px;border-radius:var(--r-btn);flex:none}
.plus-dot{position:absolute;top:6px;inset-inline-start:8px;width:16px;height:16px;border-radius:50%;background:var(--accent);color:var(--ink);
  font:700 13px/16px var(--f-num);text-align:center}
.buy .field input{scroll-margin-bottom:180px;scroll-margin-top:80px}
.page:has(.buybar){padding-bottom:0}

/* cart */
.lines{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.line{display:flex;gap:12px;justify-content:space-between;padding:14px 16px;border-radius:var(--r-card);background:var(--surface);
  border:1px solid var(--line);box-shadow:var(--shadow)}
.line--bad{border-color:var(--bad);box-shadow:0 0 0 3px var(--bad-bg)}
.line__main{display:grid;gap:2px;min-width:0}
.line__main b{font:600 16px/24px var(--f-text)}
.line__main small{color:var(--muted);font-size:13px;line-height:20px}
.line__main small.ok{color:var(--ok)}
.line__main small.bad{color:var(--bad);font-weight:600}
.line__end{display:grid;justify-items:end;align-content:space-between;gap:8px}
.line__end b{font:700 16px/24px var(--f-num);font-variant-numeric:tabular-nums;white-space:nowrap}
.x{display:grid;place-items:center;width:40px;height:40px;border-radius:10px;border:1px solid var(--line-2);background:var(--surface);color:var(--muted);
  cursor:pointer;transition:color .15s,border-color .15s,background-color .15s}
.x:hover{color:var(--bad);border-color:var(--bad);background:var(--bad-bg)}
.x .ic{width:16px;height:16px}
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
.or{display:flex;align-items:center;gap:10px;margin:2px 0;color:var(--muted);font-size:13px;line-height:20px}
.or::before,.or::after{content:"";flex:1;height:1px;background:var(--line)}
.code{letter-spacing:.5em;text-align:center;font:700 24px/1 var(--f-num)!important}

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
.ocard__hint{margin:10px 0 0;color:var(--muted);font-size:13px;line-height:20px}
.ocard--skip{opacity:.75;border-style:dashed}
.ocard--skip .ocard__head{justify-content:space-between}
/* a code is a ticket too: notched, on a copper perforated edge */
.codebox{position:relative;display:flex;align-items:center;gap:10px;margin-top:12px;padding:12px 16px;
  border:1.5px dashed color-mix(in srgb,var(--primary) 55%,transparent);border-radius:14px;background:var(--lit)}
.codebox::before,.codebox::after{content:"";position:absolute;top:50%;width:14px;height:14px;margin-top:-7px;border-radius:50%;
  background:var(--surface);border:1.5px dashed color-mix(in srgb,var(--primary) 55%,transparent)}
.codebox::before{inset-inline-start:-7.75px;clip-path:inset(0 0 0 50%)}
.codebox::after{inset-inline-end:-7.75px;clip-path:inset(0 50% 0 0)}
[dir=rtl] .codebox::before{clip-path:inset(0 50% 0 0)}
[dir=rtl] .codebox::after{clip-path:inset(0 0 0 50%)}
.codebox__label{flex:none;font-size:13px;color:var(--muted)}
.codebox b{flex:1;min-width:0;font:700 15px/22px var(--f-code);letter-spacing:.03em;white-space:pre-wrap;word-break:break-all;color:var(--ink)}
.copy{flex:none;display:inline-flex;align-items:center;gap:4px;height:38px;padding:0 13px;border:1px solid var(--line-2);
  border-radius:var(--r-pill);background:var(--surface);color:var(--ink);font:600 12px/1 var(--f-text);cursor:pointer;
  transition:border-color .15s,color .15s}
.copy:hover{border-color:var(--primary);color:var(--primary)}
.copy .ic{width:15px;height:15px}
.ocard__more{margin-top:10px}
.ocard__more summary{cursor:pointer;color:var(--muted);font-size:13px;line-height:18px;width:max-content}
.ocard__more summary:hover{color:var(--primary)}
.ocard__id{display:flex;align-items:center;gap:8px;margin-top:6px}
.ocard__id code{flex:1;min-width:0;font-size:12px;color:var(--muted);word-break:break-all}

/* receipt: the top is torn off the roll */
/* the receipt number: copy it, and until when anyone may check it (/v) */
.rnum{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:12px;align-items:center;margin:0 18px 18px;padding:12px 14px;
  border-radius:14px;background:var(--sunk);border:1.5px dashed var(--line-2)}
.rnum__ic{display:grid;place-items:center;width:38px;height:38px;border-radius:50%;background:var(--primary-tint);color:var(--primary)}
.rnum__ic .ic{width:19px;height:19px}
.rnum__t{display:grid;min-width:0}
.rnum__t small{color:var(--muted);font-size:13px;line-height:18px}
.rnum__t b{justify-self:start;font:700 19px/26px var(--f-num);letter-spacing:.04em;font-variant-numeric:tabular-nums}
.rnum__t em{font-style:normal;color:var(--ink-2);font-size:13px;line-height:20px}
.rnum__t em a{color:var(--primary);font-weight:600;text-decoration:underline;text-underline-offset:3px;white-space:nowrap}
.rnum__t em bdi{white-space:nowrap}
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
.rcpt__hero--wait .rcpt__check .ic{animation:spin 2.4s linear infinite}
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
/* top up with a code */
.redeem{padding:18px;border-radius:var(--r-card);background:var(--surface);border:1px solid var(--line);box-shadow:var(--shadow)}
.redeem .head{margin-bottom:4px}
.redeem__hint{margin:0 0 12px;font-size:14px;line-height:22px}
.redeem__row{display:flex;gap:8px}
.redeem__row input{flex:1;min-width:0;height:52px;padding:0 14px;border:1.5px dashed var(--line-2);border-radius:14px;
  background:var(--sunk);color:var(--ink);font:600 16px/1 var(--f-code);letter-spacing:.06em;text-transform:uppercase;transition:border-color .15s,background-color .15s}
.redeem__row input:focus{outline:none;border-style:solid;border-color:var(--primary);background:var(--surface)}
.redeem__row input::placeholder{color:#958373;letter-spacing:.03em}
.redeem__row .btn{flex:none;min-height:52px;padding:0 22px}
.redeem .form-error{margin-top:8px}

/* account: the wallet is a dark card with a copper edge */
.wallet-card{position:relative;overflow:hidden;display:grid;gap:4px;padding:22px;border-radius:22px;
  background:radial-gradient(130% 120% at 0% 0%,#4F3727,#271D16 60%);color:#FBF3E8;box-shadow:inset 0 0 0 1px rgba(226,150,95,.3),0 18px 34px -18px rgba(0,0,0,.9)}
.wallet-card::before{content:"";position:absolute;inset:6px;border-radius:17px;border:1px solid rgba(214,150,103,.35);pointer-events:none}
.wallet-card::after{content:"";position:absolute;width:190px;height:190px;border-radius:50%;inset-inline-end:-60px;top:-70px;
  background:radial-gradient(circle at 40% 40%,#D9884F,#A5522A 55%,transparent 72%);opacity:.55}
.wallet-card>*{position:relative;z-index:1}
.wallet-card__label{opacity:.8;font-size:14px;display:flex;gap:6px;align-items:center}
.wallet-card__label .ic{width:18px;height:18px;color:#E6A374}
.wallet-card b{font:700 38px/48px var(--f-num);font-variant-numeric:tabular-nums;letter-spacing:-.01em}
.wallet-card small{opacity:.72;font-size:13px;line-height:20px}
.wallet-card .btn{margin-top:14px;justify-self:start}
.wallet-card .btn--primary{background:#E08A4C;border-color:#E08A4C;color:#2A1E16;box-shadow:none}
.wallet-card .btn--primary:hover{background:#EFA06A;border-color:#EFA06A}
.acct{display:grid;gap:18px}
.acct .redeem{margin-top:0}
.acct-links{display:grid;gap:10px;margin-top:24px}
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

/* home: how an order travels. With script, the card pins and the scroll draws the route,
   moves the coin and fills the ticket; without it, the card shows the finished order. */
.howto{--ink-bg:#211913;--leg:#E89A5E;position:relative;margin-top:34px}
.howto__pin{display:grid;grid-template-columns:minmax(0,1fr);gap:16px;align-content:center;padding:20px;border-radius:24px;overflow:hidden;color:#FBF3E8;
  background:radial-gradient(110% 70% at 100% 0%,#4A3426,var(--ink-bg) 62%);
  box-shadow:inset 0 0 0 1px rgba(226,150,95,.3),0 22px 40px -24px rgba(0,0,0,.9)}
.howto__copy{display:contents}
.howto__top{order:1;display:flex;align-items:center;justify-content:space-between;gap:12px}
.howto__top h2{font-size:22px;line-height:30px;color:#FFF8F1}
.howto__bars{display:flex;gap:5px;flex:none}
.howto__bars i{width:18px;height:4px;border-radius:2px;background:rgba(251,243,232,.18);transition:background-color .3s var(--ease)}
.howto__bars i.on{background:var(--leg)}
.howto__say{order:2;min-height:48px;font-size:15px;line-height:24px;color:rgba(251,243,232,.8)}
.howto__say b{color:#FFF8F1;font-weight:700}
.howto__map{order:3;position:relative;justify-self:center;width:min(100%,max(180px,(100svh - var(--bar-h) - var(--tabbar) - 430px)*1.5));aspect-ratio:3/2}
.howto__map svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.howto__ghost path{fill:none;stroke:rgba(251,243,232,.16);stroke-width:2;stroke-dasharray:2 6;stroke-linecap:round}
.howto__legs path{fill:none;stroke:var(--leg);stroke-width:3;stroke-linecap:round;stroke-dasharray:1 1;stroke-dashoffset:0}
.howto__dots circle{fill:var(--ink-bg);stroke:rgba(251,243,232,.3);stroke-width:2;transition:fill .3s var(--ease),stroke .3s var(--ease)}
.howto__dots circle.on{fill:var(--gold);stroke:#FFD58A}
.howto__coin circle:first-child{fill:var(--gold);stroke:#FFD58A;stroke-width:1.5;filter:drop-shadow(0 4px 8px rgba(0,0,0,.5))}
.howto__coin circle:last-child{fill:none;stroke:rgba(90,52,16,.5);stroke-width:1.5}
.howto__stop{position:absolute;transform:translateX(-50%);white-space:nowrap;font:600 13px/18px var(--f-text);color:rgba(251,243,232,.5);transition:color .3s var(--ease)}
.howto__stop.on{color:rgba(251,243,232,.85)}
.howto__stop.now{color:#FFF8F1}
.howto__prize{position:absolute;left:51.7%;top:46.5%;transform:translate(-50%,-50%);display:grid;justify-items:center;transition:opacity .4s var(--ease)}
.howto__prize.idle{opacity:.4}
.howto__count{display:flex;font:700 40px/1 var(--f-num);font-variant-numeric:tabular-nums lining-nums;letter-spacing:-.02em;color:#FFF8F1}
.howto__count span:first-child{color:var(--leg)}
.howto__prize small{margin-top:6px;font:600 14px/18px var(--f-text);color:rgba(251,243,232,.72)}
.howto__prize>.ic{width:44px;height:44px;color:var(--gold)}
.howto__ticket{order:4;display:grid;padding:12px 16px 8px;border-radius:18px;background:#2D241D;color:var(--ink);box-shadow:inset 0 0 0 1px rgba(226,150,95,.18)}
.howto__game{position:relative;display:flex;align-items:center;gap:10px;padding-bottom:12px;margin-bottom:4px;border-bottom:1.5px dashed var(--line-2)}
.howto__game::before,.howto__game::after{content:"";position:absolute;bottom:calc(var(--notch)*-1 - .75px);width:calc(var(--notch)*2);height:calc(var(--notch)*2);
  border-radius:50%;background:var(--ink-bg)}
.howto__game::before{left:calc(-16px - var(--notch))}
.howto__game::after{right:calc(-16px - var(--notch))}
.howto__game b{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font:700 15px/22px var(--f-text)}
.howto__game small{flex:none;padding:3px 10px;border-radius:var(--r-pill);background:var(--sunk);color:var(--muted);font:600 13px/18px var(--f-text)}
.howto__row{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:34px;font-size:14px;line-height:20px}
.howto__row>span{color:var(--muted)}
.howto__row>b{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:700;transition:opacity .35s var(--ease),transform .35s var(--ease)}
.howto__state{display:inline-flex;align-items:center;gap:4px;padding:2px 10px;border-radius:var(--r-pill);background:var(--ok-bg);color:var(--ok);font-size:13px}
.howto__state .ic{width:15px;height:15px}
.howto__state.wait{background:var(--warn-bg);color:var(--warn)}
.howto__state.wait .ic{display:none}
.howto.is-live{height:300svh}
.howto.is-live .howto__pin{position:sticky;top:calc(var(--bar-h) + 8px);height:calc(100svh - var(--bar-h) - var(--tabbar) - env(safe-area-inset-bottom) - 16px)}
.howto.is-live .howto__row:not(.on)>b{opacity:0;transform:translateY(4px)}
.howto.is-live .howto__row:not(.on)>span{opacity:.55}
@media (max-height:720px){
  .howto__pin{gap:12px;padding:16px}
  .howto__map{width:min(100%,max(180px,(100svh - var(--bar-h) - var(--tabbar) - 380px)*1.5))}
  .howto__ticket{padding:10px 14px 6px}
  .howto__game{padding-bottom:10px}
  .howto__game::before{left:calc(-14px - var(--notch))}
  .howto__game::after{right:calc(-14px - var(--notch))}
  .howto__row{min-height:29px}
}
@media (max-height:620px){.howto__say{display:none}}

/* wider phones and tablets */
.narrow .packs{grid-template-columns:repeat(2,1fr)!important}
@media (min-width:600px){
  .packs{grid-template-columns:repeat(3,1fr)}
  .buybar{margin-inline:0;border-radius:var(--r-card) var(--r-card) 0 0;border:1px solid var(--line);border-bottom:0}
}
@media (min-width:720px){.tiles{grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}}

/* desktop: the header carries the links, the page uses the width */
@media (min-width:960px){
  :root{--wrap:1120px;--tabbar:0px}
  body{padding-bottom:0}
  .tabbar{display:none}
  .bar__in{height:70px}
  .topnav{display:flex;gap:4px;margin-inline-start:28px;margin-inline-end:auto}
  .topnav a{display:inline-flex;align-items:center;height:40px;padding:0 14px;border-radius:var(--r-pill);color:var(--ink-2);
    font:600 15px/1 var(--f-text);transition:color .15s,background-color .15s}
  .topnav a:hover{color:var(--ink);background:var(--sunk)}
  .topnav a[aria-current=page]{color:var(--primary);background:var(--primary-tint)}
  .page{padding-top:28px;padding-bottom:64px}
  .page__title{font-size:34px;line-height:46px;margin-bottom:24px}
  .tiles{grid-template-columns:repeat(6,minmax(0,1fr));gap:18px}
  .page>.search{max-width:560px}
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
  .gicons{grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:22px 12px}
  .gicons .app-ic{width:76px;height:76px}
  .shelves{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 40px}
  .shelves>li:not([hidden])~li{margin-top:0;padding-top:0;border-top:0}
  .shelves>li{padding:22px 0;border-bottom:1px solid var(--line)}
  .shelf__row{flex-wrap:wrap;margin:16px 0 0;padding:0;overflow:visible}
  .tk{width:calc((100% - 30px)/4)}
  .codecard{max-width:560px;margin-inline:auto}
  :root{--bar-h:70px}
  .howto{margin-top:48px}
  .howto.is-live{height:340svh}
  .howto__pin{grid-template-columns:minmax(0,400px) minmax(0,1fr);gap:0 56px;align-items:center;padding:36px 44px;
    background:radial-gradient(80% 120% at 0% 0%,#4A3527,var(--ink-bg) 60%)}
  .howto__copy{display:grid;gap:18px;align-content:center}
  .howto__top h2{font-size:30px;line-height:40px}
  .howto__say{font-size:17px;line-height:28px;min-height:56px}
  .howto__map{width:min(100%,max(300px,(100svh - var(--bar-h) - 150px)*1.5))}
  .howto__count{font-size:64px}
  .howto__prize small{font-size:16px}
  .howto__stop{font-size:15px;line-height:20px}
  .howto__ticket{padding:16px 20px 10px}
  .howto__game::before{left:calc(-20px - var(--notch))}
  .howto__game::after{right:calc(-20px - var(--notch))}
  .howto__row{font-size:15px;min-height:38px}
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
  /* cart: the lines, and the payment beside them */
  .cart-grid{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:28px;align-items:start}
  .cart-grid .checkout{margin-top:0;position:sticky;top:94px}
  .ocards--grid{grid-template-columns:repeat(2,minmax(0,1fr));align-items:start}
  .more-orders{max-width:360px;margin-inline:auto}
  .acct{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:24px;align-items:start}
  .acct .redeem{margin-top:0}
  .toast{bottom:32px}
}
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
      var none = document.querySelector("[data-search-empty]");
      if (none) none.hidden = !q || !!document.querySelector("[data-searchable] li:not([hidden])");
      document.querySelectorAll("[data-search-hide]").forEach(function (el) { el.hidden = !!q; });
    });
  });

  // home: «كذا يوصلك الشحن». The card pins while the visitor scrolls past it, and the
  // scroll draws the route leg by leg, rides the coin, lights the stations and fills the
  // ticket. The page itself scrolls normally; this only reads where the card is.
  var howto = document.querySelector("[data-howto]");
  if (howto) {
    var hPin = howto.querySelector(".howto__pin");
    var hLegs = [].slice.call(howto.querySelectorAll(".howto__legs path"));
    var hDots = [].slice.call(howto.querySelectorAll("[data-dot]"));
    var hStops = [].slice.call(howto.querySelectorAll("[data-stop]"));
    var hBars = [].slice.call(howto.querySelectorAll("[data-bar]"));
    var hRows = [].slice.call(howto.querySelectorAll("[data-row]"));
    var hCoin = howto.querySelector(".howto__coin");
    var hCount = howto.querySelector("[data-count]"), hPrize = howto.querySelector(".howto__prize");
    var hState = howto.querySelector("[data-state]");
    var hStateText = howto.querySelector("[data-state-text]");
    var hDone = hStateText ? hStateText.textContent : "";
    var hSayT = howto.querySelector("[data-say-t]"), hSayB = howto.querySelector("[data-say-b]");
    var hSteps = [];
    try { hSteps = JSON.parse(howto.getAttribute("data-steps") || "[]"); } catch (e) {}
    var hTotal = hCount ? +hCount.getAttribute("data-count") : 0;
    var hLens = hLegs.map(function (l) { return l.getTotalLength(); });
    var clamp = function (v) { return v < 0 ? 0 : v > 1 ? 1 : v; };
    var ease = function (t) { return 1 - Math.pow(1 - t, 3); };
    // 0.00–0.06  arrive: the first station is lit, the ticket shows the pack
    // 0.06–0.88  three legs draw one after another (pick → details → pay → delivered);
    //            the counter in the middle fills on the last leg
    // 0.88–1.00  hold on the finished order before the card leaves
    var WIN = [0.06, 0.88];
    var hStep = -1, hLast = -1, hQueued = false;
    var render = function () {
      hQueued = false;
      if (howto.hidden) return;
      var r = howto.getBoundingClientRect(), vh = window.innerHeight;
      if (r.bottom < -50 || r.top > vh + 50) return;
      var top = parseFloat(getComputedStyle(hPin).top) || 0;
      var p = clamp((top - r.top) / Math.max(1, r.height - hPin.offsetHeight));
      if (Math.abs(p - hLast) < 0.0002) return;
      hLast = p;
      var u = clamp((p - WIN[0]) / (WIN[1] - WIN[0])) * hLegs.length;
      var at = Math.min(hLegs.length - 1, Math.floor(u));
      hLegs.forEach(function (path, i) {
        var k = ease(clamp(u - i));
        path.style.strokeDashoffset = String(1 - k);
        if (i === at) {
          var pt = path.getPointAtLength(hLens[i] * k);
          hCoin.setAttribute("transform", "translate(" + pt.x.toFixed(1) + " " + pt.y.toFixed(1) + ")");
        }
      });
      if (hCount) hCount.textContent = String(Math.round(ease(clamp(u - 2)) * hTotal));
      if (hPrize) hPrize.classList.toggle("idle", u < 2);
      var step = u >= hLegs.length - 0.02 ? hLegs.length : Math.floor(u + 0.02);
      if (step === hStep) return;
      hStep = step;
      hDots.forEach(function (d, i) { d.classList.toggle("on", i <= step); });
      hStops.forEach(function (s, i) { s.classList.toggle("on", i <= step); s.classList.toggle("now", i === step); });
      hBars.forEach(function (b, i) { b.classList.toggle("on", i <= step); });
      hRows.forEach(function (row, i) { row.classList.toggle("on", i <= Math.max(step, 0) || (i === 3 && step >= 2)); });
      if (hState) {
        var done = step >= hLegs.length;
        hState.classList.toggle("wait", !done);
        hStateText.textContent = done ? hDone : "قيد التنفيذ";
      }
      var say = hSteps[Math.min(step, hSteps.length - 1)];
      if (say) { hSayT.textContent = say.t; hSayB.textContent = say.b; }
    };
    var queue = function () { if (!hQueued) { hQueued = true; requestAnimationFrame(render); } };
    howto.classList.add("is-live");
    window.addEventListener("scroll", queue, { passive: true });
    window.addEventListener("resize", function () { hLast = -1; queue(); });
    render();
  }

  // the store's name across the foot of the home page, sized to fit its width exactly
  var mark = document.querySelector("[data-fit]");
  if (mark && window.ResizeObserver) {
    var fit = function () {
      var box = mark.parentElement;
      mark.style.fontSize = "100px";
      var natural = mark.offsetWidth;
      if (natural > 0) mark.style.fontSize = Math.min(220, (100 * box.clientWidth) / natural) + "px";
    };
    fit();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
    new ResizeObserver(fit).observe(mark.parentElement);
  }

  // game page: pick a package, fill the ID, buy or add to the cart
  var buy = document.querySelector("[data-buy]");
  if (buy) {
    var err = buy.querySelector("[data-error]"), fieldsBox = buy.querySelector("[data-fields-box]");
    var qtyBox = buy.querySelector("[data-qty]"), priceEl = document.querySelector("[data-price]");
    var selName = document.querySelector("[data-sel-name]"), card = buy.querySelector("[data-buy-card]"), go = "buy", timer;
    var shape = function (p) { return p.dataset.fields + "|" + p.dataset.delivery; };
    var qtyStep = buy.querySelector("[data-qty-step]");
    var fit = function (p) {  // the wording and the card for this pack's kind (a top-up, a code, a service)
      document.querySelectorAll("[data-show-for]").forEach(function (el) { el.hidden = el.dataset.showFor !== p.dataset.delivery; });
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
        var pid = i === 0 && p.dataset.delivery === "id";  // the provider's player ID; the owner's fields keep their own words
        html += '<label class="field"><span>' + esc(l) + '</span><input name="f' + i + '" required maxlength="120" autocomplete="off" dir="auto"' +
          (pid ? ' inputmode="numeric"' : "") + ' placeholder="' + esc(pid ? "مثال: 5123456789" : l) + '" value="' + esc(old[i] || "") + '"></label>';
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
      if (shape(p) !== fieldsBox.dataset.current || p.dataset.kind !== "one" || qtyBox.dataset.kind !== "one") {
        drawFields(p); fieldsBox.dataset.current = shape(p); qtyBox.dataset.kind = p.dataset.kind;
      }
      fit(p);
      if (history.replaceState) history.replaceState(null, "", "/i/" + p.value);
    };
    buy.addEventListener("change", function (e) { if (e.target.name === "pid") { err.textContent = ""; select(e.target); } });
    buy.addEventListener("click", function (e) { var b = e.target.closest("button[name=go]"); if (b) go = b.value; });
    // the provider's games ask for the ID in a sheet (three quarters of a phone) after the
    // pack is picked: «اشحن الحين» or the cart opens it, its own button finishes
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
      if (!p) { toast("اختر الباقة أول."); return; }
      go = btn.value; isGo.value = go;
      isGo.innerHTML = go === "buy" ? BOLT + "متابعة للدفع" : BAG + "أضف للسلة";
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
        if (!b || (!fieldsBox.querySelector("input") && (qtyBox.hidden || !card.contains(qtyBox)))) return;  // nothing to type: straight on
        e.preventDefault(); openI(b);
      });
      isheet.addEventListener("click", function (e) { if (e.target.closest("[data-isheet-close]")) closeI(); });
      document.addEventListener("keydown", function (e) {
        if (isheet.hidden) return;
        if (e.key === "Escape") { closeI(); return; }
        if (e.key !== "Tab") return;  // keep the keyboard inside the sheet while it is open
        var f = [].slice.call(isheet.querySelectorAll("button, input, select")).filter(function (x) { return !x.disabled && x.offsetParent; });
        var first = f[0], last = f[f.length - 1], at = document.activeElement;
        if (e.shiftKey && (at === first || at === isheet.querySelector(".sheet__panel"))) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && at === last) { e.preventDefault(); first.focus(); }
      });
    }
    buy.addEventListener("submit", function (e) {
      e.preventDefault(); err.textContent = "";
      var it = item();
      if (!it.pid) { fail("اختر الباقة أول."); return; }
      for (var i = 0; i < it.values.length; i++) {
        if (!it.values[i]) {
          var p0 = picked(), label = JSON.parse(p0.dataset.fields || "[]")[i] || "";
          fail(i === 0 && p0.dataset.delivery === "id" ? "اكتب ايدي اللاعب." : "عبّ خانة «" + label + "».");
          buy.elements["f" + i].focus(); return;
        }
      }
      var q = buy.elements.qty;
      if (q.type === "number" && (it.qty < +q.min || it.qty > +q.max)) { fail("الكمية من " + q.min + " إلى " + q.max + "."); return; }
      var c = load();
      if (c.length >= 10) { fail("السلة ممتلئة (10 منتجات)."); return; }
      var chosen = picked();
      if (chosen && chosen.dataset.stock !== undefined) {  // codes left of this product
        var have = c.reduce(function (n, x) { return n + (x.pid === it.pid ? x.qty : 0); }, 0);
        if (have + it.qty > +chosen.dataset.stock) {
          fail(+chosen.dataset.stock > have ? "الكمية المتوفرة " + chosen.dataset.stock + " فقط."
                                            : "أضفت كل الكمية المتوفرة (" + chosen.dataset.stock + ")."); return;
        }
      }
      c.push(it); save(c);
      try { sessionStorage.removeItem(CHECKOUT); } catch (e2) {}
      if (go === "buy") location.href = "/cart"; else { closeI(); toast("انضاف للسلة ✓"); }
    });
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
      errC.textContent = hasErr ? "عدّل أو احذف المنتجات المعلّمة بالأحمر." : "";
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
        html += '<label class="field"><span>' + esc(lab) + '</span><input name="v' + j + '" required maxlength="120" autocomplete="off" dir="auto"' +
          (num ? ' inputmode="numeric"' : "") + ' placeholder="' + esc(num ? "مثال: 5123456789" : lab) + '" value="' + esc(it.values[j] || "") + '"></label>';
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
        if (!v) { esErr.textContent = "عبّ خانة «" + inputs[j].previousElementSibling.textContent + "»."; inputs[j].focus(); return; }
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
