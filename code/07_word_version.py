"""Build an editable Word (.docx) version of paper/inspection_rd_article.tex.

Flattens the LaTeX source (numbers.tex macros, tables/, figures as PNG), resolves
citations, cross-references and section numbers the way the PDF prints them, and
converts with pandoc. Then styles the result with python-docx (IEEE-like layout, single column).

Usage: python code/07_word_version.py  -> paper/word/inspection_rd_article.docx
"""
import re, subprocess, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"
OUT = PAPER / "word"
OUT.mkdir(exist_ok=True)

ROMAN = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
         "XI", "XII", "XIII", "XIV", "XV"]
MINUS = "\u2212"


def read_braced(s, i):
    """s[i] == '{'; return (content, index after closing brace)."""
    assert s[i] == "{", s[i:i + 20]
    depth = 0
    for j in range(i, len(s)):
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
    raise ValueError("unbalanced braces")


def macros_from(text):
    out = {}
    for m in re.finditer(r"\\newcommand\{\\([A-Za-z]+)\}\{", text):
        val, _ = read_braced(text, m.end() - 1)
        out[m.group(1)] = val
    return out


def fix_minus(v):
    return v.replace("$-$", MINUS)


tex = (PAPER / "inspection_rd_article.tex").read_text()
body = tex[tex.index("\\begin{document}") + len("\\begin{document}"):tex.index("\\end{document}")]

# ---- numeric macros (numbers.tex and inline \newcommand in the body)
macros = macros_from((PAPER / "numbers.tex").read_text())
macros.update(macros_from(body))
body = re.sub(r"\\newcommand\{\\[A-Za-z]+\}\{[^\n]*\}\n", "", body)


def expand(s):
    for name in sorted(macros, key=len, reverse=True):
        s = re.sub(r"\\" + name + r"(?![A-Za-z])(\{\})?", lambda m: fix_minus(macros[name]), s)
    return s


# ---- tables: inline \input, drop \resizebox wrapper
def inline_input(m):
    return fix_minus((PAPER / (m.group(1) + ("" if m.group(1).endswith(".tex") else ".tex"))).read_text())


body = re.sub(r"\\resizebox\{\\columnwidth\}\{!\}\{\\input\{([^}]+)\}\}", inline_input, body)
body = re.sub(r"\\input\{(tables/[^}]+)\}", inline_input, body)
body = expand(body)
body = body.replace("$-$", MINUS)
body = re.sub(r"\\cmidrule(\(lr\))?\{[^}]*\}", "", body)
body = body.replace("\\Bigl(", "\\left(").replace("\\Bigr)", "\\right)").replace("\\mathbb 1", "\\mathbb{1}")

# ---- figures: PDF -> PNG
for pdf in (PAPER / "figs").glob("*.pdf"):
    png = OUT / (pdf.stem + ".png")
    if not png.exists() or png.stat().st_mtime < pdf.stat().st_mtime:
        subprocess.run(["pdftoppm", "-png", "-r", "300", "-singlefile", str(pdf), str(OUT / pdf.stem)], check=True)
body = re.sub(r"\\includegraphics\[[^\]]*\]\{figs/([^}]+)\.pdf\}",
              lambda m: r"\includegraphics[width=" + ("4.6in" if m.group(1) == "density_col" else "6.3in") + "]{" + str(OUT / (m.group(1) + ".png")) + "}", body)

# ---- citation numbers in bibitem order (as the cite package prints them)
keys = re.findall(r"\\bibitem\{([^}]+)\}", body)
num = {k: i + 1 for i, k in enumerate(keys)}


def cite(m):
    ns = sorted(num[k.strip()] for k in m.group(1).split(","))
    parts, i = [], 0
    while i < len(ns):
        j = i
        while j + 1 < len(ns) and ns[j + 1] == ns[j] + 1:
            j += 1
        if j - i >= 2:
            parts.append(f"[{ns[i]}]\u2013[{ns[j]}]")
        else:
            parts.extend(f"[{n}]" for n in ns[i:j + 1])
        i = j + 1
    return ", ".join(parts)


