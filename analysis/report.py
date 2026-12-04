"""Generate the black-and-white clinician PDF from the reproducible tables."""
import argparse
import csv
from html import escape
import json
from functools import partial as bind

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from aggregate import RESULTS, SYMPTOMS
from ledger import STATE

LABELS = {'A':'Persistent bodily alarm','B':'Diffuse bodily discomfort','C':'Heightened internal bodily awareness',
          'pem':'Post-exertional malaise', 'head_pressure':'Head pressure / tight-band headache',
          'normal_rate_during_symptoms':'Normal or non-high rate during symptoms'}
TITLE = ParagraphStyle('Title', fontName='Helvetica-Bold', fontSize=22, leading=24, spaceAfter=12)
HEADING = ParagraphStyle('Heading', fontName='Helvetica-Bold', fontSize=13, leading=16, spaceBefore=12, spaceAfter=6)
BODY = ParagraphStyle('Body', fontName='Helvetica', fontSize=10.4, leading=14.5, spaceAfter=9)
SMALL = ParagraphStyle('Small', parent=BODY, fontSize=8.5, leading=11, spaceAfter=0)
CELL = ParagraphStyle('Cell', parent=SMALL, fontSize=9.6, leading=12)
HEADER = ParagraphStyle('Header', parent=CELL, fontName='Helvetica-Bold')


def label(code):
    return LABELS.get(code, code.replace('_', ' ').capitalize())


