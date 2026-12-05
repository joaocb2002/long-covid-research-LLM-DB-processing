"""Generate the editable clinical companion documents from the frozen tables."""
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Inches, Mm, Pt, RGBColor
from study import (ACCOUNTS, COMMENTS, COMPANIONS, EVIDENCE, EXACT, FEATURES, LINKED_TRIPLES, MATRIX, NESTED,
                   ORIGINS, PAIRS, POSTS, QUERIES, REGIONS, REPORTS, UNITS, label, pct)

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


def methods():
    d = document("Methods", "Methods of the Long COVID community analysis")
    para(d, "We examined how often people writing in a Long COVID community described experiences resembling those in an individual clinical case. The patient reported involuntary bodily alarm, diffuse discomfort and unusually prominent internal sensations, including a forceful heartbeat at a normal rate. The proposed role of altered insular processing informed the choice of search language. The outcome of this investigation was correspondence between reported experiences.")
    heading(d, "1   Archive collection and thread selection")
    para(d, "The collector paged backwards through Arctic Shift’s archive of r/covidlonghaulers from a fixed UTC cutoff, with no lower date bound. The November 2026 scan screened 123,510 post records and retained 102,510 distinct posts after filtering and deduplication by post ID. Removed posts, placeholder bodies, empty titles and records from other subreddits were ineligible. A titled post with an empty body remained eligible. Counts by reason for exclusion are unavailable.")
    para(d, "The 11 case-informed queries covered sensations (palpitations), a bodily state (wired) and interpretations a writer might give that state (anxiety). The collector case-folded and tokenized each phrase and matched consecutive whole words within the title or body. Punctuation could separate words. Every matching post entered the sample once, regardless of how many phrases it matched.")
    caption(d, "Table 1", "Reach and unique contribution of each search phrase among the 17,140 selected posts.", table=True)
    table(d, ["Search phrase", "Matching posts", "% of selected", "Only this phrase"],
          [(r["phrase"], f'{int(r["posts"]):,}', pct(int(r["posts"]), POSTS), f'{int(r["exclusive_posts"]):,}') for r in QUERIES],
          [2.05, 1.4, 1.4, 1.55], numeric=(1, 2, 3))
    small(d, "A phrase’s unique contribution is the number of posts that would fall outside the fixed selection if that phrase were removed and all others retained. The 21,010 memberships cover 13,922 posts matching one phrase and 3,218 matching several. Percentages can sum to more than 100%.")
    para(d, "The archive snapshot closed on 27 November 2026. Selected posts dated from 24 July 2020 through 25 November 2026 UTC. The collector retained all available eligible comments in the selected threads, including nested replies without query terms. It deduplicated comments by thread and comment ID and retained parent links. The final corpus comprised 17,140 posts and 364,009 comments.")
    sources(d, [("Collection protocol", "PIPELINE.md"), ("Archive counts and query yields", "COLLECTION_STATS.md")])

    heading(d, "2   Model review and identification criteria", new_page=True)
    para(d, "The coordinator and up to four parallel native Codex workers used GPT-6.2-Sol with medium reasoning and the default service configuration. The production instruction authorized full-corpus processing without a separate pilot or model comparison. Each post or comment received one primary reading assignment. A worker read its complete assignment in pages and could consult the exported thread, parent chain and marked context rows to resolve references.")
    para(d, "The prompt required the worker to identify the writer’s own experience, attach each observation to a primary message, and return a structured record with a verbatim evidence span, feature code, assertion, provenance and local episode label where supported. For a contextual endorsement it also recorded the supporting message and span. A specific agreement with a parent could support the endorsed features. A reply about another person could not supply personal evidence.")
    caption(d, "Table 2", "Operational definitions used to group everyday descriptions.", table=True)
    table(d, ["Domain", "Evidence required", "Insufficient on its own"], [
        ("A   Bodily alarm", "Sustained or recurrent bodily activation, a wired state or involuntary vigilance.", "Momentary startle or the word anxiety."),
        ("B   Diffuse discomfort", "Widespread pain or internal tension, or inability to feel physically comfortable.", "One localized pain or fatigue alone."),
        ("C   Internal awareness", "Bodily processes or bodily presence described as unusually salient or intrusive.", "Breathlessness or fast heartbeat without evidence of heightened awareness.")],
        [1.35, 2.8, 2.25])
    heading(d, "3   From evidence spans to personal presentations")
    para(d, "Assertion and provenance were recorded separately. Clear and reasonably interpreted evidence contributed to the inclusive counts. Ambiguous reports and explicit denials were retained separately. Silence left a feature unknown. The vocabulary also covered individual sensations, symptom timing, conscious worry and secondary distress, modifiers, function and treatment. Fatigue, post-exertional malaise, cognitive complaints and sleep disturbance could coexist with any domain.")
    para(d, "A local episode grouped observations that described one personal presentation within a message. Across messages the model could propose a link only when account identity and narrative evidence supported continuity. Python joined episodes connected by supported links and isolated observations with unresolved timing. Posting dates alone could not establish simultaneity. The recorded procedure supports episode linkage. We found no specification or fitted parameters for a separate state-switch model.")
    para(d, "For example, one writer could describe bodily alarm in an earlier illness episode and pain in a later one. Both would count in that account’s selected history. Counting the two together in one presentation required evidence connecting the reports. The history counts include this writer for both domains. The episode-based comparison counts the pair only when the text connects the two experiences.")
    sources(d, [("Worker prompt and output schema", "analysis/protocol-v1.md"), ("Protocol clarification", "analysis/protocol-v1.1-clarification.md"), ("Counting definitions", "docs/data-dictionary.md")])

    heading(d, "4   Processing and quality control", new_page=True)
    para(d, "SQLite stored primary assignments, accepted observations and episode links. The run began on 2 December 2026 at 00:58 UTC and finished on 4 December. After a subscription-limit interruption, four interrupted batches were reviewed and accepted. All 2,681 batches reached acceptance. Context passages supported interpretation without adding duplicate primary observations.")
    para(d, "The core definitions remained fixed. From batch 15, instructions clarified therapeutic intent and attribution of regimen effects. From batch 19, explicit links to the same writer’s exported contributions could support continuity. From batch 185, larger assignments reduced repeated setup. These operational changes may affect comparability where the relevant context or clarification mattered.")
    para(d, "Acceptance checks verified that workers had seen the assigned source text, covered all primary IDs and supplied valid codes, account attribution and exact evidence spans. Targeted source checks included interpreted findings, endorsements, headline matches and messages without findings. The corrected ledger includes 44 observation corrections and four episode-link corrections. Eighteen inclusive links had an endpoint without matching observations and contributed no joins.")
    heading(d, "5   Counting rules and secondary analyses")
    para(d, "We used a keyed hash of the case-folded username to group messages. Accounts with missing identifiers contributed no account counts. For each identifiable account we took the union of features supported anywhere in its selected posts and comments. Each feature or pair counted once per account. A pair could span years or distinct episodes. Conditional percentages use all accounts reporting the stated anchor. Overall percentages use all 32,401 identifiable accounts.")
    para(d, "The original protocol emphasized overlap within one linked presentation and also counted domains across account history. After inspecting both distributions, we chose the broader account-history measure to lead this report. It answers whether the same writers described the features at any point in the corpus. We retained the original same-presentation comparison to quantify how often the narrative connected them. Both use the same inclusive evidence rule.")
    para(d, "Secondary analyses counted additional features anywhere in accounts reporting all three domains. We also partitioned supporting accounts by evidence in opening posts only, replies only or both. These analyses reused the corrected annotations.")
    heading(d, "6   Reproducibility and limits")
    para(d, "The public research database contains message keys, corrected codes, evidence offsets and episode links. The aggregation script regenerates the 12 final CSV tables from this snapshot. Source text can be located in the canonical thread exports. Re-running collection against a changing archive or asking the model to classify text again may produce different results.")
    para(d, "Selection favored the 11 phrases and participation in one community. The archive flagged 964 threads with possible comment gaps and 1,983 replies lacked a saved parent. Accounts may represent the same person, and diagnoses and physiological measurements were unverified. Structural and targeted source checks provide no estimate of clinical precision, recall or inter-rater agreement. Population prevalence and the proposed neurological mechanism require independent evidence.")
    sources(d, [("Production methods", "docs/analysis-methods.md"), ("Database replay", "docs/reproducibility.md"), ("Research database schema", "data/README.md")])
    d.save(REPORTS / "Methods.docx")


