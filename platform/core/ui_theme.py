"""Thème UI partagé (palette océan, typo scientifique, composants HTML).

Toutes les pages appellent `apply_theme()` en haut. Les helpers
`hero()`, `kpi_grid()`, `module_card()`, `page_header()` et `footer()`
retournent du HTML rendu via `st.markdown(..., unsafe_allow_html=True)`.

Palette dérivée d'un design system "océan profond / monitoring" :
- bleu nuit `#0B2540` pour la sidebar
- cyan océan `#0EA5E9` pour la primaire interactive
- ambre `#F59E0B` pour les anomalies / appels à l'action
- divergent RdBu pour les rasters d'anomalies (cf. core.viz)
"""

from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st


_LOGO_PATH = Path(__file__).resolve().parents[1] / "assets" / "crts_logo.png"
try:
    _LOGO_B64 = base64.b64encode(_LOGO_PATH.read_bytes()).decode("ascii")
except FileNotFoundError:
    _LOGO_B64 = ""

PALETTE = {
    "navy": "#0B2540",
    "navy_soft": "#13315C",
    "ocean": "#0EA5E9",
    "deep": "#1E40AF",
    "sky": "#3B82F6",
    "amber": "#F59E0B",
    "coral": "#DC2626",
    "cool": "#2563EB",
    "bg": "#F8FAFC",
    "bg_soft": "#EFF6FF",
    "card": "#FFFFFF",
    "text": "#0F172A",
    "muted": "#475569",
    "border": "#E2E8F0",
    "success": "#10B981",
}

_FONT_LINK = (
    "https://fonts.googleapis.com/css2?"
    "family=Fira+Code:wght@400;500;600&"
    "family=Fira+Sans:wght@300;400;500;600;700&display=swap"
)

# Icônes SVG (24x24, stroke=currentColor) — feather/lucide style.
ICONS = {
    "wave": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M2 12c2-3 4-3 6 0s4 3 6 0 4-3 6 0"/>'
        '<path d="M2 18c2-3 4-3 6 0s4 3 6 0 4-3 6 0"/></svg>'
    ),
    "thermometer": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/></svg>'
    ),
    "chart": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 3v18h18"/><path d="M7 14l4-4 4 4 5-5"/></svg>'
    ),
    "calendar": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="4" width="18" height="18" rx="2" ry="2"/>'
        '<line x1="16" y1="2" x2="16" y2="6"/>'
        '<line x1="8" y1="2" x2="8" y2="6"/>'
        '<line x1="3" y1="10" x2="21" y2="10"/></svg>'
    ),
    "globe": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="10"/>'
        '<line x1="2" y1="12" x2="22" y2="12"/>'
        '<path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>'
    ),
    "activity": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>'
    ),
    "layers": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<polygon points="12 2 2 7 12 12 22 7 12 2"/>'
        '<polyline points="2 17 12 22 22 17"/>'
        '<polyline points="2 12 12 17 22 12"/></svg>'
    ),
    "database": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<ellipse cx="12" cy="5" rx="9" ry="3"/>'
        '<path d="M3 5v6c0 1.66 4 3 9 3s9-1.34 9-3V5"/>'
        '<path d="M3 11v6c0 1.66 4 3 9 3s9-1.34 9-3v-6"/></svg>'
    ),
    "check": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="20 6 9 17 4 12"/></svg>'
    ),
    "missing": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="10"/>'
        '<line x1="12" y1="8" x2="12" y2="12"/>'
        '<line x1="12" y1="16" x2="12.01" y2="16"/></svg>'
    ),
}


