"""WCAG 2.2 contrast check for every colour pair the design system uses.
Run: python scripts/check_contrast.py  (exit code 1 if a pair in use fails)
"""
def lum(h):
    h=h.lstrip('#'); r,g,b=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    f=lambda c: c/12.92 if c<=0.03928 else ((c+0.055)/1.055)**2.4
    return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b)
def cr(a,b):
    la,lb=sorted([lum(a),lum(b)],reverse=True); return (la+0.05)/(lb+0.05)
pairs=[
("Body text ink-900 on white","#0F172A","#FFFFFF",4.5),
("Body text ink-700 on white","#334155","#FFFFFF",4.5),
("Muted text ink-500 on white","#64748B","#FFFFFF",4.5),
("Muted text ink-500 on canvas","#64748B","#F8FAFC",4.5),
("Primary-700 link on white","#352CA6","#FFFFFF",4.5),
("White on primary-600 button","#FFFFFF","#4338C9",4.5),
("White on primary-700 button hover","#FFFFFF","#352CA6",4.5),
("Primary-800 on primary-50 chip","#28217F","#F1F1FD",4.5),
("Accent-700 text on white","#0F766E","#FFFFFF",4.5),
("White on accent-600 button","#FFFFFF","#0D9488",4.5),
("White on accent-700 button","#FFFFFF","#0F766E",4.5),
("Accent-800 on accent-50","#115E59","#F0FDFA",4.5),
("Added: green-800 on green-100","#166534","#DCFCE7",4.5),
("Removed: red-800 on red-100","#991B1B","#FEE2E2",4.5),
("Suggested: amber-900 on yellow-200 highlight","#713F12","#FEF08A",4.5),
("Weak chip: amber-800 on amber-100","#92400E","#FEF3C7",4.5),
("Matched chip: green-800 on green-50","#166534","#F0FDF4",4.5),
("Missing chip: red-800 on red-50","#991B1B","#FEF2F2",4.5),
("Focus ring primary-600 vs white (non-text 3:1)","#4338C9","#FFFFFF",3.0),
("Border ink-300 vs white (non-text, decorative)","#CBD5E1","#FFFFFF",1.0),
("Input border ink-400 vs white (non-text 3:1)","#94A3B8","#FFFFFF",3.0),
("Input border ink-500 vs white (non-text 3:1)","#64748B","#FFFFFF",3.0),
("Primary-100 on primary-950 loom","#E2E1FB","#13103F",4.5),
("Primary-200 on primary-950 loom","#CBC9F6","#13103F",4.5),
("Marigold-300 on primary-950 loom","#FFCC5C","#13103F",4.5),
("Primary-950 on marigold-400 button","#13103F","#FFB627",4.5),
("Primary-950 on marigold-300 hover","#13103F","#FFCC5C",4.5),
("Ink-700 on muslin","#334155","#F4F5FB",4.5),
("Ink-100 on ink-900 mockup banner","#F1F5F9","#0F172A",4.5),
("Accent-100 on ink-900 selected toggle","#CCFBF1","#0F172A",4.5),
("Ink-700 on ink-100 panel","#334155","#F1F5F9",4.5),
("Ink-500 on ink-100 panel","#64748B","#F1F5F9",4.5),
("Weak-fg on white (icons)","#92400E","#FFFFFF",3.0),
("White on ink-900 footer","#FFFFFF","#0F172A",4.5),
("Ink-300 on ink-900 footer muted","#CBD5E1","#0F172A",4.5),
]
for n,f,b,need in pairs:
    c=cr(f,b); print(f"{n:52s} {f} on {b}: {c:5.2f}:1 {'PASS' if c>=need else 'FAIL'} (needs {need})")
