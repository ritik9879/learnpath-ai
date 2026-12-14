CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown { font-family: 'Inter', system-ui, sans-serif; }
.block-container { padding-top: 2rem; max-width: 1200px; }
.lp-hero { background: linear-gradient(135deg,#1b2350 0%,#3a1f78 55%,#7C5CFF 120%); border-radius: 20px;
  padding: 2.2rem 2.4rem; margin-bottom: 1.4rem; border: 1px solid rgba(255,255,255,.08); }
.lp-hero h1 { margin: 0 0 .4rem 0; font-size: 2.2rem; font-weight: 800; letter-spacing: -.02em; }
.lp-hero p { margin: 0; color: #c9d1f5; font-size: 1.05rem; max-width: 760px; }
.lp-card { background: #131A30; border: 1px solid rgba(255,255,255,.07); border-radius: 16px; padding: 1.1rem 1.25rem; height: 100%; }
.lp-card h4 { margin: 0 0 .3rem 0; font-size: .8rem; text-transform: uppercase; letter-spacing: .08em; color: #8f9bc7; font-weight: 600; }
.lp-card .big { font-size: 1.9rem; font-weight: 800; color: #fff; line-height: 1.1; }
.lp-card .sub { color: #8f9bc7; font-size: .85rem; margin-top: .2rem; }
.lp-res { background: #131A30; border: 1px solid rgba(255,255,255,.07); border-radius: 14px; padding: .9rem 1.1rem; margin-bottom: .7rem; }
.lp-res a { color: #A99BFF; text-decoration: none; font-weight: 600; }
.lp-res a:hover { text-decoration: underline; }
.lp-res .meta { color: #8f9bc7; font-size: .8rem; margin-top: .25rem; }
.lp-res .desc { color: #c4cbe8; font-size: .88rem; margin-top: .35rem; }
.lp-pill { display:inline-block; padding: .12rem .6rem; border-radius: 999px; font-size: .72rem; font-weight: 700; margin-right:.4rem; }
.lp-yt { background: rgba(255,80,80,.15); color:#ff8a8a; } .lp-gd { background: rgba(80,200,120,.15); color:#6fe3a0; } .lp-nt { background: rgba(200,200,255,.15); color:#dfe3ff; }
.lp-ok { color:#6fe3a0; font-weight:700; } .lp-bad { color:#ff8a8a; font-weight:700; } .lp-warn { color:#ffd166; font-weight:700; } .lp-mute { color:#8f9bc7; }
.stButton > button[kind="primary"] { background: linear-gradient(135deg,#7C5CFF,#4F8CFF); border: 0; font-weight: 700; padding: .7rem 1.4rem; border-radius: 12px; }
section[data-testid="stSidebar"] { border-right: 1px solid rgba(255,255,255,.06); }
</style>
"""
