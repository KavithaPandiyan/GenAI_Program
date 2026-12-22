"""Look and feel for app.py: CSS (bigger fonts, soft colours, animations) and the animated farm banner.
Colours and fonts that Streamlit itself controls are in .streamlit/config.toml.
All pictures are drawn with SVG + CSS, so there are no image files to download.
"""
import math

CSS = """
<style>
/* ---------- general ---------- */
.block-container {padding-top: 4.2rem; max-width: 1150px;}
[data-testid="stChatMessageContent"] p, [data-testid="stChatMessageContent"] li {font-size: 1.08rem; line-height: 1.7;}
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {color: #23664A;}

/* ---------- chat bubbles ---------- */
.user-tag, .bot-tag {display: none;}
[data-testid="stChatMessage"] [data-testid="stElementContainer"]:has(.user-tag),
[data-testid="stChatMessage"] [data-testid="stElementContainer"]:has(.bot-tag) {display: none;}
[data-testid="stChatMessage"] {
  border-radius: 18px; padding: 1rem 1.2rem; margin-bottom: .8rem;
  box-shadow: 0 2px 10px rgba(46, 158, 107, .08);
  animation: rise .45s ease-out both;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]),
[data-testid="stChatMessage"]:has(.user-tag) {background: #EAF4FF; border: 1px solid #CFE3FA;}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]),
[data-testid="stChatMessage"]:has(.bot-tag) {background: #FFFFFF; border: 1px solid #D3E6CF; border-left: 5px solid #2E9E6B;}

/* ---------- sidebar sample buttons ---------- */
[data-testid="stSidebar"] .stButton button {
  background: #FFFFFF; border: 1px solid #CFE6C9; color: #1F3A2B; text-align: left;
  font-size: .95rem; transition: transform .15s ease, box-shadow .15s ease, background .15s ease;
}
[data-testid="stSidebar"] .stButton button:hover {
  transform: translateY(-2px); background: #F4FBF0; border-color: #2E9E6B;
  box-shadow: 0 4px 12px rgba(46, 158, 107, .18);
}

/* ---------- stat cards ---------- */
.stats {display: grid; grid-template-columns: repeat(3, 1fr); gap: .5rem; margin: .4rem 0 .6rem;}
.stat {background: #FFFFFF; border: 1px solid #D3E6CF; border-radius: 14px; padding: .55rem .3rem; text-align: center;
       animation: rise .5s ease-out both;}
.stat:nth-child(2) {animation-delay: .1s;} .stat:nth-child(3) {animation-delay: .2s;}
.stat b {display: block; font-size: 1.6rem; color: #23664A; line-height: 1.2;}
.stat span {font-size: .8rem; color: #5B7A66;}
.store-pill {display: inline-block; background: #E3F4EA; color: #1D6B47; border-radius: 999px;
             padding: .15rem .7rem; font-size: .85rem; font-weight: 600;}

/* ---------- welcome cards ---------- */
.welcome {display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin: 1.2rem 0 .5rem;}
.wcard {background: #FFFFFF; border: 1px solid #D3E6CF; border-radius: 18px; padding: 1.1rem 1.2rem;
        animation: rise .6s ease-out both; transition: transform .2s ease, box-shadow .2s ease;}
.wcard:hover {transform: translateY(-3px); box-shadow: 0 6px 18px rgba(46, 158, 107, .15);}
.wcard:nth-child(2) {animation-delay: .12s;} .wcard:nth-child(3) {animation-delay: .24s;}
.wcard .ico {font-size: 1.9rem;}
.wcard h4 {margin: .35rem 0 .2rem; color: #23664A; font-size: 1.1rem;}
.wcard p {margin: 0; color: #4A6656; font-size: .97rem; line-height: 1.5;}

/* ---------- hero banner ---------- */
.hero {position: relative; overflow: hidden; border-radius: 24px; margin-bottom: 1rem;
       background: linear-gradient(180deg, #DFF1FF 0%, #F3FAFF 55%, #FFF8E6 100%);
       border: 1px solid #D6E9F5; animation: rise .6s ease-out both;}
.hero svg {display: block; width: 100%; height: 250px;}
.hero-text {position: absolute; left: 2rem; top: 1.3rem; max-width: 64%; z-index: 2;}
.hero-title {margin: 0; font-size: 2.1rem; font-weight: 800; color: #1D5C40; line-height: 1.2;}
.hero-sub {margin: .4rem 0 0; font-size: 1.1rem; color: #3E6150;}
.hero-text .tags span {display: inline-block; margin: .6rem .35rem 0 0; padding: .2rem .7rem; border-radius: 999px;
                       background: rgba(255,255,255,.85); border: 1px solid #CFE6C9; font-size: .85rem; color: #23664A;}

/* animations inside the banner */
.sun {transform-origin: 590px 70px; animation: glow 4s ease-in-out infinite;}
.rays {transform-origin: 590px 70px; animation: spin 30s linear infinite;}
.cloud1 {animation: drift 38s linear infinite;}
.cloud2 {animation: drift 52s linear infinite; animation-delay: -20s;}
.crop {transform-box: fill-box; transform-origin: bottom center; animation: sway 3.2s ease-in-out infinite;}
.crop:nth-of-type(2n) {animation-delay: -1.1s;} .crop:nth-of-type(3n) {animation-delay: -2.2s;}
.bird {animation: fly 18s linear infinite;}

@keyframes rise  {from {opacity: 0; transform: translateY(12px);} to {opacity: 1; transform: none;}}
@keyframes glow  {0%,100% {transform: scale(1);} 50% {transform: scale(1.07);}}
@keyframes spin  {to {transform: rotate(360deg);}}
@keyframes drift {from {transform: translateX(-180px);} to {transform: translateX(900px);}}
@keyframes sway  {0%,100% {transform: rotate(-4deg);} 50% {transform: rotate(4deg);}}
@keyframes fly   {from {transform: translate(-60px, 10px);} 50% {transform: translate(400px, -8px);} to {transform: translate(860px, 6px);}}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {animation: none !important; transition: none !important;}
}
@media (max-width: 800px) {
  .hero-text {max-width: 90%;} .hero-title {font-size: 1.5rem;} .welcome {grid-template-columns: 1fr;}
}
</style>
"""


