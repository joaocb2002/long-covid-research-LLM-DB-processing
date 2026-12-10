"""Generate the editable Results draft from the frozen account-history tables."""
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Inches, Mm, Pt, RGBColor
from study import (ACCOUNTS, COMMENTS, COMPANIONS, COVER, EXACT, FEATURES, MATRIX, NESTED,
                   PAIRS, POSTS, QUERIES, REPORTS, label, pct)

TOTAL = POSTS + COMMENTS
RETAINED = COVER["collection_documented", "subreddit_posts_retained"]

REPO = "https://github.com/joaocb2002/long-covid-research-LLM-DB-processing/blob/main/"


def node(name, **attributes):
    element = OxmlElement("w:" + name)
    for key, value in attributes.items():
        element.set(qn("w:" + key), str(value))
    return element


def document(kind, title):
    d = Document()
    d.core_properties.author = ""
    d.core_properties.title = title
    d.core_properties.subject = "Descriptive companion analysis of Long COVID community reports"
    sec = d.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin = sec.right_margin = Mm(23)
    sec.top_margin, sec.bottom_margin = Mm(21), Mm(19)
    sec.header_distance = sec.footer_distance = Mm(10)
    for name in ("Normal", "Title", "Heading 1", "Heading 2", "Caption", "Header", "Footer"):
        st = d.styles[name]
        st.font.name = "Times New Roman"
        st.font.color.rgb = RGBColor(0, 0, 0)
        fonts = st.element.get_or_add_rPr().rFonts
        for key in list(fonts.attrib):
            if "theme" in key.lower():
                del fonts.attrib[key]
        for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
            fonts.set(qn("w:"+attr), "Times New Roman")
        st.font.size = Pt({"Title": 22, "Heading 1": 15, "Heading 2": 12, "Normal": 11.5}.get(name, 10))
        st.font.bold = name.startswith("Heading") or name == "Title"
        st.font.italic = False
        fmt = st.paragraph_format
        fmt.line_spacing, fmt.space_after = 1.13, Pt(5.5)
        fmt.space_before = Pt(9 if name.startswith("Heading") else 0)
        if name == "Title":
            pp = st.element.get_or_add_pPr()
            border = pp.find(qn("w:pBdr"))
            if border is not None:
                pp.remove(border)
    header = sec.header.paragraphs[0]
    header.add_run("Long COVID case report    /    Community symptom reports").italic = True
    foot = sec.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    foot.add_run(kind + "     ·     ")
    foot._p.append(node("fldSimple", instr="PAGE"))
    d.add_paragraph(title, "Title")
    return d


def heading(d, name, *, new_page=False):
    item = d.add_heading(name, 1)
    item.paragraph_format.page_break_before = new_page


def para(d, string):
    return d.add_paragraph(string)


def caption(d, number, title, *, table=False):
    p = d.add_paragraph(style="Caption")
    p.add_run(number + ". ").bold = True
    p.add_run(title)
    p.paragraph_format.keep_with_next = table
    return p


def small(d, text):
    p = d.add_paragraph()
    p.add_run(text).font.size = Pt(10)
    return p


def table(d, headers, rows, widths, numeric=()):
    t = d.add_table(rows=0, cols=len(headers))
    t.autofit = False
    for col, w in zip(t.columns, widths):
        col.width = Inches(w)
    margins = node("tblCellMar")
    for edge, width in (("top", 24), ("bottom", 24), ("left", 60), ("right", 60)):
        margins.append(node(edge, w=width, type="dxa"))
    t._tbl.tblPr.append(margins)
    for i, record in enumerate([headers, *rows]):
        row = t.add_row()
        row._tr.get_or_add_trPr().append(node("cantSplit"))
        if i == 0:
            row._tr.get_or_add_trPr().append(node("tblHeader"))
        for j, (cell, value) in enumerate(zip(row.cells, record)):
            cell.width = Inches(widths[j])
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.line_spacing = 1.05
            if j in numeric:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            run = p.add_run(str(value))
            run.bold = i == 0
            run.font.size = Pt(10.5)
            borders = node("tcBorders")
            if i == 0:
                borders.append(node("top", val="single", sz=8, color="222222"))
            if i == 0 or i == len(rows):
                borders.append(node("bottom", val="single", sz=6, color="444444"))
            cell._tc.get_or_add_tcPr().append(borders)
    return t