_CSS = f"""
<style>
@import url('{_FONT_LINK}');

:root {{
    --crts-logo: url("data:image/png;base64,{_LOGO_B64}");
}}

html, body, [class*="css"], .stApp, .stMarkdown, .stTextInput, .stRadio,
.stSelectbox, .stDateInput, .stSlider, .stButton {{
    font-family: 'Fira Sans', 'Inter', system-ui, -apple-system, sans-serif !important;
}}
code, kbd, pre, .stCode {{
    font-family: 'Fira Code', 'JetBrains Mono', monospace !important;
}}

/* ---- Fond général animé (ambiance océan) ---- */
.stApp {{
    background-color: {PALETTE["bg"]};
    background-image:
        radial-gradient(1100px 600px at 10% 0%, rgba(14,165,233,0.18), transparent 60%),
        radial-gradient(900px 520px at 90% 10%, rgba(30,64,175,0.14), transparent 60%),
        radial-gradient(800px 460px at 50% 95%, rgba(245,158,11,0.10), transparent 65%);
    background-size: 200% 200%, 200% 200%, 200% 200%;
    background-repeat: no-repeat;
    background-position: 0% 0%, 100% 0%, 50% 100%;
    animation: bg-drift 28s ease-in-out infinite alternate;
}}
@keyframes bg-drift {{
    0%   {{ background-position: 0% 0%, 100% 0%, 50% 100%; }}
    50%  {{ background-position: 30% 20%, 70% 30%, 60% 80%; }}
    100% {{ background-position: 60% 10%, 40% 20%, 40% 90%; }}
}}

/* ── Watermark CRTS plein écran, toutes les pages ──
   Logo masque un gradient cyan→navy→ambre. Animation: dérive verticale
   douce + opacité qui respire (PAS de rotation — réservée au hero). */
.stApp::before {{
    content: "";
    position: fixed;
    inset: 0;
    pointer-events: none;
    z-index: 0;
    background: linear-gradient(135deg, {PALETTE["ocean"]} 0%, {PALETTE["deep"]} 55%, {PALETTE["amber"]} 110%);
    background-size: 200% 200%;
    background-position: 0% 50%;
    -webkit-mask: var(--crts-logo) no-repeat center / clamp(280px, 36vw, 540px);
            mask: var(--crts-logo) no-repeat center / clamp(280px, 36vw, 540px);
    opacity: 0.06;
    animation:
        crts-float 18s ease-in-out infinite alternate,
        crts-twinkle 11s ease-in-out infinite alternate,
        crts-tint 24s ease-in-out infinite alternate;
}}
@keyframes crts-float {{
    0%   {{ transform: translate3d(-8px, -12px, 0); }}
    100% {{ transform: translate3d(8px, 12px, 0); }}
}}
@keyframes crts-twinkle {{
    0%   {{ opacity: 0.045; }}
    100% {{ opacity: 0.085; }}
}}
@keyframes crts-tint {{
    0%   {{ background-position: 0% 50%; }}
    100% {{ background-position: 100% 50%; }}
}}

/* Vague en bas du viewport (front uniquement, pour ne pas voler la vedette
   au watermark) — utilise ::after. */
.stApp::after {{
    content: "";
    position: fixed;
    left: -10%; right: -10%; bottom: 0;
    height: 220px;
    width: 120%;
    pointer-events: none;
    background-repeat: repeat-x;
    background-size: 1600px 220px;
    background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1600 220' preserveAspectRatio='none'><path d='M0,140 C300,80 500,200 800,140 C1100,80 1300,200 1600,140 L1600,220 L0,220 Z' fill='%230EA5E9' opacity='0.28'/></svg>");
    animation: wave-drift-x 36s linear infinite reverse;
    opacity: 0.9;
    z-index: 0;
}}
@keyframes wave-drift-x {{
    from {{ background-position: 0 bottom; }}
    to   {{ background-position: 1600px bottom; }}
}}

/* Contenu Streamlit toujours au-dessus du fond */
[data-testid="stAppViewContainer"],
[data-testid="stAppViewContainer"] > section,
[data-testid="stMain"],
.main {{ position: relative; z-index: 1; }}

/* ---- Sidebar ---- */
[data-testid="stSidebar"] > div:first-child {{
    background: linear-gradient(180deg, {PALETTE["navy"]} 0%, {PALETTE["navy_soft"]} 100%);
    color: #E2E8F0;
    border-right: 1px solid rgba(255,255,255,0.06);
}}

/* Logo CRTS — ancré sur la section (frame statique) pour rester visible
   pendant que le contenu interne défile. La sidebar reçoit un padding-top
   pour réserver la place sous le logo. */
section[data-testid="stSidebar"] {{
    position: relative;
}}
section[data-testid="stSidebar"]::before {{
    content: "";
    position: absolute;
    top: 16px;
    left: 16px;
    right: 16px;
    height: 150px;
    background-color: #FFFFFF;
    background-image: var(--crts-logo);
    background-position: center;
    background-size: contain;
    background-repeat: no-repeat;
    background-origin: content-box;
    border-radius: 14px;
    padding: 10px 14px;
    box-sizing: border-box;
    box-shadow: 0 8px 20px -8px rgba(11,37,64,0.55);
    z-index: 5;
    pointer-events: none;
}}
[data-testid="stSidebar"] > div:first-child {{
    padding-top: 180px !important;
    overflow-y: auto !important;
    max-height: 100vh !important;
}}
/* La nav et le contenu user remontent sous le logo */
[data-testid="stSidebarHeader"] {{
    padding: 0 1rem 0.6rem 1rem !important;
}}
[data-testid="stSidebar"] * {{ color: #E2E8F0 !important; }}
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] label {{ color: #F8FAFC !important; }}
[data-testid="stSidebar"] .stCaption,
[data-testid="stSidebar"] small {{ color: #94A3B8 !important; }}
/* Champs texte : fond clair + texte foncé pour la lisibilité.
   On cible le wrapper baseweb pour neutraliser le thème dark de Streamlit. */
[data-testid="stSidebar"] input,
[data-testid="stSidebar"] textarea,
[data-testid="stSidebar"] [data-baseweb="input"] input,
[data-testid="stSidebar"] [data-baseweb="select"] *,
[data-testid="stSidebar"] [data-baseweb="textarea"] textarea {{
    background: #FFFFFF !important;
    color: {PALETTE["text"]} !important;
    border-color: {PALETTE["border"]} !important;
    border-radius: 8px !important;
    -webkit-text-fill-color: {PALETTE["text"]} !important;
    caret-color: {PALETTE["deep"]} !important;
}}
[data-testid="stSidebar"] [data-baseweb="input"],
[data-testid="stSidebar"] [data-baseweb="textarea"] {{
    background: #FFFFFF !important;
    border: 1px solid {PALETTE["border"]} !important;
    border-radius: 8px !important;
}}
[data-testid="stSidebar"] input::placeholder,
[data-testid="stSidebar"] textarea::placeholder {{
    color: #94A3B8 !important;
    -webkit-text-fill-color: #94A3B8 !important;
}}
[data-testid="stSidebar"] input:focus,
[data-testid="stSidebar"] textarea:focus,
[data-testid="stSidebar"] [data-baseweb="input"]:focus-within {{
    border-color: {PALETTE["ocean"]} !important;
    outline: 2px solid rgba(14,165,233,0.35) !important;
    outline-offset: 0 !important;
}}
/* Conserve la lisibilité des dates et des sliders (texte natif) */
[data-testid="stSidebar"] [data-baseweb="datepicker"] input {{
    background: #FFFFFF !important;
    color: {PALETTE["text"]} !important;
    -webkit-text-fill-color: {PALETTE["text"]} !important;
}}

/* ---- Titres ---- */
h1, h2, h3, h4 {{
    color: {PALETTE["navy"]};
    letter-spacing: -0.01em;
}}
h1 {{ font-weight: 700; }}
h2, h3 {{ font-weight: 600; }}

/* ---- Boutons ---- */
.stButton > button, .stDownloadButton > button {{
    border-radius: 10px !important;
    border: 1px solid {PALETTE["border"]} !important;
    background: {PALETTE["card"]} !important;
    color: {PALETTE["navy"]} !important;
    font-weight: 500 !important;
    padding: 0.5rem 1.1rem !important;
    transition: all 200ms ease;
    cursor: pointer;
}}
.stButton > button:hover, .stDownloadButton > button:hover {{
    border-color: {PALETTE["ocean"]} !important;
    color: {PALETTE["deep"]} !important;
    box-shadow: 0 2px 8px rgba(14,165,233,0.18);
    transform: translateY(-1px);
}}
.stButton > button[kind="primary"] {{
    background: linear-gradient(135deg, {PALETTE["ocean"]} 0%, {PALETTE["deep"]} 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    box-shadow: 0 4px 14px rgba(30,64,175,0.25);
}}
.stButton > button[kind="primary"]:hover {{
    box-shadow: 0 6px 18px rgba(30,64,175,0.35);
    color: #FFFFFF !important;
}}
.stButton > button:focus-visible {{
    outline: 3px solid rgba(14,165,233,0.45) !important;
    outline-offset: 2px !important;
}}

/* ---- Tabs ---- */
.stTabs [data-baseweb="tab-list"] {{
    gap: 4px;
    border-bottom: 1px solid {PALETTE["border"]};
}}
.stTabs [data-baseweb="tab"] {{
    background: transparent;
    border-radius: 8px 8px 0 0;
    padding: 0.6rem 1.1rem;
    color: {PALETTE["muted"]};
    font-weight: 500;
}}
.stTabs [aria-selected="true"] {{
    color: {PALETTE["deep"]} !important;
    background: {PALETTE["bg_soft"]} !important;
    border-bottom: 2px solid {PALETTE["ocean"]} !important;
}}

/* ---- Containers / alertes ---- */
[data-testid="stAlert"] {{
    border-radius: 10px;
    border-left-width: 4px;
}}
[data-testid="stExpander"] {{
    background: {PALETTE["card"]};
    border: 1px solid {PALETTE["border"]};
    border-radius: 10px;
}}

/* ---- Composants custom ---- */
.ocean-hero {{
    position: relative;
    overflow: hidden;
    border-radius: 18px;
    padding: 2.4rem 2.4rem 4.2rem 2.4rem;
    color: #F1F5F9;
    margin-bottom: 1.6rem;
    box-shadow: 0 18px 40px -20px rgba(11,37,64,0.55);
    background:
        radial-gradient(900px 380px at 110% -10%, rgba(245,158,11,0.22), transparent 60%),
        radial-gradient(900px 420px at -10% 110%, rgba(14,165,233,0.45), transparent 60%),
        linear-gradient(125deg, {PALETTE["navy"]} 0%, {PALETTE["deep"]} 55%, {PALETTE["ocean"]} 120%);
    background-size: 220% 220%, 220% 220%, 220% 220%;
    background-position: 0% 0%, 100% 100%, 0% 0%;
    animation: aurora-flow 14s ease-in-out infinite alternate;
}}
@keyframes aurora-flow {{
    0%   {{ background-position: 0% 0%, 100% 100%, 0% 0%; }}
    100% {{ background-position: 100% 30%, 0% 60%, 100% 100%; }}
}}
.ocean-hero .hero-content {{ position: relative; z-index: 3; max-width: 760px; }}
.ocean-hero .hero-content .eyebrow,
.ocean-hero .hero-content h1,
.ocean-hero .hero-content p {{
    opacity: 0;
    transform: translateY(8px);
    animation: hero-rise 700ms cubic-bezier(0.2, 0.7, 0.2, 1) forwards;
}}
.ocean-hero .hero-content .eyebrow {{ animation-delay: 80ms; }}
.ocean-hero .hero-content h1      {{ animation-delay: 200ms; }}
.ocean-hero .hero-content p       {{ animation-delay: 340ms; }}
@keyframes hero-rise {{
    to {{ opacity: 1; transform: translateY(0); }}
}}

.ocean-hero .eyebrow {{
    text-transform: uppercase;
    letter-spacing: 0.14em;
    font-size: 0.72rem;
    font-weight: 600;
    background: linear-gradient(90deg, {PALETTE["amber"]} 0%, #FFFFFF 50%, {PALETTE["amber"]} 100%);
    background-size: 200% 100%;
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
    animation: eyebrow-shimmer 6s linear infinite;
}}
@keyframes eyebrow-shimmer {{
    0%   {{ background-position: 200% 0; }}
    100% {{ background-position: -200% 0; }}
}}
.ocean-hero h1 {{
    color: #FFFFFF !important;
    font-size: 2.2rem;
    margin: 0.35rem 0 0.7rem 0;
    line-height: 1.12;
    text-shadow: 0 2px 12px rgba(11,37,64,0.4);
}}
.ocean-hero p {{
    color: rgba(241,245,249,0.88);
    font-size: 1rem;
    max-width: 720px;
    margin: 0;
}}

/* Emblème CRTS en background du hero — silhouette blanche + sweep gradient */
.ocean-hero .hero-emblem {{
    position: absolute;
    top: 50%; right: -40px;
    transform: translateY(-50%);
    width: 360px; height: 360px;
    z-index: 1;
    pointer-events: none;
    filter: drop-shadow(0 8px 30px rgba(14,165,233,0.18));
}}
.ocean-hero .hero-emblem .em-base {{
    position: absolute; inset: 0;
    background-image: var(--crts-logo);
    background-repeat: no-repeat;
    background-position: center;
    background-size: contain;
    filter: brightness(0) invert(1);
    opacity: 0.12;
    animation: emblem-breath 14s ease-in-out infinite alternate;
}}
.ocean-hero .hero-emblem .em-sweep {{
    position: absolute; inset: -8%;
    background: conic-gradient(
        from 0deg,
        transparent 0deg,
        rgba(245,158,11,0.55) 70deg,
        transparent 160deg,
        rgba(14,165,233,0.65) 220deg,
        transparent 320deg
    );
    -webkit-mask: var(--crts-logo) center / 75% no-repeat;
            mask: var(--crts-logo) center / 75% no-repeat;
    mix-blend-mode: screen;
    opacity: 0.85;
    animation: emblem-spin 32s linear infinite;
}}
@keyframes emblem-breath {{
    0%   {{ transform: scale(1);    opacity: 0.10; }}
    100% {{ transform: scale(1.04); opacity: 0.16; }}
}}
@keyframes emblem-spin {{
    from {{ transform: rotate(0deg); }}
    to   {{ transform: rotate(360deg); }}
}}
@media (max-width: 900px) {{
    .ocean-hero .hero-emblem {{ width: 240px; height: 240px; right: -80px; opacity: 0.6; }}
}}

/* Vagues SVG empilées en bas du hero */
.ocean-hero .waves {{
    position: absolute;
    left: -10%;
    right: -10%;
    bottom: -2px;
    width: 120%;
    height: 110px;
    z-index: 2;
    pointer-events: none;
}}
.ocean-hero .waves .wave {{
    position: absolute; left: 0; bottom: 0;
    width: 100%; height: 100%;
}}
.ocean-hero .waves .wave svg {{ width: 200%; height: 100%; display: block; }}
.ocean-hero .waves .wave-1 {{ opacity: 0.90; animation: wave-drift 18s linear infinite; }}
.ocean-hero .waves .wave-2 {{ opacity: 0.70; animation: wave-drift 26s linear infinite reverse; }}
.ocean-hero .waves .wave-3 {{ opacity: 0.50; animation: wave-drift 34s linear infinite; }}
@keyframes wave-drift {{
    from {{ transform: translateX(0); }}
    to   {{ transform: translateX(-50%); }}
}}

/* Bulles montantes (ambiance plancton lumineux) */
.ocean-hero .bubbles {{
    position: absolute; inset: 0; z-index: 1; pointer-events: none;
    overflow: hidden;
}}
.ocean-hero .bubbles span {{
    position: absolute;
    bottom: -10px;
    width: 8px; height: 8px;
    border-radius: 50%;
    background: radial-gradient(circle at 30% 30%, rgba(255,255,255,0.85), rgba(14,165,233,0.05) 70%);
    opacity: 0;
    animation: bubble-rise 14s linear infinite;
}}
.ocean-hero .bubbles span:nth-child(1) {{ left:  8%; width:  6px; height:  6px; animation-duration: 16s; animation-delay: 0s;   }}
.ocean-hero .bubbles span:nth-child(2) {{ left: 22%; width: 10px; height: 10px; animation-duration: 19s; animation-delay: 2.5s; }}
.ocean-hero .bubbles span:nth-child(3) {{ left: 38%; width:  5px; height:  5px; animation-duration: 13s; animation-delay: 1.2s; }}
.ocean-hero .bubbles span:nth-child(4) {{ left: 55%; width:  9px; height:  9px; animation-duration: 21s; animation-delay: 4s;   }}
.ocean-hero .bubbles span:nth-child(5) {{ left: 71%; width:  7px; height:  7px; animation-duration: 17s; animation-delay: 3s;   }}
.ocean-hero .bubbles span:nth-child(6) {{ left: 86%; width: 11px; height: 11px; animation-duration: 23s; animation-delay: 5.5s; }}
@keyframes bubble-rise {{
    0%   {{ transform: translate3d(0,  0,   0) scale(0.9); opacity: 0; }}
    15%  {{ opacity: 0.65; }}
    85%  {{ opacity: 0.45; }}
    100% {{ transform: translate3d(20px, -340px, 0) scale(1.1); opacity: 0; }}
}}

.kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.9rem; margin: 0.4rem 0 1.5rem 0; }}
@media (max-width: 900px) {{ .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
.kpi {{
    background: {PALETTE["card"]};
    border: 1px solid {PALETTE["border"]};
    border-radius: 12px;
    padding: 1rem 1.1rem;
    transition: all 200ms ease;
}}
.kpi:hover {{ border-color: {PALETTE["ocean"]}; transform: translateY(-2px); box-shadow: 0 8px 24px -12px rgba(14,165,233,0.35); }}
.kpi .kpi-label {{ font-size: 0.78rem; color: {PALETTE["muted"]}; text-transform: uppercase; letter-spacing: 0.08em; }}
.kpi .kpi-value {{ font-size: 1.6rem; color: {PALETTE["navy"]}; font-weight: 700; margin-top: 0.25rem; font-family: 'Fira Code', monospace; }}
.kpi .kpi-hint  {{ font-size: 0.78rem; color: {PALETTE["muted"]}; margin-top: 0.2rem; }}
.kpi .kpi-icon  {{ float: right; width: 22px; height: 22px; color: {PALETTE["ocean"]}; }}

.module-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 1rem; margin: 0.4rem 0 1rem 0; }}
@media (max-width: 900px) {{ .module-grid {{ grid-template-columns: 1fr; }} }}
.module-card {{
    background: {PALETTE["card"]};
    border: 1px solid {PALETTE["border"]};
    border-radius: 14px;
    padding: 1.2rem 1.3rem;
    transition: all 220ms ease;
    cursor: default;
}}
.module-card:hover {{
    border-color: {PALETTE["ocean"]};
    transform: translateY(-3px);
    box-shadow: 0 14px 30px -16px rgba(14,165,233,0.4);
}}
.module-card .mc-head {{ display: flex; align-items: center; gap: 0.7rem; margin-bottom: 0.5rem; }}
.module-card .mc-icon {{
    width: 38px; height: 38px;
    border-radius: 10px;
    display: grid; place-items: center;
    background: {PALETTE["bg_soft"]};
    color: {PALETTE["deep"]};
}}
.module-card .mc-icon svg {{ width: 20px; height: 20px; }}
.module-card .mc-title {{ font-weight: 600; color: {PALETTE["navy"]}; font-size: 1.02rem; }}
.module-card p {{ color: {PALETTE["muted"]}; font-size: 0.9rem; margin: 0; line-height: 1.55; }}
.module-card .mc-tag {{
    display: inline-block;
    margin-top: 0.7rem;
    padding: 0.18rem 0.55rem;
    font-size: 0.72rem;
    color: {PALETTE["deep"]};
    background: {PALETTE["bg_soft"]};
    border-radius: 999px;
    font-weight: 500;
}}

.status-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.6rem; }}
.status-row {{
    display: flex; align-items: center; justify-content: space-between;
    background: {PALETTE["card"]};
    border: 1px solid {PALETTE["border"]};
    border-radius: 10px;
    padding: 0.65rem 0.9rem;
}}
.status-row .sr-left {{ display: flex; align-items: center; gap: 0.6rem; color: {PALETTE["navy"]}; font-weight: 500; }}
.status-row .sr-left svg {{ width: 16px; height: 16px; }}
.status-row .sr-name {{ font-family: 'Fira Code', monospace; font-size: 0.85rem; }}
.status-row .badge {{ font-size: 0.74rem; padding: 0.18rem 0.55rem; border-radius: 999px; font-weight: 600; }}
.badge.ok      {{ color: #065F46; background: #D1FAE5; }}
.badge.missing {{ color: #92400E; background: #FEF3C7; }}
.badge.warning {{ color: #92400E; background: #FEF3C7; }}
.badge.error   {{ color: #7F1D1D; background: #FEE2E2; }}
.badge.info    {{ color: #1E3A8A; background: #DBEAFE; }}

/* ─── Cartes pédagogiques numérotées (① ② ③ ④) ─── */
.step-card {{
    position: relative;
    background: {PALETTE["card"]};
    border: 1px solid {PALETTE["border"]};
    border-left: 4px solid {PALETTE["ocean"]};
    border-radius: 12px;
    padding: 1rem 1.2rem 0.9rem 1.2rem;
    margin: 0.8rem 0;
    overflow: hidden;
}}
.step-card .sc-head {{
    display: flex; align-items: center; gap: 0.6rem;
    margin-bottom: 0.5rem;
}}
.step-card .sc-num {{
    width: 30px; height: 30px;
    border-radius: 50%;
    background: linear-gradient(135deg, {PALETTE["ocean"]}, {PALETTE["deep"]});
    color: #FFFFFF;
    font-weight: 700;
    font-family: 'Fira Code', monospace;
    display: grid; place-items: center;
    font-size: 0.9rem;
    flex-shrink: 0;
}}
.step-card .sc-title {{
    font-weight: 600;
    color: {PALETTE["navy"]};
    font-size: 1rem;
}}
.step-card .sc-watermark {{
    position: absolute;
    right: -10px; bottom: -30px;
    font-size: 8rem;
    color: {PALETTE["bg_soft"]};
    font-weight: 900;
    font-family: 'Fira Code', monospace;
    line-height: 1;
    pointer-events: none;
    user-select: none;
    opacity: 0.6;
}}

.page-header {{
    display: flex; align-items: center; gap: 0.9rem;
    padding: 0.9rem 1.1rem;
    margin-bottom: 1rem;
    background: linear-gradient(90deg, {PALETTE["bg_soft"]} 0%, transparent 100%);
    border-left: 4px solid {PALETTE["ocean"]};
    border-radius: 10px;
}}
.page-header .ph-icon {{
    width: 42px; height: 42px;
    border-radius: 10px;
    background: linear-gradient(135deg, {PALETTE["ocean"]}, {PALETTE["deep"]});
    color: #FFFFFF;
    display: grid; place-items: center;
}}
.page-header .ph-icon svg {{ width: 22px; height: 22px; }}
.page-header h2 {{ margin: 0; font-size: 1.4rem; color: {PALETTE["navy"]}; }}
.page-header p  {{ margin: 0.15rem 0 0 0; color: {PALETTE["muted"]}; font-size: 0.9rem; }}

.sidebar-brand {{
    display: flex; align-items: center; gap: 0.7rem;
    padding: 0.4rem 0 1rem 0;
    border-bottom: 1px solid rgba(255,255,255,0.10);
    margin-bottom: 1rem;
}}
.sidebar-brand .sb-mark {{
    width: 48px; height: 48px;
    border-radius: 12px;
    background: #FFFFFF;
    padding: 4px;
    display: grid; place-items: center;
    box-shadow: 0 4px 10px -3px rgba(11,37,64,0.4);
    flex-shrink: 0;
}}
.sidebar-brand .sb-mark img {{
    width: 100%; height: 100%;
    object-fit: contain;
    display: block;
}}
.sidebar-brand .sb-name  {{ font-weight: 700; font-size: 0.95rem; color: #FFFFFF !important; line-height: 1.15; }}
.sidebar-brand .sb-sub   {{ font-size: 0.72rem; color: #94A3B8 !important; margin-top: 2px; }}

.sidebar-institution {{
    display: flex; align-items: center; gap: 0.55rem;
    padding: 0.55rem 0.6rem;
    margin-bottom: 0.9rem;
    background: rgba(255,255,255,0.05);
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 10px;
}}
.sidebar-institution .si-tag {{
    text-transform: uppercase;
    font-size: 0.62rem;
    letter-spacing: 0.12em;
    color: #94A3B8 !important;
    font-weight: 600;
    display: block;
}}
.sidebar-institution .si-name {{
    font-size: 0.78rem;
    color: #E2E8F0 !important;
    font-weight: 500;
    line-height: 1.25;
}}

.app-footer {{
    margin-top: 2.5rem;
    padding-top: 1.2rem;
    border-top: 1px solid {PALETTE["border"]};
    color: {PALETTE["muted"]};
    font-size: 0.8rem;
    display: flex; justify-content: space-between; gap: 1rem;
}}
.app-footer .af-tag {{
    font-family: 'Fira Code', monospace;
    background: {PALETTE["bg_soft"]};
    padding: 0.18rem 0.55rem;
    border-radius: 6px;
}}

@media (prefers-reduced-motion: reduce) {{
    *, *::before, *::after {{
        transition-duration: 0.001ms !important;
        animation-duration: 0.001ms !important;
    }}
}}
</style>
"""