def results():
    d = document("Results", "Symptom overlap with a neurological Long COVID case")
    para(d, f'Among {ACCOUNTS:,} identifiable accounts, {NESTED[2]:,} ({pct(NESTED[2], ACCOUNTS)}) described at least two of the patient’s three broad symptom domains somewhere in their selected posts and comments. All three appeared in {NESTED[3]} histories, including {LINKED_TRIPLES} with evidence linking them in one personal presentation. The history measure allows symptoms to have occurred at different times.')
    heading(d, "1   Who and what entered the analysis")
    caption(d, "Table 1", "Selection, review and attribution in the frozen archive.", table=True)
    table(d, ["Measure", "Count", "Denominator and interpretation"], [
        ("Selected opening posts", f"{POSTS:,}", "16.7% of 102,510 distinct retained posts"),
        ("Saved comments", f"{COMMENTS:,}", "95.5% of 381,149 reviewed messages"),
        ("Messages with a coded observation", f'{UNITS["relevant_messages"]:,}', "46.9% of 381,149 reviewed messages"),
        ("Identifiable accounts with any coded observation", f'{UNITS["relevant_distinct_accounts"]:,}', "72.0% of 32,401 identifiable accounts")],
        [2.4, .85, 3.15], numeric=(1,))
    small(d, "Any coded observation includes supported reports, uncertainty and explicit denial. One message could yield several of the 618,097 observations. Repeated messages do not increase the count of distinct accounts for a feature.")
    para(d, "Anxiety was the most frequent of the 11 search phrases. It matched 9,005 posts (52.5% of 17,140), including 6,602 that matched none of the other ten phrases. Headaches (3,837 posts) and palpitations (2,817) were the next most frequent. These counts describe retrieval language. Coding bodily alarm depended on what the writer described or endorsed. Methods Table 1 gives the full query distribution.")
    heading(d, "2   What replies contributed")
    figure(d, "report-source", 1, "Source of supporting evidence for five case-relevant features. Each bar partitions distinct accounts reporting that feature across all selected threads. The percentage is the fraction with support only in replies. Total accounts appear at right.")
    r=ORIGINS["pounding_heartbeat"]
    para(d, f'For pounding heartbeat, {int(r["reply_only"]):,} of {FEATURES["pounding_heartbeat"]:,} accounts supplied supporting evidence only in comments. Across all five features, a majority of reporting accounts contributed their evidence exclusively in replies. Restricting review to opening posts would have missed those accounts for the respective feature.')
    sources(d, [("Corpus coverage", "results/coverage.csv"), ("Reporting units", "results/reporting_units.csv"), ("Message and account fields", "data/README.md")])

    heading(d, "3   Specific parallels with the clinical presentation", new_page=True)
    para(d, "The patient distinguished the force of a heartbeat from its speed and described breathing as both effortful and difficult to ignore. Other case features included scalp burning, exaggerated startle, discomfort with light touch and bodily alarm without initiating worry. Table 2 uses the closest available codes. Head pressure and burning in the head are broader categories than a diagnosed headache type or a scalp-specific finding.")
    caption(d, "Table 2", "Features reported anywhere in the same account’s selected history. Parentheses give the marginal counts. The final column divides accounts reporting both by accounts reporting the first feature.", table=True)
    pair_rows=[]
    for a,b in PAIRS:
        count=MATRIX[a][b]
        pair_rows.append((f"{label(a)} ({FEATURES[a]:,})", f"{label(b)} ({FEATURES[b]:,})",
                          f"{count:,}", pct(count, FEATURES[a])))
    table(d, ["First feature", "Second feature", "Both, n", "% of first"], pair_rows,
          [2.15, 2.67, .78, .8], numeric=(2,3))
    breathing = MATRIX["air_hunger"]["breathing_awareness"]
    para(d, f'Of {FEATURES["breathing_awareness"]:,} accounts describing heightened breathing awareness, {breathing:,} ({pct(breathing, FEATURES["breathing_awareness"])}) also reported air hunger in their selected history. Looking in the opposite direction, {pct(breathing, FEATURES["air_hunger"])} of the {FEATURES["air_hunger"]:,} accounts reporting air hunger also described heightened awareness. Timing and physiological measurements were not independently verified.')
    figure(d, "domain-correlates", 2, "Percentage of accounts with the row feature that also described the column domain anywhere in their selected history. Denominators are the row counts. Domains and row features can overlap in meaning.")
    para(d, "Breathlessness alone was insufficient for the internal-awareness code. The comparison shows how often each description appeared in the same writer’s history. Some concrete sensations helped define a domain, which limits interpretation of these percentages as independent associations.")
    sources(d, [("Feature counts", "results/feature_counts.csv"), ("Account-history pair counts", "docs/companion/tables/history_pairs.csv")])

    heading(d, "4   Extent of overlap in selected account histories", new_page=True)
    para(d, "Bodily alarm (A), diffuse discomfort (B) and intrusive internal sensations (C) summarize different aspects of the case. Each region in Figure 3 represents writers reporting exactly that set of domains. Table 3 gives both the mutually exclusive counts and cumulative thresholds.")
    figure(d, "domain-intersections", 3, "Distinct accounts reporting each exact set of domains anywhere in the selected material. Circle areas are schematic. Dates of posting do not establish symptom onset or simultaneity.")
    caption(d, "Table 3", "Number of domains supported anywhere in the selected history. Cumulative percentages use all 32,401 identifiable accounts.", table=True)
    table(d, ["Domains reported", "Exactly this many", "At least this many", "% at or above"], [
        (str(k), f"{EXACT[k]:,}", f"{NESTED[k]:,}", pct(NESTED[k], ACCOUNTS)) for k in (1,2,3)],
        [1.55, 1.65, 1.68, 1.52], numeric=(1,2,3))
    para(d, f'Under the original same-presentation rule, {LINKED_TRIPLES} of the {NESTED[3]} accounts ({pct(LINKED_TRIPLES, NESTED[3])}) connected all three domains. In {EVIDENCE["single_message_episode"]}, a single message-local episode supported all three. The other {EVIDENCE["requires_cross_message_linkage"]} required links across messages. For the remaining {EVIDENCE["history_without_coherent_triple"]} accounts the available text left the three-way relationship unresolved or placed features in separate presentations.')
    heading(d, "5   Clinical variation across the three-domain histories")
    para(d, f'The patient described preserved exercise capacity and an absence of fatigue and post-exertional malaise (PEM). Of the {NESTED[3]} accounts reporting all three domains, {COMPANIONS["fatigue_or_pem"]} ({pct(COMPANIONS["fatigue_or_pem"], NESTED[3])}) also reported fatigue or PEM somewhere in the selected history. Fatigue appeared in {COMPANIONS["fatigue"]}, PEM in {COMPANIONS["pem"]}, and both in {COMPANIONS["fatigue_and_pem"]}. Sleep disturbance appeared in {COMPANIONS["sleep_disturbance"]} and cognitive complaints in {COMPANIONS["cognitive_complaint"]}. Silence about a symptom leaves its status unknown.')
    para(d, "These histories identify recurring elements of the clinical case within a query-selected community. Prolific writers have more opportunities to report each feature. Population frequency and the proposed neurological mechanism require independent evidence.")
    sources(d, [("Overlap distribution", "results/overlap.csv"), ("History intersections", "results/core_combinations.csv"), ("Additional features", "docs/companion/tables/history_triple_features.csv")])
    d.save(REPORTS / "Results.docx")


if __name__ == "__main__":
    methods()
    results()