body = re.sub(r"~?\\cite\{([^}]+)\}", lambda m: "\u00a0" + cite(m), body)
body = re.sub(r"\\begin\{thebibliography\}\{99\}[^\n]*\n", lambda m: "\\section*{References}\n", body)
body = body.replace("\\end{thebibliography}", "")
body = re.sub(r"\\bibitem\{([^}]+)\}\s*", lambda m: f"\n\n[{num[m.group(1)]}]\u2003", body)

# ---- numbering of sections, subsections, tables, figures, equations
labels, out, sec, sub, tab, fig, eq = {}, [], 0, 0, 0, 0, 0
pending = None  # what the next \label refers to
tokens = re.split(r"(\\section\*?\{[^}]*\}|\\subsection\{[^}]*\}|\\caption\{|\\label\{[^}]+\}|\\begin\{equation\}|\\end\{equation\}|\\begin\{table\*?\}|\\begin\{figure\*?\})", body)
mode = None
for t in tokens:
    if t.startswith("\\section*"):
        out.append(t); pending = None; continue
    m = re.match(r"\\section\{(.*)\}$", t)
    if m:
        sec += 1; sub = 0
        out.append(f"\\section*{{{ROMAN[sec]}. {m.group(1)}}}"); pending = ROMAN[sec]; continue
    m = re.match(r"\\subsection\{(.*)\}$", t)
    if m:
        sub += 1
        letter = "ABCDEFGHIJ"[sub - 1]
        out.append(f"\\subsection*{{{letter}. {m.group(1)}}}"); pending = f"{ROMAN[sec]}-{letter}"; continue
    if t.startswith("\\begin{table"):
        mode = "table"; out.append(t); continue
    if t.startswith("\\begin{figure"):
        mode = "figure"; out.append(t); continue
    if t == "\\caption{":
        if mode == "table":
            tab += 1; pending = ROMAN[tab]; out.append(f"\\caption{{TABLE {ROMAN[tab]}: ")
        else:
            fig += 1; pending = str(fig); out.append(f"\\caption{{Fig. {fig}. ")
        continue
    if t == "\\begin{equation}":
        eq += 1; out.append("$$"); continue
    if t == "\\end{equation}":
        out.append("$$"); continue
    m = re.match(r"\\label\{(.+)\}$", t)
    if m:
        labels[m.group(1)] = pending; continue
    out.append(t)
body = "".join(out)
body = re.sub(r"\\ref\{([^}]+)\}", lambda m: labels[m.group(1)], body)
body = re.sub(r"(Table|Fig\.|Section)~", r"\1 ", body)

# ---- layout-only and custom commands
title_block = re.search(r"\\twocolumn\[(.*?)\n\]\n", body, re.S)
title = re.search(r"\\selectfont (.*?)\\par\}", title_block.group(1), re.S).group(1)
body = body.replace(title_block.group(0), "")
notes = re.findall(r"\\footnotetext\{(.*?)\}\n", body)
body = re.sub(r"\\begingroup.*?\\endgroup\n", "", body, flags=re.S)
front = "\\begin{center}\n" + "\n\n".join(notes) + "\n\\end{center}\n\n"
body = front + body

body = re.sub(r"\\runhead\{([^}]*)\}", r"\\textbf{\1} ", body)
body = re.sub(r"\\tabnote\{(?:\\centering )?", r"\\par TABNOTE ", body)  # closing brace kept as group
body = re.sub(r"\\appsection\{([^}]*)\}\{([^}]*)\}", r"\\section*{Appendix \1: \2}", body)
body = body.replace("\\begin{center}\\textsc{Appendix: Estimator Validation and Algorithms}\\end{center}", "")
for cmd in ["\\clearpage", "\\onecolumn", "\\centering", "\\scriptsize", "\\footnotesize", "\\noindent",
            "\\setlength{\\tabcolsep}{3.5pt}", "\\setlength{\\tabcolsep}{3pt}", "\\setlength{\\tabcolsep}{2.5pt}"]:
    body = body.replace(cmd, "")