def figure(d, name, num, text):
    p = d.add_paragraph()
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(2)
    inline = p.add_run().add_picture(str(REPORTS / "figures" / (name+".png")), width=Mm(162))
    inline._inline.docPr.set("descr", text)
    caption(d, "Figure " + str(num), text)


def sources(d, items):
    p = d.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    for i, (name, path) in enumerate(items):
        if i:
            p.add_run("   ·   ").font.size = Pt(9.5)
        link = OxmlElement("w:hyperlink")
        link.set(qn("r:id"), d.part.relate_to(REPO + path, RT.HYPERLINK, is_external=True))
        run = node("r")
        props = node("rPr")
        for item in (node("rFonts", ascii="Times New Roman", hAnsi="Times New Roman"),
                     node("sz", val=19), node("u", val="single"), node("color", val="202020")):
            props.append(item)
        run.append(props)
        text = node("t")
        text.text = name
        run.append(text)
        link.append(run)
        p._p.append(link)


def selection_table(d):
    scanned = COVER["collection_documented", "archive_post_records_scanned"]
    caption(
        d,
        "Table 1A",
        "Selection of original posts and replies from the r/covidlonghaulers archive.",
        table=True,
    )
    table(
        d,
        ["Stage", "What was counted", "Number"],
        [
            ("Archive scan", "Original-post records screened", f"{scanned:,}"),
            (
                "Eligible original posts",
                "Distinct original posts retained after screening",
                f"{RETAINED:,}",
            ),
            (
                "Selected original posts",
                "Matched at least one search phrase in the title or body",
                f"{POSTS:,}",
            ),
            (
                "Replies to selected posts",
                "Saved replies, including replies to other replies",
                f"{COMMENTS:,}",
            ),
        ],
        [1.73, 3.54, 1.13],
        numeric=(2,),
    )
    para(
        d,
        f"The search selected {pct(POSTS, RETAINED)} of eligible original posts. Together with their replies, these yielded {TOTAL:,} messages for review. The screening total describes the archived records available to the study.",
    )


def search_table(d, number, *, new_page=False):
    title = caption(
        d,
        number,
        "Search phrases in the 17,140 selected original posts, in descending order of frequency.",
        table=True,
    )
    title.paragraph_format.page_break_before = new_page
    table(
        d,
        [
            "Search phrase",
            "Original posts, n",
            "% of selected posts",
            "Only this phrase, n",
        ],
        [
            (
                r["phrase"],
                f"{int(r['posts']):,}",
                pct(int(r["posts"]), POSTS),
                f"{int(r['exclusive_posts']):,}",
            )
            for r in QUERIES
        ],
        [1.74, 1.53, 1.55, 1.58],
        numeric=(1, 2, 3),
    )
    small(
        d,
        "The last column counts original posts that would have been missed without that phrase. An original post could match more than one phrase, so the percentages can sum to more than 100%.",
    )