def read_table(directory, name):
    with (directory / (name + '.csv')).open(newline='', encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def n(value):
    return f'{int(value):,}'


def paragraph(text, style=BODY):
    return Paragraph(escape(text), style)


def table(headers, rows, widths):
    data = [[paragraph(v, HEADER) for v in headers]]
    data.extend([paragraph(str(v), CELL) for v in row] for row in rows)
    return Table(data, colWidths=widths, hAlign='LEFT', repeatRows=1, style=TableStyle([
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8e8e8')),
        ('LINEBELOW',(0,0),(-1,0),0.7,colors.black),
        ('LINEBELOW',(0,1),(-1,-1),0.3,colors.HexColor('#b0b0b0')),
        ('VALIGN',(0,0),(-1,-1),'TOP'),
        ('TOPPADDING',(0,0),(-1,-1),5), ('BOTTOMPADDING',(0,0),(-1,-1),5)]))


def render(directory, pdf, metadata, *, partial=False):
    read = bind(read_table, directory)
    coverage = {(r['domain'],r['measure']):int(r['count']) for r in read('coverage')}
    units = {r['measure']:int(r['count']) for r in read('reporting_units')}
    overlap = {(r['support'],int(r['core_count'])):r for r in read('overlap')}
    feature_rows = [r for r in read('feature_counts') if r['highest_inclusive_overlap']=='all'
                    and r['support']=='inclusive' and r['provenance']=='any']
    total = sum(v for (domain,_),v in coverage.items() if domain == 'message')
    pending = sum(coverage.get(('message',s),0) for s in ('pending','failed'))
    available_processed = sum(coverage.get(('message',s),0) for s in ('findings','no_finding'))
    if pending and not partial:
        raise SystemExit('Use --partial for unresolved processing coverage')
    unavail = coverage.get(('message','unavailable'),0)
    heading = 'Partial analysis' if partial else 'Production analysis'
    story = [paragraph(heading.upper(), SMALL),
             paragraph('Long COVID symptom reporting in Reddit accounts', TITLE)]
    strong = overlap['inclusive',3]['highest_coherent_accounts']
    if available_processed:
        story.append(paragraph(
            f'{n(strong)} accounts reported all three core features in a coherent personal presentation. '
            f'The denominator for the overlap distribution is {n(units["relevant_distinct_accounts"])} '
            'distinct accounts with at least one extracted observation.'))
    else:
        story.append(paragraph('Clinical counts are unavailable because no messages have completed semantic review.'))
    story.append(paragraph(
        f'Extraction covered {n(available_processed)} of {n(total)} exported messages. '
        f'{n(pending)} were pending or failed and {n(unavail)} were unavailable. '
        f'The export includes {n(coverage["collection","posts"])} posts and '
        f'{n(coverage["collection","comments"])} saved comments.'))
    if partial:
        story.append(paragraph('Batches follow the fixed source order. These counts describe the accepted portion at the time of this report.'))
    story.append(paragraph('Highest coherent overlap per account', HEADING))
    story.append(table(('Core domains', 'Within one presentation', 'Anywhere in account history'),
        [(str(k), n(overlap['inclusive',k]['highest_coherent_accounts']),
          n(overlap['inclusive',k]['account_ever_accounts'])) for k in range(4)], (125,175,186)))
    story.append(Spacer(1,9))
    story.append(paragraph(
        'The core features are persistent bodily alarm, diffuse bodily discomfort and heightened internal '
        'bodily awareness. Account-ever counts can combine features documented in different episodes. '
        'A zero overlap category can include associated symptoms. The overlap count describes reported features and carries no diagnostic or severity interpretation.'))
    story.append(paragraph('Core features reported', HEADING))
    story.append(table(('Feature','Accounts','Messages'),
        [(label(r['feature']),n(r['distinct_accounts']),n(r['relevant_messages']))
         for r in feature_rows if r['feature'] in 'ABC'], (324,81,81)))
    story.append(Spacer(1,12))
    story.append(paragraph(
        f'{n(units["relevant_messages"])} relevant messages contained {n(units["observations"])} observations. '
        f'{n(units["unattributable_messages_with_findings"])} relevant messages had no account ID. '
        'The message counts include those contributions.'))

    story.extend((PageBreak(),paragraph('Symptoms reported together', TITLE),
        paragraph('Cells show distinct accounts reporting both features in a coherent personal presentation. '
                  'The diagonal gives accounts with the individual feature. A zero indicates no observed pair '
                  'among accepted records. Silent or unprocessed messages leave the status unknown.')))
    matrix = {r['feature']:r for r in read('coreporting_matrix')}
    codes = list('ABC')
    codes += sorted((c for c in matrix if c not in codes),
                    key=lambda c:(-int(matrix[c][c]),c))[:7]
    top = max((int(matrix[a][b]) for a in codes for b in codes), default=0)
    grid = [['']+[str(i+1) for i in range(len(codes))]]
    style = [('ALIGN',(0,0),(-1,-1),'CENTER'), ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),
             ('FONTNAME',(0,1),(0,-1),'Helvetica-Bold'), ('FONTSIZE',(0,0),(-1,-1),8),
             ('GRID',(0,0),(-1,-1),.3,colors.HexColor('#999999'))]
    for i,a in enumerate(codes,1):
        grid.append([str(i)]+[n(matrix[a][b]) for b in codes])
        for j,b in enumerate(codes,1):
            v = int(matrix[a][b])
            shade = 1 - 0.6 * (v/top)**0.4 if top else 1
            if shade < .52:
                style.append(('TEXTCOLOR',(j,i),(j,i),colors.white))
            style.append(('BACKGROUND',(j,i),(j,i),colors.Color(shade,shade,shade)))
    story.append(Table(grid, colWidths=[35]*len(grid[0]), rowHeights=[20]*len(grid),
                       style=TableStyle(style), hAlign='LEFT'))
    story.append(Spacer(1,6))
    story.append(paragraph('   ·   '.join(f'{i} {label(c)}' for i,c in enumerate(codes,1)), SMALL))
    associated = read('associated_combinations')
    pairs = sorted((r for r in associated if not r['feature_3']),
                   key=lambda r:-int(r['coherent_accounts']))[:2]
    triples = sorted((r for r in associated if r['feature_3']),
                     key=lambda r:-int(r['coherent_accounts']))[:2]
    extensions = sorted((r for r in read('three_core_extensions')
                         if r['additional_feature'] in SYMPTOMS and int(r['coherent_accounts'])>0),
                        key=lambda r:-int(r['coherent_accounts']))[:4]
    for title, entries, cols in (
            ('Most reported associated symptom pairs and triples', pairs + triples, ('feature_1','feature_2','feature_3')),
            ('Additional symptoms in the full three-core pattern', extensions, ('additional_feature',))):
        story.append(paragraph(title, HEADING))
        if entries:
            story.append(table(('Features','Accounts'),
                [(' + '.join(label(r[col]) for col in cols if r[col]),n(r['coherent_accounts']))
                 for r in entries], (400,86)))
        else:
            story.append(paragraph('No such combination appears in the accepted records.'))
    story.append(Spacer(1,8))
    story.append(paragraph('The tables describe recurring combinations. Selective reporting and unknown symptom '
                           'status limit interpretation beyond those combinations.', SMALL))

    story.extend((PageBreak(),paragraph('Treatment reports and methods', TITLE),
                  paragraph('Named interventions reported as used', HEADING)))
    interventions = [r for r in read('treatment_response') if r['highest_inclusive_overlap']=='all' and r['name_scope']=='named']
    uses = sorted((r for r in interventions if r['response_or_actual_use']=='actual_use'),
                  key=lambda r:-int(r['distinct_accounts']))[:7]
    if uses:
        outcomes = {(r['treatment'],r['response_or_actual_use']):r['distinct_accounts'] for r in interventions}
        shown = ['benefit','temporary','no_benefit','worsening','mixed','unknown']
        story.append(table(('Intervention','Used','Benefit','Temporary','No benefit','Worse','Mixed','Unknown'),
            [(r['treatment'],n(r['distinct_accounts']),*(n(outcomes.get((r['treatment'],s),0)) for s in shown))
             for r in uses], (123,43,48,70,51,43,43,65)))
        story.append(Spacer(1,8))
        story.append(paragraph('An account may report multiple outcomes for a treatment. The full table includes '
                               'adverse effects counts. These observational reports cannot establish efficacy.'))
    else:
        story.append(paragraph('The accepted records contain no attributable reports of treatment use.'))
    story.append(paragraph('Collection and method', HEADING))
    story.append(paragraph(
        'The archive scan covered 123,510 records and retained 102,510 distinct r/covidlonghaulers posts. '
        'All 17,140 posts matching any of 11 title or body phrases entered review (16.7% of retained posts). '
        'The 21,010 query memberships overlap across those threads. Every saved comment was eligible, '
        'including replies that used none of the search phrases.'))
    story.append(paragraph(
        'Native Codex GPT-6.2-Sol workers using medium reasoning reviewed disjoint batches. '
        'The run used the local default service setting. The extraction accepted clearly stated or '
        'reasonably interpreted personal reports and contextual endorsements. Explicit denials and '
        'ambiguity were tracked separately. The highest coherent category counts each account once.'))
    story.append(paragraph(
        f'{n(coverage["collection","flagged_threads"])} threads carry possible comment gaps and '
        f'{n(coverage["collection","missing_comment_parents"])} saved replies have no local parent. '
        'The account ID is the practical proxy for an individual. Accounts and illness histories lack '
        'clinical verification. A bounded source check can identify examples of extraction errors. '
        'No measured sensitivity or precision is available. The selected self-reports do not establish '
        'prevalence, diagnosis, insular dysfunction, or a mechanism.'))
    run = json.loads(metadata.read_text())
    story.append(paragraph('Run started '+run['start_utc'][:16].replace('T',' ')+' UTC. See the accompanying '
                           'methods and CSV tables for extraction and counting definitions.', SMALL))

    def footer(canvas, doc):
        canvas.setFont('Helvetica',8)
        canvas.drawString(55,30,heading+'  |  November 2026 Reddit export')
        canvas.drawRightString(A4[0]-55,30,str(doc.page))

    pdf.parent.mkdir(exist_ok=True)
    temporary = pdf.with_suffix('.tmp')
    SimpleDocTemplate(str(temporary), pagesize=A4, invariant=1, topMargin=43, bottomMargin=48,
                      leftMargin=54, rightMargin=54, title='Long COVID symptom reporting in Reddit accounts',
                      author='Long COVID case report analysis').build(story, onFirstPage=footer, onLaterPages=footer)
    temporary.replace(pdf)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--partial', action='store_true')
    modes.add_argument('--public', action='store_true', help='Render public tables to work/clinician-report.pdf')
    args = parser.parse_args()
    if args.public:
        directory = RESULTS.parent.parent / 'results'
        render(directory, directory.parent/'work'/'clinician-report.pdf', directory/'snapshot.json')
    else:
        directory = RESULTS/'partial' if args.partial else RESULTS
        filename = 'partial_results.pdf' if args.partial else 'results.pdf'
        render(directory, directory/filename, STATE/'run.json', partial=args.partial)