def apply_theme(animated_bg: bool = True) -> None:
    """À appeler en haut de chaque page (après `st.set_page_config`).

    Injecte le CSS partagé. Le logo CRTS, le watermark et la vague sont
    portés par les pseudo-éléments de `.stApp` / `.stSidebar` (voir _CSS).
    """
    del animated_bg  # conservé pour rétro-compatibilité, sans effet
    st.markdown(_CSS, unsafe_allow_html=True)


def render_sidebar_brand() -> None:
    """Insère le sous-titre + bandeau institutionnel CRTS sous la nav.

    Le logo est placé séparément en haut de la sidebar par `st.logo()`
    (cf. `apply_theme`).
    """
    st.markdown(
        """
<div class="sidebar-brand">
  <div>
    <div class="sb-name">Plateforme SST</div>
    <div class="sb-sub">Atlantique Nord · Littoral marocain</div>
  </div>
</div>
<div class="sidebar-institution">
  <div>
    <span class="si-tag">Produit par</span>
    <span class="si-name">CRTS — Centre Royal de Télédétection Spatiale</span>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )


_WAVE_SVG = (
    # Vague horizontale dupliquée → loop parfaite avec translateX(-50%).
    # ViewBox = 2 × (1200 de large), motif identique deux fois.
    '<svg viewBox="0 0 2400 100" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="'
    'M0,40 C150,80 300,0 600,40 C900,80 1050,0 1200,40 '
    'C1350,80 1500,0 1800,40 C2100,80 2250,0 2400,40 '
    'L2400,100 L0,100 Z'
    '" fill="{fill}"/>'
    '</svg>'
)


def hero(eyebrow: str, title: str, subtitle: str) -> None:
    # Vague 1 (premier plan, plus claire) → 3 (fond, plus foncée).
    wave1 = _WAVE_SVG.format(fill="#7DD3FC")
    wave2 = _WAVE_SVG.format(fill="#38BDF8")
    wave3 = _WAVE_SVG.format(fill="#0369A1")
    bubbles = "".join("<span></span>" for _ in range(6))
    emblem = (
        '<div class="hero-emblem" aria-hidden="true">'
        '<div class="em-base"></div>'
        '<div class="em-sweep"></div>'
        '</div>'
        if _LOGO_B64
        else ""
    )
    st.html(
        f"""
<div class="ocean-hero">
  <div class="bubbles">{bubbles}</div>
  {emblem}
  <div class="hero-content">
    <div class="eyebrow">{eyebrow}</div>
    <h1>{title}</h1>
    <p>{subtitle}</p>
  </div>
  <div class="waves">
    <div class="wave wave-3">{wave3}</div>
    <div class="wave wave-2">{wave2}</div>
    <div class="wave wave-1">{wave1}</div>
  </div>
</div>
"""
    )


def kpi_grid(items: list[dict]) -> None:
    """items: [{'label': str, 'value': str, 'hint': str, 'icon': str}, ...]."""
    cells = "".join(
        f"""
<div class="kpi">
  <span class="kpi-icon">{ICONS.get(it.get("icon", "wave"), ICONS["wave"])}</span>
  <div class="kpi-label">{it["label"]}</div>
  <div class="kpi-value">{it["value"]}</div>
  <div class="kpi-hint">{it.get("hint", "")}</div>
</div>"""
        for it in items
    )
    st.markdown(f'<div class="kpi-grid">{cells}</div>', unsafe_allow_html=True)


def module_cards(items: list[dict]) -> None:
    """items: [{'icon': str, 'title': str, 'desc': str, 'tag': str}, ...]."""
    cards = "".join(
        f"""
<div class="module-card">
  <div class="mc-head">
    <div class="mc-icon">{ICONS.get(it.get("icon", "chart"), ICONS["chart"])}</div>
    <div class="mc-title">{it["title"]}</div>
  </div>
  <p>{it["desc"]}</p>
  <span class="mc-tag">{it.get("tag", "")}</span>
</div>"""
        for it in items
    )
    st.markdown(f'<div class="module-grid">{cards}</div>', unsafe_allow_html=True)


def status_grid(items: list[dict]) -> None:
    """items: [{'name': str, 'ok': bool, 'count': int|None}, ...]."""
    rows = []
    for it in items:
        ok = it["ok"]
        icon = ICONS["check"] if ok else ICONS["missing"]
        badge_cls = "ok" if ok else "missing"
        badge_txt = f"{it.get('count', 0)} entrées" if ok else "absent"
        rows.append(
            f"""
<div class="status-row">
  <div class="sr-left" style="color: {'#065F46' if ok else '#92400E'};">
    {icon}<span class="sr-name">{it["name"]}</span>
  </div>
  <span class="badge {badge_cls}">{badge_txt}</span>
</div>"""
        )
    st.markdown(f'<div class="status-grid">{"".join(rows)}</div>', unsafe_allow_html=True)


def page_header(icon: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"""
<div class="page-header">
  <div class="ph-icon">{ICONS.get(icon, ICONS["chart"])}</div>
  <div>
    <h2>{title}</h2>
    <p>{subtitle}</p>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )


def footer(extra: str = "") -> None:
    st.markdown(
        f"""
<div class="app-footer">
  <span>Données Copernicus / NOAA · Traitements xarray + rioxarray</span>
  <span class="af-tag">{extra}</span>
</div>
""",
        unsafe_allow_html=True,
    )
