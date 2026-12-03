"""Stylesheet and script of the web store, served as /s/app.css and /s/app.js.
Kept as Python strings so the store ships inside the bot with nothing to build."""

APP_CSS = r"""
:root{--bg:#F5F6FA;--ink:#12131A;--muted:#5d6070;--line:#E6E8F0;--card:#fff;--pri:#5B3DF5;--pri-rgb:91 61 245;
--ok:#047857;--bad:#B42318;--warn:#B45309;--ease:cubic-bezier(.16,1,.3,1);--ease-d:cubic-bezier(.32,.72,0,1);
--pad:16px;--wrap:min(100% - 2*var(--pad),1100px);--shadow:0 1px 0 rgb(18 19 26/.03),0 10px 28px -16px rgb(18 19 26/.22)}
@media(min-width:750px){:root{--pad:32px}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:400 16px/1.6 Almarai,system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;padding-bottom:calc(96px + env(safe-area-inset-bottom))}
a{color:inherit}
img{max-width:100%;display:block}
button,input,select{font:inherit;color:inherit}
[hidden]{display:none!important}
.ic{width:1em;height:1em;flex:none}
[dir=rtl] .flip{transform:scaleX(-1)}
.wrap{width:var(--wrap);margin-inline:auto}
.scroll{scrollbar-width:none;overscroll-behavior-x:contain}
.scroll::-webkit-scrollbar{display:none}
ul{list-style:none;margin:0;padding:0}
.muted{color:var(--muted)}
.mono{font-family:ui-monospace,Menlo,Consolas,monospace;word-break:break-all}
/* header */
.bar{position:sticky;top:0;z-index:30;background:rgb(255 255 255/.92);-webkit-backdrop-filter:saturate(1.6) blur(14px);backdrop-filter:saturate(1.6) blur(14px);border-bottom:1px solid var(--line)}
.bar__in{display:flex;align-items:center;justify-content:space-between;gap:12px;height:60px}
.brand{display:flex;align-items:center;gap:10px;font-weight:800;font-size:1.1rem;text-decoration:none}
.brand__mark{display:grid;place-items:center;width:36px;height:36px;border-radius:12px;background:linear-gradient(150deg,#8B5CF6,var(--pri));color:#fff;font-size:20px}
.bar__end{display:flex;align-items:center;gap:8px}
.wallet,.signin{display:inline-flex;align-items:center;gap:6px;min-height:40px;padding-inline:12px;border-radius:999px;background:rgb(var(--pri-rgb)/.1);color:var(--pri);font-weight:800;font-size:.9rem;text-decoration:none}
.wallet .ic,.signin .ic{font-size:18px}
.cartbtn{position:relative;display:grid;place-items:center;width:42px;height:42px;border-radius:999px;background:var(--card);border:1px solid var(--line);font-size:21px;text-decoration:none}
.count{position:absolute;top:-4px;inset-inline-start:-4px;display:grid;place-items:center;min-width:19px;height:19px;padding-inline:5px;border-radius:999px;background:#E11D48;color:#fff;font-size:.68rem;font-weight:800}
/* tab bar */
.tabbar{position:fixed;z-index:30;inset-inline:12px;bottom:calc(10px + env(safe-area-inset-bottom));display:grid;grid-template-columns:repeat(5,minmax(0,1fr));height:66px;padding:6px;border-radius:22px;background:rgb(255 255 255/.94);-webkit-backdrop-filter:saturate(1.6) blur(14px);backdrop-filter:saturate(1.6) blur(14px);border:1px solid var(--line);box-shadow:0 16px 36px -14px rgb(18 19 26/.35)}
@media(min-width:750px){.tabbar{inset-inline:auto;left:50%;transform:translateX(-50%);width:520px}}
.tab{position:relative;display:grid;place-items:center;align-content:center;gap:3px;border-radius:16px;color:var(--muted);font-size:.74rem;font-weight:700;text-decoration:none}
.tab .ic{font-size:23px}
.tab[aria-current=page]{color:var(--pri);background:rgb(var(--pri-rgb)/.1)}
.tab .count{top:2px;inset-inline-start:50%}
/* hero */
.hero{padding-block:16px 4px}
.hero__greet{margin:0;color:var(--muted)}
.hero__title{margin:0 0 14px;font-weight:800;font-size:clamp(1.6rem,6.4vw,2.5rem);line-height:1.15}
.search{display:flex;align-items:center;gap:10px;height:52px;padding-inline:18px;border-radius:999px;background:var(--card);border:1px solid var(--line);box-shadow:var(--shadow);color:var(--muted);font-size:20px}
.search input{flex:1;min-width:0;height:100%;border:0;background:none;outline:none;font-size:1rem;color:var(--ink)}
.search:focus-within{border-color:var(--pri);box-shadow:0 0 0 4px rgb(var(--pri-rgb)/.18)}
.chips{display:flex;gap:8px;overflow-x:auto;padding-block:14px 4px;margin-inline:calc(-1*var(--pad));padding-inline:var(--pad);scroll-snap-type:x proximity}
.chip{--c:var(--pri);display:inline-flex;align-items:center;gap:8px;min-height:44px;padding-inline:6px 16px;border-radius:999px;background:var(--card);border:1px solid var(--line);font-size:.9rem;font-weight:700;text-decoration:none;white-space:nowrap;scroll-snap-align:start}
.chip__ic{display:grid;place-items:center;width:32px;height:32px;border-radius:999px;background:color-mix(in srgb,var(--c) 14%,transparent);color:var(--c);font-size:18px}
.promos-wrap{margin-top:14px}
.promos{display:grid;grid-auto-flow:column;grid-auto-columns:min(86%,460px);gap:12px;overflow-x:auto;scroll-snap-type:x mandatory;margin-inline:calc(-1*var(--pad));padding:4px var(--pad) 8px;scroll-padding-inline:var(--pad)}
@media(min-width:990px){.promos{grid-auto-columns:calc((100% - 2*var(--pad) - 24px)/3)}}
.promos>li{display:grid}
.promo{position:relative;isolation:isolate;overflow:hidden;display:flex;flex-direction:column;aspect-ratio:460/400;padding:20px;border-radius:24px;color:#fff;text-decoration:none;background:linear-gradient(165deg,var(--p1),var(--p2) 72%);scroll-snap-align:start}
.promo::before{content:"";position:absolute;inset:auto -20% -45% auto;width:80%;aspect-ratio:1;border-radius:50%;background:rgb(255 255 255/.1);z-index:-1}
.promo__img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;z-index:-2}
.promo__badge{align-self:flex-start;display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border-radius:999px;background:rgb(255 255 255/.22);font-size:.8rem;font-weight:700}
.promo__art{position:absolute;top:12%;inset-inline-end:7%;display:grid;place-items:center;width:27%;aspect-ratio:1;border-radius:28%;background:rgb(255 255 255/.16);box-shadow:inset 0 0 0 1px rgb(255 255 255/.25);font-size:clamp(2.4rem,11vw,3.6rem);rotate:-8deg}
.promo__body{margin-top:auto;display:grid;gap:6px;max-width:78%}
[dir=auto],.promo__title,.deal__title,.title,.pcard__name,.line__main b,.order__top b{text-align:match-parent}
.promo__title{font-weight:800;font-size:clamp(1.4rem,6vw,1.9rem);line-height:1.15;unicode-bidi:plaintext}
.promo__sub{color:rgb(255 255 255/.92)}
.promo__cta{justify-self:start;display:inline-flex;align-items:center;gap:6px;min-height:44px;margin-top:8px;padding-inline:18px;border-radius:999px;background:#fff;color:var(--p2);font-size:.9rem;font-weight:800}
.dots{display:flex;justify-content:center;gap:2px}
.dot{display:grid;place-items:center;width:28px;height:28px;padding:0;border:0;background:none;cursor:pointer}
.dot::before{content:"";width:7px;height:7px;border-radius:999px;background:rgb(18 19 26/.22)}
.dot[aria-current=true]::before{width:22px;background:var(--pri)}
/* sections */
.sec{padding-block:18px}
.head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:12px}
.title{display:flex;align-items:center;gap:8px;margin:0;font-weight:800;font-size:1.25rem;line-height:1.2;unicode-bidi:plaintext}
.title .ic{font-size:1.35rem;color:var(--pri)}
.more{display:inline-flex;align-items:center;gap:2px;min-height:44px;font-size:.88rem;font-weight:700;color:var(--pri);text-decoration:none;white-space:nowrap}
.page{padding-block:18px}
.page__title{margin:0 0 12px;font-weight:800;font-size:1.6rem;line-height:1.2}
.narrow{max-width:460px}
/* games */
.games{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:18px 10px}
@media(min-width:750px){.games{grid-template-columns:repeat(6,minmax(0,1fr))}}
@media(min-width:990px){.games{grid-template-columns:repeat(8,minmax(0,1fr))}}
.games--page{margin-top:16px}
.game{display:grid;justify-items:center;gap:8px;text-align:center;text-decoration:none}
.tile{display:grid;place-items:center;width:100%;max-width:80px;aspect-ratio:1;overflow:hidden;border-radius:24%;background:linear-gradient(150deg,var(--g1),var(--g2));color:#fff;font-size:32px;box-shadow:0 12px 22px -14px var(--g2),inset 0 0 0 1px rgb(255 255 255/.18)}
.tile img{width:100%;height:100%;object-fit:cover}
.tile--lg{width:72px;font-size:34px}
.game__name{font-size:.8rem;font-weight:700;line-height:1.3;overflow-wrap:anywhere}
/* product cards */
.deals{display:grid;grid-auto-flow:column;grid-auto-columns:min(44%,210px);gap:12px;overflow-x:auto;scroll-snap-type:x mandatory;margin-inline:calc(-1*var(--pad));padding:4px var(--pad) 14px;scroll-padding-inline:var(--pad)}
.deals--grid{grid-auto-flow:row;grid-template-columns:repeat(2,minmax(0,1fr));overflow:visible;margin:0;padding:0}
@media(min-width:750px){.deals--grid{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(min-width:990px){.deals{grid-auto-columns:calc((100% - 2*var(--pad) - 48px)/5)}}
.deal{display:grid;align-content:start;gap:10px;height:100%;padding:8px 8px 12px;border-radius:20px;background:var(--card);border:1px solid var(--line);box-shadow:var(--shadow);text-decoration:none;scroll-snap-align:start}
.deal__media{display:grid;place-items:center;aspect-ratio:1;overflow:hidden;border-radius:14px;background:linear-gradient(150deg,var(--g1),var(--g2));color:#fff;font-size:44px}
.deal__media img{width:100%;height:100%;object-fit:cover}
.deal__title{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:2.7em;padding-inline:4px;font-size:.9rem;font-weight:700;line-height:1.35;unicode-bidi:plaintext}
.deal__row{display:flex;align-items:center;justify-content:space-between;gap:8px;padding-inline:4px}
.deal__price{font-weight:800;color:var(--pri);font-size:.95rem}
.deal__go{display:grid;place-items:center;width:34px;height:34px;border-radius:12px;background:var(--pri);color:#fff;font-size:18px}
.cat-head{display:flex;align-items:center;gap:14px;margin-bottom:18px}
.cat-head .page__title{margin:0}
/* trust */
.trust{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
@media(min-width:750px){.trust{grid-template-columns:repeat(4,minmax(0,1fr))}}
.trust li{--t:var(--pri);display:grid;gap:6px;padding:16px;border-radius:20px;background:var(--card);border:1px solid var(--line)}
.trust__ic{display:grid;place-items:center;width:44px;height:44px;border-radius:14px;background:color-mix(in srgb,var(--t) 14%,transparent);color:var(--t);font-size:24px}
.trust b{font-size:.95rem}
.trust span:last-child{font-size:.84rem;color:var(--muted);line-height:1.5}
/* product page */
.back{display:inline-flex;align-items:center;gap:4px;min-height:44px;color:var(--pri);font-weight:700;text-decoration:none}
.pcard{display:flex;align-items:center;gap:16px;padding:16px;border-radius:24px;background:var(--card);border:1px solid var(--line);box-shadow:var(--shadow)}
.pcard__media{display:grid;place-items:center;flex:none;width:96px;aspect-ratio:1;overflow:hidden;border-radius:22px;background:linear-gradient(150deg,var(--g1),var(--g2));color:#fff;font-size:46px}
.pcard__media img{width:100%;height:100%;object-fit:cover}
.pcard__name{margin:0 0 6px;font-size:1.3rem;font-weight:800;line-height:1.3;unicode-bidi:plaintext}
.pcard__price{margin:0;font-size:1.35rem;font-weight:800;color:var(--pri)}
.buy{display:grid;gap:14px;margin-top:18px}
.field{display:grid;gap:6px;font-weight:700;font-size:.92rem}
.field input,.field select{width:100%;height:52px;padding-inline:16px;border-radius:14px;border:1px solid var(--line);background:var(--card);font-size:1rem;font-weight:400;outline:none}
.field input:focus,.field select:focus{border-color:var(--pri);box-shadow:0 0 0 4px rgb(var(--pri-rgb)/.18)}
.field .code{letter-spacing:.5em;text-align:center;font-size:1.4rem;font-weight:800}
.buy__actions{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.hint{display:flex;align-items:center;gap:6px;margin:0;font-size:.82rem;color:var(--muted)}
.form-error{margin:0;min-height:1.2em;color:var(--bad);font-weight:700;font-size:.9rem}
/* buttons */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:52px;padding-inline:20px;border-radius:999px;border:1px solid var(--line);background:var(--card);font-weight:800;font-size:.95rem;text-decoration:none;cursor:pointer}
.btn .ic{font-size:20px}
.btn--primary{background:var(--pri);border-color:var(--pri);color:#fff}
.btn--ghost{background:none;border-color:transparent;color:var(--muted)}
.btn--block{width:100%}
.btn:disabled{opacity:.55;cursor:not-allowed}
.btn.busy{pointer-events:none;opacity:.8}
.icon-btn{display:grid;place-items:center;width:40px;height:40px;border-radius:12px;border:1px solid var(--line);background:var(--card);color:var(--bad);font-size:18px;cursor:pointer}
/* cart */
.lines{display:grid;gap:10px}
.line{display:flex;justify-content:space-between;gap:12px;padding:14px;border-radius:18px;background:var(--card);border:1px solid var(--line)}
.line--bad{border-color:var(--bad)}
.line__main{display:grid;gap:4px;min-width:0}
.line__main b{unicode-bidi:plaintext}
.line__main small{color:var(--muted);overflow-wrap:anywhere}
.line__main small.ok{color:var(--ok);font-weight:700}
.line__main small.bad{color:var(--bad);font-weight:700}
.line__end{display:grid;justify-items:end;align-content:space-between;gap:8px;flex:none}
.line__end b{color:var(--pri)}
.checkout{display:grid;gap:12px;margin-top:16px;padding:16px;border-radius:22px;background:var(--card);border:1px solid var(--line);box-shadow:var(--shadow)}
.sum{display:flex;justify-content:space-between;font-size:1.1rem}
.sum b{font-weight:800}
.sum--muted{font-size:.95rem;color:var(--muted)}
.pay{display:grid;gap:8px;margin:0;padding:0;border:0}
.pay legend{margin-bottom:8px;font-weight:800}
.pay__opt{display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:16px;border:1px solid var(--line);cursor:pointer}
.pay__opt:has(input:checked){border-color:var(--pri);background:rgb(var(--pri-rgb)/.06)}
.pay__opt:has(input:disabled){opacity:.55;cursor:not-allowed}
.pay__opt input{accent-color:var(--pri);width:20px;height:20px}
.pay__opt span:last-child{display:grid}
.pay__opt small{color:var(--muted)}
.pay__ic{display:grid;place-items:center;width:40px;height:40px;border-radius:12px;background:rgb(var(--pri-rgb)/.1);color:var(--pri);font-size:22px}
/* auth, account, orders */
.auth{display:grid;justify-items:stretch;gap:12px;margin-top:12px;padding:22px;border-radius:24px;background:var(--card);border:1px solid var(--line);box-shadow:var(--shadow);text-align:center}
.auth form{display:grid;gap:12px;text-align:start}
.auth__ic{justify-self:center;display:grid;place-items:center;width:64px;height:64px;border-radius:22px;background:linear-gradient(150deg,#8B5CF6,var(--pri));color:#fff;font-size:30px}
.balance{display:grid;gap:6px;padding:20px;border-radius:24px;color:#fff;background:linear-gradient(150deg,#8B5CF6,#3B1FB8)}
.balance>span{display:flex;align-items:center;gap:6px;opacity:.9}
.balance b{font-size:2rem;font-weight:800}
.balance small{opacity:.85}
.balance .btn{margin-top:8px;background:#fff;color:#3B1FB8;border-color:#fff}
.ledger{display:grid;gap:8px}
.ledger li{display:grid;grid-template-columns:1fr auto;gap:2px 12px;padding:12px 14px;border-radius:16px;background:var(--card);border:1px solid var(--line)}
.ledger small{grid-column:1/-1;color:var(--muted);font-size:.78rem}
.ledger .plus{color:var(--ok)}.ledger .minus{color:var(--bad)}
.orders{display:grid;gap:10px}
.order{padding:14px;border-radius:18px;background:var(--card);border:1px solid var(--line)}
.order__top{display:flex;justify-content:space-between;align-items:flex-start;gap:10px}
.order__top b{unicode-bidi:plaintext}
.order__meta{display:flex;justify-content:space-between;margin-top:6px;color:var(--muted);font-size:.85rem}
.order details{margin-top:8px}
.order summary{cursor:pointer;color:var(--pri);font-weight:700;font-size:.88rem}
.order dl{display:grid;gap:6px;margin:8px 0 0}
.order dl div{display:grid;grid-template-columns:auto 1fr;gap:10px}
.order dt{color:var(--muted);font-size:.85rem}.order dd{margin:0;font-size:.88rem}
.badge{flex:none;padding:4px 10px;border-radius:999px;font-size:.78rem;font-weight:800;white-space:nowrap}
.badge--ok{background:#D1FAE5;color:#065F46}.badge--bad{background:#FEE2E2;color:#991B1B}.badge--wait{background:#FEF3C7;color:#92400E}
.empty{display:grid;justify-items:center;gap:10px;padding:36px 16px;text-align:center;color:var(--muted)}
.empty .ic{font-size:44px;color:var(--pri)}
.skeleton{height:120px;border-radius:18px;background:linear-gradient(90deg,#eceef4,#f7f8fb,#eceef4);background-size:200% 100%}
.toast{position:fixed;z-index:40;left:50%;bottom:calc(92px + env(safe-area-inset-bottom));transform:translate(-50%,20px);padding:12px 18px;border-radius:999px;background:var(--ink);color:#fff;font-weight:700;opacity:0;pointer-events:none}
.toast.on{opacity:1;transform:translate(-50%,0)}
:focus-visible{outline:2px solid var(--pri);outline-offset:2px}
@media(prefers-reduced-motion:no-preference){
.btn,.chip,.deal,.tab,.game .tile,.promo,.cartbtn,.icon-btn,.pay__opt,.dot::before{transition:scale .14s var(--ease),translate .3s var(--ease),background-color .2s var(--ease),color .2s var(--ease),width .3s var(--ease),box-shadow .25s var(--ease),border-color .2s var(--ease)}
.toast{transition:opacity .25s var(--ease),transform .3s var(--ease)}
.btn:active,.chip:active,.cartbtn:active,.icon-btn:active{scale:.95}
.tab:active,.dot:active::before{scale:.9}
.deal:active,.promo:active{scale:.97}
.game:active .tile{scale:.88;rotate:-6deg}
@media(hover:hover){.game:hover .tile,.deal:hover{translate:0 -4px}.deal:hover{box-shadow:0 18px 34px -18px rgb(var(--pri-rgb)/.55)}}
.hero>*{animation:rise .6s var(--ease) both}
.hero>:nth-child(2){animation-delay:60ms}.hero>:nth-child(3){animation-delay:120ms}.hero>:nth-child(4){animation-delay:180ms}.hero>:nth-child(5){animation-delay:240ms}
.games>li{animation:pop .55s var(--ease) both;animation-delay:calc(150ms + var(--i,0)*40ms)}
.promo__art{animation:float 3.6s ease-in-out infinite alternate}
.page>*{animation:rise .5s var(--ease) both}
.skeleton{animation:shimmer 1.2s linear infinite}
.spin-ic{animation:pulse 1.2s ease-in-out infinite}
@supports(animation-timeline:view()){
.promo{animation:snap linear both;animation-timeline:view(inline)}
.sec{view-timeline:--sec block}
.deals>li{animation:flip linear both;animation-timeline:--sec;animation-range:entry 10% cover 40%;transform-origin:50% 100%}
.trust li,.order{animation:rise linear both;animation-timeline:view();animation-range:entry 0% entry 80%}
}}
.deals{perspective:900px}
@keyframes rise{from{opacity:0;translate:0 18px}}
@keyframes pop{from{opacity:0;scale:.6;translate:0 12px}70%{scale:1.06}}
@keyframes float{from{translate:0 4px;rotate:-10deg}to{translate:0 -8px;rotate:-4deg}}
@keyframes snap{0%,100%{scale:.92;opacity:.75}50%{scale:1;opacity:1}}
@keyframes flip{from{opacity:0;transform:rotateY(-70deg)}}
@keyframes shimmer{to{background-position:-200% 0}}
@keyframes pulse{50%{scale:1.08}}
/* ---------- battle-royale look for PUBG categories (original artwork) ---------- */
.br{--sand:#d9c48f;--olive:#3d4b3a;--night:#0c1a22;--gold:#f2a900}
.br-hero{position:relative;isolation:isolate;overflow:hidden;min-height:440px;display:flex;align-items:flex-end;color:#fff;
background:radial-gradient(120% 70% at 70% 0%,#24485a 0%,transparent 60%),linear-gradient(180deg,#0c1a22 0%,#17303a 45%,#2f3f2c 78%,#4c5a3a 100%)}
.br-hero::after{content:"";position:absolute;inset:auto 0 0 0;height:38%;z-index:-1;background:linear-gradient(180deg,transparent,rgb(12 26 34/.85))}
.br-hero__img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;z-index:-3;opacity:.55}
.br-map{position:absolute;inset:0;z-index:-2;background-image:linear-gradient(rgb(255 255 255/.06) 1px,transparent 1px),linear-gradient(90deg,rgb(255 255 255/.06) 1px,transparent 1px);background-size:44px 44px}
.br-zone{position:absolute;inset:0;width:100%;height:100%}
.br-zone__outer{fill:none;stroke:#fff;stroke-opacity:.35;stroke-width:2;stroke-dasharray:6 8}
.br-zone__safe{fill:rgb(56 189 248/.10);stroke:#7dd3fc;stroke-opacity:.8;stroke-width:2.5;transform-origin:250px 170px}
.br-path{fill:none;stroke:#f2a900;stroke-opacity:.6;stroke-width:2;stroke-dasharray:4 10}
.br-plane{position:absolute;top:9%;right:-40%;width:min(46vw,240px);filter:drop-shadow(0 10px 12px rgb(0 0 0/.35))}
.br-drop{position:absolute;top:22%;left:12%;display:grid;justify-items:center;width:min(26vw,130px);transform-origin:50% 0}
.br-chute{width:100%}
.br-drop__crate{width:70%;margin-top:-6px;filter:drop-shadow(0 8px 10px rgb(0 0 0/.4))}
.br-soldier{position:absolute;bottom:0;left:-4%;width:min(40vw,210px);opacity:.9;z-index:-1;filter:drop-shadow(0 0 30px rgb(0 0 0/.5))}
.br-coin{position:absolute;display:block;width:var(--s,46px);aspect-ratio:1;perspective:400px}
.br-coin__in{position:relative;display:block;width:100%;height:100%;transform-style:preserve-3d}
.br-coin__face{position:absolute;inset:0;display:grid;place-items:center;border-radius:50%;backface-visibility:hidden;font-weight:800;font-size:calc(var(--s,46px)*.3);color:#4a2d00;
background:radial-gradient(circle at 32% 28%,rgb(255 255 255/.65),transparent 32%),radial-gradient(circle,#ffd45c 0 55%,#e59a00 56% 62%,#ffd45c 63% 100%);box-shadow:inset 0 0 0 2px #c98500,0 0 18px rgb(242 169 0/.45)}
.br-coin__face--back{transform:rotateY(180deg)}
.br-coin--a{--s:54px;top:20%;right:30%}.br-coin--b{--s:38px;top:44%;right:12%}.br-coin--c{--s:30px;top:12%;left:44%}
.br-hero__text{position:relative;padding-block:120px 26px;text-align:start}
.br-back{display:inline-flex;align-items:center;gap:4px;min-height:40px;color:#fde68a;font-weight:700;text-decoration:none}
.br-hero__title{margin:0;font-size:clamp(2rem,8vw,3.2rem);font-weight:800;line-height:1.05;text-shadow:0 6px 30px rgb(0 0 0/.5);unicode-bidi:plaintext;text-align:match-parent}
.br-hero__sub{max-width:64%;margin:8px 0 14px;color:rgb(255 255 255/.88);text-shadow:0 2px 10px rgb(0 0 0/.6)}
@media(min-width:750px){.br-hero__sub{max-width:420px}}
.br-stats{display:flex;flex-wrap:wrap;gap:8px}
.br-stats li{display:inline-flex;align-items:center;gap:6px;padding:8px 12px;border-radius:999px;background:rgb(255 255 255/.12);border:1px solid rgb(255 255 255/.18);font-size:.82rem;font-weight:700}
.br-stats .ic{color:var(--gold);font-size:16px}
.br-body{padding-block:22px}
.br-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;perspective:1000px}
@media(min-width:750px){.br-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(min-width:990px){.br-grid{grid-template-columns:repeat(4,minmax(0,1fr))}}
.br-card{--t1:#4b5563;--t2:#1f2937;--tg:#9ca3af;position:relative;isolation:isolate;overflow:hidden;display:grid;justify-items:center;gap:4px;padding:14px 12px 12px;border-radius:20px;color:#fff;text-decoration:none;text-align:center;
background:radial-gradient(120% 70% at 50% 0%,color-mix(in srgb,var(--tg) 45%,transparent),transparent 65%),linear-gradient(170deg,var(--t1),var(--t2));box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--tg) 55%,transparent),0 14px 30px -18px var(--t2);
transform:rotateX(calc(var(--ry,0)*-8deg)) rotateY(calc(var(--rx,0)*8deg));transform-style:preserve-3d}
.br-card--common{--t1:#4d5b48;--t2:#273024;--tg:#a3b899}
.br-card--rare{--t1:#1d5a85;--t2:#0e2a44;--tg:#5ab0f0}
.br-card--epic{--t1:#5b2a9a;--t2:#24104a;--tg:#b58cff}
.br-card--legendary{--t1:#a86400;--t2:#4a2a00;--tg:#ffcf4a}
.br-card__tier{justify-self:start;padding:3px 9px;border-radius:999px;background:rgb(0 0 0/.3);color:var(--tg);font-size:.7rem;font-weight:800}
.br-card__art{position:relative;display:grid;place-items:center;width:78%;margin-block:2px 4px;transform:translateZ(30px)}
.br-card__crate{width:100%;filter:drop-shadow(0 10px 12px rgb(0 0 0/.45))}
.br-coin--card{--s:34px;top:-6%;left:-4%}
.br-card__amount{font-size:1.9rem;font-weight:800;line-height:1;letter-spacing:-.01em;text-shadow:0 2px 12px rgb(0 0 0/.4)}
.br-card__amount--text{font-size:1.05rem;line-height:1.3}
.br-card__unit{margin-top:-4px;color:var(--tg);font-weight:800;font-size:.8rem;letter-spacing:.2em}
.br-card__name{font-size:.78rem;color:rgb(255 255 255/.7)}
.br-card__foot{display:flex;align-items:center;justify-content:space-between;gap:6px;width:100%;margin-top:6px;padding-top:10px;border-top:1px dashed rgb(255 255 255/.2)}
.br-card__foot b{font-size:.86rem;white-space:nowrap}
.br-card__cta{display:inline-flex;align-items:center;gap:2px;padding:6px 9px;border-radius:999px;background:var(--gold);color:#2a1a00;font-weight:800;font-size:.78rem;white-space:nowrap}
.br-card__shine{position:absolute;inset:0;z-index:-1;background:linear-gradient(115deg,transparent 35%,rgb(255 255 255/.18) 50%,transparent 65%);background-size:250% 100%;background-position:120% 0}
.page--br .pcard{background:linear-gradient(170deg,#2f3f2c,#0c1a22);color:#fff;border-color:#3d4b3a}
.page--br .pcard__price{color:#fde68a}
.page--br .btn--primary{background:linear-gradient(180deg,#ffc83a,#f2a900);color:#2a1a00;box-shadow:0 10px 24px -12px #f2a900}
.br-pmedia{position:relative;display:grid;place-items:center;width:100%;height:100%}
.br-pmedia__crate{width:80%}
.br-coin--p{--s:30px;top:4%;left:4%}
@media(prefers-reduced-motion:no-preference){
.br-plane{animation:br-fly 11s linear infinite}
.br-drop{animation:br-fall 2.4s var(--ease-d) .4s both,br-sway 3.2s ease-in-out 2.8s infinite alternate}
.br-zone__safe{animation:br-zone 9s ease-in-out infinite alternate}
.br-path{animation:br-dash 2.4s linear infinite}
.br-coin__in{animation:br-spin 5s linear infinite}
.br-coin--a{animation:br-float 4s ease-in-out infinite alternate}
.br-coin--b{animation:br-float 3.4s ease-in-out -1s infinite alternate}
.br-coin--c{animation:br-float 4.6s ease-in-out -2s infinite alternate}
.br-soldier{animation:br-rise .9s var(--ease) .2s both,br-breathe 4s ease-in-out 1.2s infinite alternate}
.br-hero__text>*{animation:rise .6s var(--ease) both}
.br-hero__text>:nth-child(2){animation-delay:.15s}.br-hero__text>:nth-child(3){animation-delay:.25s}.br-hero__text>:nth-child(4){animation-delay:.35s}
.br-grid>li{animation:br-drop-in .7s var(--ease) both;animation-delay:calc(.15s + var(--i,0)*70ms)}
.br-card{transition:transform .3s var(--ease),scale .14s var(--ease),box-shadow .3s var(--ease)}
.br-card:active{scale:.96}
.br-card__shine{transition:background-position .9s var(--ease)}
@media(hover:hover){.br-card:hover .br-card__shine{background-position:-20% 0}.br-card:hover{box-shadow:inset 0 0 0 1px var(--tg),0 22px 40px -18px var(--tg)}}
.br-card--legendary{animation:br-glow 2.6s ease-in-out infinite alternate}
}
@keyframes br-fly{from{translate:0 0}to{translate:-180vw 40px}}
@keyframes br-fall{from{translate:0 -260px;opacity:0}to{translate:0 0;opacity:1}}
@keyframes br-sway{from{rotate:-4deg}to{rotate:4deg}}
@keyframes br-zone{from{scale:1}to{scale:.62}}
@keyframes br-dash{to{stroke-dashoffset:-28}}
@keyframes br-spin{to{transform:rotateY(360deg)}}
@keyframes br-float{from{translate:0 6px}to{translate:0 -10px}}
@keyframes br-rise{from{translate:0 40px;opacity:0}}
@keyframes br-breathe{to{translate:0 -4px}}
@keyframes br-drop-in{from{opacity:0;translate:0 -40px;rotate:-6deg}60%{translate:0 6px;rotate:2deg}}
@keyframes br-glow{to{box-shadow:inset 0 0 0 1px var(--tg),0 0 28px -4px var(--tg)}}
"""