body = re.sub(r"\\vspace\{[^}]*\}", "", body)
body = re.sub(r"\\begin\{(table|figure)\*?\}\[[^\]]*\]", r"\\begin{\1}", body)
body = body.replace("\\end{table*}", "\\end{table}").replace("\\end{figure*}", "\\end{figure}")
body = body.replace("\\textbf{\\textit{Abstract}---", "\\textbf{\\textit{Abstract}}\\textbf{---")
body = body.replace("\\textbf{\\textit{Index Terms}---", "\\textbf{\\textit{Index Terms}}\\textbf{---")

# Move table notes out of the table float so pandoc keeps them as a paragraph below the table
def move_notes(m):
    block = m.group(0)
    k = block.find("\\par TABNOTE ")
    if k < 0:
        return block
    note, end = read_braced("{" + block[k + len("\\par TABNOTE "):], 0)
    return block[:k] + "\\end{table}\n\nTABNOTE " + note + "\n"


body = re.sub(r"\\begin\{table\}.*?\\end\{table\}", move_notes, body, flags=re.S)

doc = ("\\documentclass{article}\n\\usepackage{amsmath,amssymb,graphicx,booktabs,url,hyperref}\n"
       f"\\title{{{title}}}\n\\author{{Ayishatu Ameen}}\n\\date{{}}\n"
       "\\begin{document}\n\\maketitle\n" + body + "\n\\end{document}\n")
flat = OUT / "inspection_rd_article_flat.tex"
flat.write_text(doc)

leftover = sorted(set(re.findall(r"\\([A-Za-z]+)", body)) - {
    "section", "subsection", "textbf", "textit", "emph", "texttt", "url", "begin", "end", "caption",
    "includegraphics", "item", "toprule", "midrule", "bottomrule", "cmidrule", "multicolumn", "par",
    "quad", "qquad", "hat", "tau", "lim", "mathbb", "mid", "downarrow", "uparrow", "in", "le", "ge",
    "geq", "top", "theta", "Bigl", "Bigr", "sum", "kappa", "frac", "rho", "log", "delta", "max",
    "lfloor", "rfloor", "tfrac", "text", "infty", "dots", "pi", "alpha", "beta", "varepsilon", "S",
    "textsc", "hline", "Delta", "sum", "cdot", "tilde"})
print("unhandled commands:", leftover, file=sys.stderr)

# ---- pandoc conversion
raw = OUT / "raw.docx"
subprocess.run(["pandoc", str(flat), "-f", "latex", "-t", "docx", "-o", str(raw)], check=True, cwd=OUT)

# ---- styling
import docx
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

FONT = "Times New Roman"
d = docx.Document(str(raw))
sec0 = d.sections[0]
sec0.page_width, sec0.page_height = Inches(8.5), Inches(11)
for s_ in d.sections:
    s_.left_margin = s_.right_margin = Inches(1)
    s_.top_margin = s_.bottom_margin = Inches(1)


def set_font(style, size=None, bold=None, italic=None, color_black=True):
    f = style.font
    f.name = FONT
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts"); rpr.append(rfonts)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(a), FONT)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if rfonts.get(qn(a)) is not None:
            del rfonts.attrib[qn(a)]
    if size: f.size = Pt(size)
    if bold is not None: f.bold = bold
    if italic is not None: f.italic = italic
    if color_black: f.color.rgb = RGBColor(0, 0, 0)


class _Styles:
    def __init__(self, styles):
        self._m = {x.name: x for x in styles}
    def __getitem__(self, k):
        return self._m[k]
    def __iter__(self):
        return iter(self._m.values())


st = _Styles(d.styles)
for name in ["Normal", "Body Text", "First Paragraph", "Compact", "Author", "Title", "Heading 1", "Heading 2",
             "Table Caption", "Image Caption", "Captioned Figure", "Bibliography"]:
    if name in [x.name for x in st]:
        set_font(st[name], 11)
