"""Scoped presentation only. Native Streamlit controls follow the active theme."""
CSS = """
<style>
.topbar { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;
  gap:1rem; padding:.2rem 0 1rem; border-bottom:1px solid rgba(128,128,128,.35); margin-bottom:1rem; color:inherit; }
.topbar .name { font-size:1.6rem; font-weight:700; line-height:1.25; }
.topbar .sub { font-size:.95rem; margin-top:.25rem; }
.topbar .tag { border:1px solid currentColor; border-radius:999px; padding:.2rem .65rem; font-size:.78rem; }
.step { display:flex; align-items:center; gap:.65rem; margin:1.25rem 0 .5rem; color:inherit; }
.step .n { border:1px solid currentColor; border-radius:50%; width:1.7rem; height:1.7rem;
  display:inline-flex; justify-content:center; align-items:center; font-weight:600; flex-shrink:0; }
.step .t { font-weight:600; font-size:1.05rem; }
/* Long model replies and card fields must wrap rather than overflow. No foreground override. */
[data-testid="stText"] { white-space:pre-wrap; overflow-wrap:anywhere; }
[data-testid="stText"] pre, [data-testid="stText"] div { white-space:pre-wrap; overflow-wrap:anywhere; }
</style>
"""


def heatmap_style(value, maximum):
    """Opaque background paired with explicit contrasting text in either theme."""
    if not maximum or value <= 0: return ''
    strength=min(1,max(0,value/maximum))
    # Pale blue for low counts, progressively darker navy for high counts.
    lo=(226,240,255); hi=(20,57,107)
    rgb=tuple(round(a+(b-a)*strength) for a,b in zip(lo,hi))
    def linear(v):
        x=v/255
        return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
    lum=sum(w*linear(v) for w,v in zip((.2126,.7152,.0722),rgb))
    fg='#000000' if (lum+.05)/.05 >= 1.05/(lum+.05) else '#ffffff'
    return f'background-color: rgb{rgb}; color: {fg};'