def results():
    d = document("Results", "Symptom overlap with a neurological Long COVID case")
    para(
        d,
        f"Among {ACCOUNTS:,} identifiable Reddit accounts, {NESTED[2]:,} ({pct(NESTED[2], ACCOUNTS)}) reported at least two of the three symptom domains described by the patient in the case report (the index patient). The selected original posts and replies supported all three domains in {NESTED[3]} accounts ({pct(NESTED[3], ACCOUNTS)}): alarm, body pain or discomfort, and increased interoceptive awareness.",
    )
    heading(d, "1   The discussions included in the study")
    selection_table(d)
    search_table(d, "Table 1B")
    para(
        d,
        "The search phrases selected discussions for review. For example, an original post asking whether others experienced “anxiety” would meet the search criterion. To count the writer in the alarm domain, their own words had to support a persistent or recurrent feeling of physical alarm. A coded feature was the label assigned to an experience supported by the text. For example, the agent could record “pounding heartbeat” when the writer described a forceful heartbeat or clearly endorsed that description in a reply.",
    )
    sources(
        d,
        [
            ("Archive counts", "COLLECTION_STATS.md"),
            ("Search phrase counts", "docs/companion/tables/query_yield.csv"),
        ],
    )

    heading(d, "2   Specific parallels with the index patient", new_page=True)
    para(
        d,
        "The index patient described forceful palpitations at a normal heart rate, breathing that was difficult to ignore, and tension-type headache with scalp burning. Table 2 shows how often selected pairs of experiences appeared in the same writer’s reports. The community categories for head pressure and burning did not specify a headache diagnosis or restrict the site to the scalp.",
    )
    caption(
        d,
        "Table 2",
        "Among accounts reporting the first feature, how many also reported the second?",
        table=True,
    )
    table(
        d,
        [
            "First feature",
            "Accounts with\nfirst feature",
            "Second feature",
            "Accounts with both, n (%)",
        ],
        [
            (
                label(a),
                f"{FEATURES[a]:,}",
                label(b),
                f"{MATRIX[a][b]:,} ({pct(MATRIX[a][b], FEATURES[a])})",
            )
            for a, b in PAIRS
        ],
        [1.8, 1.08, 2.1, 1.42],
        numeric=(1, 3),
    )
    para(
        d,
        "Of 506 accounts that described their breathing as unusually noticeable, 413 (81.6%) also described air hunger. The label “alarm without accompanying worry” required wording supporting that distinction. Simply omitting any mention of worry was insufficient.",
    )
    d.add_heading("Which features did accounts in each domain describe?", 2)
    para(
        d,
        "Read Figure 1 down a column. Of the 3,677 accounts reporting alarm, 995 (27.1%) also described alarm without accompanying worry. Each row represents a reported feature. A writer could describe several features, so the percentages in a column need not sum to 100%.",
    )
    figure(
        d,
        "domain-correlates",
        1,
        "Reported features within each of the three symptom domains. Each cell gives the number of accounts reporting both the row feature and the column domain, followed by the percentage of that column’s accounts. Some features also contribute to a domain’s definition.",
    )
    sources(
        d,
        [
            ("Individual feature counts", "results/feature_counts.csv"),
            ("Symptom pair counts", "docs/companion/tables/history_pairs.csv"),
        ],
    )

    heading(d, "3   How many accounts reported the triad?", new_page=True)
    outside = ACCOUNTS - NESTED[1]
    para(
        d,
        f"Of {ACCOUNTS:,} identifiable accounts, {NESTED[1]:,} ({pct(NESTED[1], ACCOUNTS)}) reported at least one domain and fall inside the circles in Figure 2. The remaining {outside:,} ({pct(outside, ACCOUNTS)}) fall outside all three circles. Their selected messages contained insufficient evidence to count any domain. A contributor could participate in a discussion without sharing a personal symptom history.",
    )
    figure(
        d,
        "domain-intersections",
        2,
        "Distinct accounts reporting each combination of domains. The seven regions inside the circles are mutually exclusive. Percentages use all 32,401 identifiable accounts. The count beside each domain name includes accounts it shares with other domains. Circle areas are schematic.",
    )
    caption(
        d,
        "Table 3",
        "Number of supported domains per account. Percentages use all 32,401 identifiable accounts.",
        table=True,
    )
    table(
        d,
        ["Domains reported", "Exactly this many, n", "At least this many, n (%)"],
        [("0", f"{outside:,}", "—")]
        + [
            (str(k), f"{EXACT[k]:,}", f"{NESTED[k]:,} ({pct(NESTED[k], ACCOUNTS)})")
            for k in (1, 2, 3)
        ],
        [1.65, 2.1, 2.65],
        numeric=(1, 2),
    )
    small(
        d,
        "Each domain required a personal description, an endorsement with a clear referent, or wording that reasonably supported the interpretation. An ambiguous reference did not count. Zero denotes no supported report in the selected messages.",
    )
    heading(d, "4   Other symptoms in accounts reporting all three domains")
    para(
        d,
        f"The index patient reported neither fatigue nor post-exertional malaise (PEM), suggesting a more specific central phenotype. Among the {NESTED[3]} accounts reporting all three domains, {COMPANIONS['fatigue_or_pem']} ({pct(COMPANIONS['fatigue_or_pem'], NESTED[3])}) also described fatigue or PEM. This contrast raises the possibility that fatigue and PEM involve mechanisms related to, but partly distinct from, those proposed for the insular phenotype. Fatigue appeared in {COMPANIONS['fatigue']} histories, PEM in {COMPANIONS['pem']}, and both in {COMPANIONS['fatigue_and_pem']}. Sleep disturbance appeared in {COMPANIONS['sleep_disturbance']} and cognitive complaints in {COMPANIONS['cognitive_complaint']}.",
    )
    sources(
        d,
        [
            ("Domain counts", "results/overlap.csv"),
            ("Intersections", "results/core_combinations.csv"),
            (
                "Additional symptoms",
                "docs/companion/tables/history_triple_features.csv",
            ),
        ],
    )
    d.save(REPORTS / "Results.docx")


if __name__ == "__main__":
    results()