def _rays() -> str:
    """Twelve sun rays that slowly turn."""
    return "".join(
        f'<line x1="590" y1="70" x2="{590 + 62 * math.cos(a * math.pi / 6):.1f}" '
        f'y2="{70 + 62 * math.sin(a * math.pi / 6):.1f}" stroke="#FFD66B" stroke-width="3" '
        f'stroke-linecap="round" opacity=".7"/>'
        for a in range(12)
    )


def _crops() -> str:
    """A row of swaying paddy stalks along the bottom of the banner."""
    parts = []
    for i in range(34):
        x = 18 + i * 24 + (i % 3) * 4
        h = 34 + (i * 7) % 16
        parts.append(
            f'<g class="crop"><path d="M{x} 250 Q{x - 3} {250 - h / 2} {x + 2} {250 - h}" stroke="#4E9A3A" '
            f'stroke-width="3" fill="none" stroke-linecap="round"/>'
            f'<ellipse cx="{x + 3}" cy="{250 - h - 4}" rx="3.5" ry="8" fill="#E2B54A"/>'
            f'<path d="M{x} {250 - h / 3} q 10 -8 16 -4" stroke="#6DB34F" stroke-width="2.5" fill="none"/></g>'
        )
    return "".join(parts)


HERO = f"""
<div class="hero">
  <svg viewBox="0 0 860 250" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <g class="rays">
      {_rays()}
    </g>
    <circle class="sun" cx="590" cy="70" r="34" fill="#FFC93C"/>
    <g class="cloud1" opacity=".95"><ellipse cx="80" cy="42" rx="34" ry="14" fill="#fff"/>
      <ellipse cx="104" cy="34" rx="24" ry="14" fill="#fff"/><ellipse cx="58" cy="36" rx="18" ry="11" fill="#fff"/></g>
    <g class="cloud2" opacity=".85"><ellipse cx="60" cy="120" rx="26" ry="10" fill="#fff"/>
      <ellipse cx="78" cy="114" rx="18" ry="10" fill="#fff"/></g>
    <g class="bird"><path d="M0 165 q 6 -6 12 0 q 6 -6 12 0" stroke="#5B7A66" stroke-width="2" fill="none"/></g>
    <path d="M0 205 Q 200 178 430 198 T 860 190 L 860 250 L 0 250 Z" fill="#BFE3A6"/>
    <path d="M0 222 Q 260 202 520 218 T 860 214 L 860 250 L 0 250 Z" fill="#9ED17F"/>
    {_crops()}
  </svg>
  <div class="hero-text">
    <div class="hero-title">🌾 TN Farmer Schemes Assistant</div>
    <div class="hero-sub">Ask about Tamil Nadu Agriculture schemes in English or தமிழ்</div>
    <div class="tags"><span>🕸️ Knowledge Graph</span><span>🛡️ NeMo Guardrails</span><span>📊 DeepEval</span></div>
  </div>
</div>
"""

WELCOME = """
<div class="welcome">
  <div class="wcard"><div class="ico">🌱</div><h4>Crops & seeds</h4>
    <p>Which schemes cover paddy, pulses, oilseeds or give seeds?</p></div>
  <div class="wcard"><div class="ico">💰</div><h4>Subsidies & free items</h4>
    <p>What can a farmer get free of cost or at a subsidy?</p></div>
  <div class="wcard"><div class="ico">📝</div><h4>How to apply</h4>
    <p>Who to contact, which documents, and who is eligible.</p></div>
</div>
"""


def stats_html(stats: dict, kind: str) -> str:
    return (
        '<div class="stats">'
        f'<div class="stat"><b>{stats["schemes"]}</b><span>Schemes</span></div>'
        f'<div class="stat"><b>{stats["nodes"]}</b><span>Nodes</span></div>'
        f'<div class="stat"><b>{stats["relationships"]}</b><span>Links</span></div>'
        f'</div><span class="store-pill">● Stored in {kind}</span>'
    )