for name in ["Body Text", "First Paragraph"]:
    pf = st[name].paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.space_before, pf.space_after, pf.line_spacing = Pt(0), Pt(4), 1.1
st["Body Text"].paragraph_format.first_line_indent = Inches(0.2)
st["First Paragraph"].paragraph_format.first_line_indent = Inches(0)
set_font(st["Title"], 20, bold=False)
st["Title"].paragraph_format.space_after = Pt(6)
set_font(st["Author"], 12)
st["Author"].paragraph_format.space_after = Pt(10)
h1 = st["Heading 1"]; set_font(h1, 11, bold=False, italic=False)
h1.font.small_caps = True
h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
h1.paragraph_format.space_before, h1.paragraph_format.space_after = Pt(12), Pt(6)
h1.paragraph_format.keep_with_next = True
h2 = st["Heading 2"]; set_font(h2, 11, bold=False, italic=True)
h2.paragraph_format.space_before, h2.paragraph_format.space_after = Pt(8), Pt(4)
h2.paragraph_format.keep_with_next = True
tc = st["Table Caption"]; set_font(tc, 9, bold=False, italic=False)
tc.font.small_caps = True
tc.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
tc.paragraph_format.space_before, tc.paragraph_format.space_after = Pt(10), Pt(4)
tc.paragraph_format.keep_with_next = True
ic = st["Image Caption"]; set_font(ic, 9, italic=False)
ic.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
ic.paragraph_format.space_after = Pt(10)
st["Captioned Figure"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
st["Captioned Figure"].paragraph_format.keep_with_next = True
for name in ["Hyperlink"]:
    if name in [x.name for x in st]:
        st[name].font.color.rgb = RGBColor(0x1F, 0x3A, 0x68)


def para_runs_text(p):
    return "".join(r.text for r in p.runs)


in_refs = False
for p in d.paragraphs:
    txt = p.text
    if p.style.name == "Heading 1":
        in_refs = txt.strip() == "References"
        continue
    if p.style.name == "Table Caption" and txt.startswith("TABLE "):
        # "TABLE IV: caption" -> "TABLE IV" / line break / "caption"
        first = p.runs[0]
        head, _, rest = first.text.partition(": ")
        first.text = head
        br = first._r.makeelement(qn("w:br"), {})
        first._r.append(br)
        new = OxmlElement("w:t"); new.text = rest
        new.set(qn("xml:space"), "preserve")
        first._r.append(new)
    elif txt.startswith("TABNOTE "):
        cut = len("TABNOTE ")
        for r in p.runs:
            if cut <= 0:
                break
            k = min(cut, len(r.text))
            r.text = r.text[k:]
            cut -= k
        p.style = st["Normal"]
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(2), Pt(10)
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        for r in p.runs:
            r.font.size = Pt(8.5)
    elif txt.startswith("A. Ameen is an independent") or txt.startswith("The pre-analysis plan is registered at"):
        p.style = st["Normal"]
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        for r in p.runs:
            r.font.size = Pt(9)
    elif txt.startswith("Abstract\u2014") or txt.startswith("Index Terms\u2014"):
        p.paragraph_format.first_line_indent = Inches(0)
        p.paragraph_format.space_before = Pt(10 if txt.startswith("Abstract") else 4)
        for r in p.runs:
            r.font.size = Pt(10)
    elif in_refs:
        p.paragraph_format.first_line_indent = Inches(-0.35)
        p.paragraph_format.left_indent = Inches(0.35)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        for r in p.runs:
            r.font.size = Pt(9)

# Tables: booktabs-like rules, 9 pt, centred
def border(cell, side, sz):
    tcPr = cell._tc.get_or_add_tcPr()
    b = tcPr.find(qn("w:tcBorders"))
    if b is None:
        b = OxmlElement("w:tcBorders"); tcPr.append(b)
    e = OxmlElement(f"w:{side}")
    e.set(qn("w:val"), "single"); e.set(qn("w:sz"), str(sz)); e.set(qn("w:space"), "0"); e.set(qn("w:color"), "000000")
    b.append(e)


for t in d.tables:
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblPr = t._tbl.tblPr
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    rows = t.rows
    # column widths from content
    ncol = len(t.columns)
    lens = [4] * ncol
    for r in rows:
        tcs = r._tr.findall(qn("w:tc"))
        if len(tcs) != ncol:
            continue
        for j, tc_ in enumerate(tcs):
            txt_ = "".join(x.text or "" for x in tc_.iter(qn("w:t")))
            lens[j] = max(lens[j], min(len(txt_), 34) + 3)
    total = min(6.5, max(3.2, sum(lens) * 0.07))
    widths = [Inches(total * l / sum(lens)) for l in lens]
    grid = t._tbl.tblGrid
    for j, gc in enumerate(grid.findall(qn("w:gridCol"))):
        gc.set(qn("w:w"), str(int(widths[j].inches * 1440)))
    tblW = tblPr.find(qn("w:tblW"))
    if tblW is None:
        tblW = OxmlElement("w:tblW"); tblPr.append(tblW)
    tblW.set(qn("w:type"), "dxa"); tblW.set(qn("w:w"), str(int(total * 1440)))
    lay = tblPr.find(qn("w:tblLayout"))
    if lay is None:
        lay = OxmlElement("w:tblLayout"); tblPr.append(lay)
    lay.set(qn("w:type"), "fixed")
    for r in rows:
        col = 0
        for tc_ in r._tr.findall(qn("w:tc")):
            tcPr = tc_.get_or_add_tcPr()
            span = tcPr.find(qn("w:gridSpan"))
            n = int(span.get(qn("w:val"))) if span is not None else 1
            w = sum(int(widths[c].inches * 1440) for c in range(col, min(col + n, ncol)))
            tcW = tcPr.find(qn("w:tcW"))
            if tcW is None:
                tcW = OxmlElement("w:tcW"); tcPr.insert(0, tcW)
            tcW.set(qn("w:type"), "dxa"); tcW.set(qn("w:w"), str(w))
            col += n
    hdr = [r for r in rows if r._tr.trPr is not None and r._tr.trPr.find(qn("w:tblHeader")) is not None]
    n_hdr = max(1, len(hdr))
    for c in rows[0].cells:
        border(c, "top", 12)
    for c in rows[n_hdr - 1].cells:
        border(c, "bottom", 6)
    for c in rows[-1].cells:
        border(c, "bottom", 12)
    for i, r in enumerate(rows):
        for j, c in enumerate(r.cells):
            for p in c.paragraphs:
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1)
                p.paragraph_format.first_line_indent = Inches(0)
                p.paragraph_format.keep_with_next = i < len(rows) - 1
                if j > 0:
                    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for run in p.runs:
                    run.font.size = Pt(9)
                    run.font.name = FONT

# Running header and page number
for s_ in d.sections:
    hp = s_.header.paragraphs[0] if s_.header.paragraphs else s_.header.add_paragraph()
    hp.text = ""
    r = hp.add_run("WORKING PAPER, OCTOBER 2026"); r.font.size = Pt(8); r.font.name = FONT
    hp.paragraph_format.tab_stops.add_tab_stop(Inches(6.5), alignment=2)
    r2 = hp.add_run("\t"); r2.font.size = Pt(8)
    run = hp.add_run(); run.font.size = Pt(8)
    for kind, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        if kind:
            fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), kind); run._r.append(fc)
        else:
            it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = txt; run._r.append(it)

cp = d.core_properties
cp.title = title.replace("\\'", "'")
cp.author = "Ayishatu Ameen"
cp.keywords = "regression discontinuity; housing inspection; HUD; NSPIRE; bunching; pre-registration"
cp.subject = "Working paper"
final = OUT / "inspection_rd_article.docx"
d.save(str(final))
raw.unlink()
print(final)