APP_JS = r"""
(function () {
  "use strict";
  var KEY = "tr_cart_v1", CHECKOUT = "tr_checkout";
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)");

  function load() {
    try { var c = JSON.parse(localStorage.getItem(KEY) || "[]"); return Array.isArray(c) ? c : []; }
    catch (e) { return []; }
  }
  function save(c) {
    try { localStorage.setItem(KEY, JSON.stringify(c)); } catch (e) {}
    badge();
  }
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

  // search on home / games
  document.querySelectorAll("[data-search-input]").forEach(function (input) {
    input.addEventListener("input", function () {
      var q = input.value.trim().toLowerCase();
      document.querySelectorAll("[data-searchable] [data-search]").forEach(function (el) {
        var li = el.closest("li");
        if (li) li.hidden = !!q && el.getAttribute("data-search").toLowerCase().indexOf(q) === -1;
      });
      document.querySelectorAll("[data-searchable] .sec").forEach(function (sec) {
        sec.hidden = !sec.querySelector("li:not([hidden])");
      });
    });
  });

  // promo carousel dots
  document.querySelectorAll("[data-carousel]").forEach(function (c) {
    var track = c.querySelector("[data-track]");
    var dots = [].slice.call(c.querySelectorAll("[data-dot]"));
    var slides = track ? [].slice.call(track.children) : [];
    if (!track || slides.length < 2 || dots.length !== slides.length || !("IntersectionObserver" in window)) return;
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        var i = slides.indexOf(e.target);
        dots.forEach(function (d, j) { d.setAttribute("aria-current", j === i ? "true" : "false"); });
      });
    }, { root: track, threshold: 0.6 });
    slides.forEach(function (s) { io.observe(s); });
    dots.forEach(function (d, i) {
      d.addEventListener("click", function () {
        var s = slides[i];
        track.scrollTo({ left: s.offsetLeft - (track.clientWidth - s.clientWidth) / 2, behavior: reduce.matches ? "auto" : "smooth" });
      });
    });
  });

  // product page
  var buy = document.querySelector("[data-buy]");
  if (buy) {
    var priceEl = document.querySelector("[data-price]"), err = buy.querySelector("[data-error]");
    var qtyEl = buy.elements.qty, timer, go = "add";
    var item = function () {
      var values = [];
      for (var i = 0; buy.elements["f" + i]; i++) values.push(buy.elements["f" + i].value.trim());
      return { pid: +buy.dataset.pid, qty: parseInt(qtyEl.value, 10) || 1, values: values };
    };
    var reprice = function () {
      clearTimeout(timer);
      timer = setTimeout(function () {
        var it = item();
        var probe = { pid: it.pid, qty: it.qty, values: it.values.map(function () { return "0"; }) };
        api("/api/quote", { items: [probe], names: false }).then(function (d) {
          if (d.lines && d.lines[0] && priceEl) priceEl.textContent = d.lines[0].total_text;
        });
      }, 350);
    };
    if (qtyEl && qtyEl.type !== "hidden") { qtyEl.addEventListener("input", reprice); qtyEl.addEventListener("change", reprice); }
    buy.addEventListener("click", function (e) { var b = e.target.closest("button[name=go]"); if (b) go = b.value; });
    buy.addEventListener("submit", function (e) {
      e.preventDefault(); err.textContent = "";
      var it = item();
      for (var i = 0; i < it.values.length; i++) {
        if (!it.values[i]) { err.textContent = "أكمل البيانات المطلوبة."; buy.elements["f" + i].focus(); return; }
      }
      if (qtyEl.type === "number" && (it.qty < +qtyEl.min || it.qty > +qtyEl.max)) {
        err.textContent = "الكمية من " + qtyEl.min + " إلى " + qtyEl.max + "."; return;
      }
      var c = load();
      if (c.length >= 10) { err.textContent = "السلة ممتلئة (10 منتجات)."; return; }
      c.push(it); save(c);
      try { sessionStorage.removeItem(CHECKOUT); } catch (e2) {}
      if (go === "buy") location.href = "/cart"; else toast("انضاف للسلة ✓");
    });
  }

  // cart
  var cartEl = document.querySelector("[data-cart]");
  if (cartEl) {
    var body = cartEl.querySelector("[data-cart-body]"), box = cartEl.querySelector("[data-checkout]");
    var errC = box.querySelector("[data-error]"), payBtn = box.querySelector("[data-pay-btn]");
    var loginBtn = box.querySelector("[data-login-btn]");
    var signed = cartEl.dataset.signedIn === "1", cardOn = cartEl.dataset.card === "1", quote = null;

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
        html += '</div><div class="line__end"><b>' + (l ? esc(l.total_text) : "") +
          '</b><button type="button" class="icon-btn" data-remove="' + i + '" aria-label="حذف">✕</button></div></li>';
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
        var min = parseFloat(cartEl.dataset.min) || 0, pay = enough ? total : total - Math.max(bal, 0);
        var note = !cardOn ? "غير متاح حالياً" :
          (!enough && bal > 0 ? "نستخدم رصيدك وتدفع الباقي " + pay.toFixed(2) : "تدفع " + pay.toFixed(2) + " بالبطاقة");
        if (cardOn && pay < min) note += " (أقل دفعة " + min.toFixed(2) + "، والزيادة تبقى في محفظتك)";
        box.querySelector("[data-card-note]").textContent = note;
        wallet.checked = enough; card.checked = !enough && cardOn;
      }
      payBtn.disabled = hasErr;
      errC.textContent = hasErr ? "عدّل أو احذف المنتجات المعلّمة بالأحمر." : "";
    };
    var render = function () {
      var c = load();
      if (!c.length) {
        body.innerHTML = '<div class="empty"><p>سلتك فاضية.</p><a class="btn btn--primary" href="/">تسوّق الآن</a></div>';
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
          save([]);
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

  // sign in
  var auth = document.querySelector("[data-login]");
  if (auth) {
    var f1 = auth.querySelector("[data-step=id]"), f2 = auth.querySelector("[data-step=code]"), tg = "";
    var send = function (btn) {
      var target = f2.hidden ? f1.querySelector("[data-error]") : f2.querySelector("[data-error]");
      target.textContent = "";
      tg = f1.elements.tg.value.trim();
      if (!/^[0-9٠-٩]{5,15}$/.test(tg)) { target.textContent = "اكتب ايدي تيليجرام أرقام فقط."; return; }
      btn.disabled = true;
      api("/api/login/start", { telegram_id: tg }).then(function (d) {
        btn.disabled = false;
        if (d.ok) { f1.hidden = true; f2.hidden = false; f2.elements.code.focus(); toast("أرسلنا الكود في تيليجرام"); }
        else target.textContent = d.error || "تعذّر الإرسال.";
      });
    };
    f1.addEventListener("submit", function (e) { e.preventDefault(); send(f1.querySelector("button")); });
    auth.querySelector("[data-resend]").addEventListener("click", function (e) { send(e.currentTarget); });
    f2.addEventListener("submit", function (e) {
      e.preventDefault();
      var er = f2.querySelector("[data-error]"), b = f2.querySelector("button[type=submit]");
      er.textContent = "";
      var code = f2.elements.code.value.trim();
      if (!/^[0-9٠-٩]{6}$/.test(code)) { er.textContent = "الكود 6 أرقام."; return; }
      b.disabled = true;
      api("/api/login/verify", { telegram_id: tg, code: code }).then(function (d) {
        b.disabled = false;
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
        if (n < 60) setTimeout(poll, 2000);
        else w.querySelector("[data-wait-text]").textContent = "التنفيذ أخذ وقت أطول من العادة. تابع طلباتك هنا أو في البوت.";
      });
    };
    poll();
  }
  // 3D tilt of the supply-crate cards (fine pointers only)
  var fine = window.matchMedia("(hover: hover) and (pointer: fine)");
  document.querySelectorAll("[data-tilt]").forEach(function (el) {
    var frame = 0;
    el.addEventListener("pointermove", function (e) {
      if (reduce.matches || !fine.matches) return;
      var r = el.getBoundingClientRect();
      var x = ((e.clientX - r.left) / r.width) * 2 - 1, y = ((e.clientY - r.top) / r.height) * 2 - 1;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(function () { el.style.setProperty("--rx", x.toFixed(3)); el.style.setProperty("--ry", y.toFixed(3)); });
    });
    el.addEventListener("pointerleave", function () { cancelAnimationFrame(frame); el.style.setProperty("--rx", "0"); el.style.setProperty("--ry", "0"); });
  });
})();
"""
