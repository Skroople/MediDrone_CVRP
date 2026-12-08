from pathlib import Path
import math, csv, json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'m1'
SEED=18741
with (ROOT/'data'/'team'/'clinics_seed_18741.csv').open(newline='',encoding='utf-8') as f:
    rows=[[int(r['clinic']),float(r['x']),float(r['y']),int(r['cluster_0_uniform']),int(r['demand'])] for r in csv.DictReader(f)]
total=sum(row[4] for row in rows); K=math.ceil(total/100)+1
eu=sum(row[1]<500 for row in rows)
fig,ax=plt.subplots(figsize=(7.3,4.45))
ax.axvspan(0,500,color='#edf4fa'); ax.axvspan(500,1000,color='#f6f1e9')
for side,color,label in [(True,'#246494',f'European side ({eu})'),(False,'#b46a24',f'Asian side ({100-eu})')]:
    pts=[r for r in rows if (r[1]<500)==side]
    ax.scatter([r[1] for r in pts],[r[2] for r in pts],s=27,c=color,label=label,edgecolor='white',linewidth=.4)
uniform=rows[80:]
ax.scatter([r[1] for r in uniform],[r[2] for r in uniform],s=60,facecolors='none',edgecolors='#333333',linewidth=.7,label='Uniform customers (20)')
ax.axvline(500,color='#667788',ls='--',lw=1)
ax.scatter([500],[500],marker='*',s=180,c='black',label='Depot (500, 500)',zorder=5)
ax.set(xlim=(0,1000),ylim=(0,1000),xlabel='x coordinate',ylabel='y coordinate')
ax.set_aspect('equal'); ax.grid(alpha=.15); ax.legend(loc='center left',bbox_to_anchor=(1.02,.5),frameon=False,fontsize=9)
fig.tight_layout(); fig.savefig(OUT/'clinic_plot.png',dpi=220); plt.close(fig)

doc=Document(); sec=doc.sections[0]
sec.page_height=Inches(11.69); sec.page_width=Inches(8.27)
sec.top_margin=sec.bottom_margin=Inches(.65); sec.left_margin=sec.right_margin=Inches(.72)
normal=doc.styles['Normal']; normal.font.name='Calibri'; normal.font.size=Pt(10.5)
normal.paragraph_format.space_after=Pt(6); normal.paragraph_format.line_spacing=1.05
for border in list(doc.styles.element.iter(qn('w:pBdr'))):
    border.getparent().remove(border)
doc.styles['Caption'].font.color.rgb=RGBColor(0,0,0)
doc.styles['Caption'].font.bold=False
for name,size in [('Title',20),('Heading 1',13),('Heading 2',11)]:
    st=doc.styles[name]; st.font.name='Calibri'; st.font.size=Pt(size); st.font.color.rgb=RGBColor(0,0,0)
    st.paragraph_format.space_before=Pt(10); st.paragraph_format.space_after=Pt(5)
doc.core_properties.title='CMP3005 M1 Theory and Team Instance'
doc.core_properties.author='Yiğit Erel; Ahmet Enes Dağ; Enes Kurt; Mirac Mert Güler'
def p(t,style=None): return doc.add_paragraph(t,style)
def h(t): doc.add_heading(t,1)
def eq(t):
    para=p(t); para.paragraph_format.left_indent=Inches(.15); para.paragraph_format.space_after=Pt(7)
    return para
doc.add_heading('MediDrone Istanbul CVRP',0)
p('CMP3005 Analysis of Algorithms | Milestone 1 | Fall 2026–2027')
p('Yiğit Erel (***3739) · Ahmet Enes Dağ (***5258)\nEnes Kurt (***6791) · Mirac Mert Güler (***2953)')
p('We model the delivery of medical supplies from a central laboratory to 100 clinics as a capacitated vehicle routing problem (CVRP). This report defines the optimization and decision problems, sketches their complexity proofs, and specifies our reproducible team instance. It establishes the theory and data needed before implementing the routing algorithms.')
h('1 Problem definition')
p('Let G = (V, E) be a complete undirected graph with V = {0, 1, …, n}. Vertex 0 is the depot and C = {1, …, n} is the set of clinics. Clinic i has integer demand qᵢ with 1 ≤ qᵢ ≤ Q. There are at most K identical vehicles, each with capacity Q. Edge costs d(i, j) are symmetric and satisfy the triangle inequality.')
p('A route r = (0, v₁, …, vₜ, 0) visits distinct clinics and returns to the depot. Its load and cost are:')
eq('load(r) = Σᵢ∈r qᵢ      cost(r) = d(0, v₁) + Σⱼ₌₁ᵗ⁻¹ d(vⱼ, vⱼ₊₁) + d(vₜ, 0).')
p('Let ℛ be the set of all nonempty depot routes whose load is at most Q. For each r ∈ ℛ, let aᵢᵣ = 1 if route r visits clinic i, and 0 otherwise. The following set partitioning model gives a mathematical optimization definition:')
eq('Minimize   Σᵣ∈ℛ cost(r) zᵣ')
eq('subject to   Σᵣ∈ℛ aᵢᵣ zᵣ = 1   for every i ∈ C,\n                  Σᵣ∈ℛ zᵣ ≤ K,      zᵣ ∈ {0, 1}   for every r ∈ ℛ.')
p('The first constraint serves every clinic exactly once; the second limits the fleet. Capacity and depot return are enforced by the definition of ℛ. Although ℛ may be exponentially large, this is a definition rather than a proposed enumeration algorithm.')
p('Decision version. Given (G, d, q, Q, K) and a bound B, does a collection of at most K capacity-feasible depot routes cover every clinic exactly once with total cost at most B? We use the standard finite-encoded decision model, with rational edge costs and bound, for the NP-completeness statements. The generated geometric instance is evaluated numerically using unrounded distances.')
h('2 Membership in NP')
p('A certificate lists the routes and their clinic order. A verifier marks clinic IDs, rejects duplicates or omissions, checks depot endpoints and the number of routes, sums each route’s demand, and recomputes total cost. Since nonempty routes contain n clinics in total and at most n routes, this takes O(n) arithmetic operations and edge lookups, with O(n) auxiliary space. With finite-encoded rational inputs, the bit cost is polynomial in the input length. Thus the decision problem is in NP.')

doc.add_page_break()
h('3 Polynomial reduction sketches')
doc.add_heading('Hamiltonian Cycle to metric TSP',2)
p('Given a simple undirected graph H = (U, F), with m ≥ 3 vertices, build the complete graph on U. Set c(u, v) = 1 when {u, v} ∈ F, and c(u, v) = 2 otherwise, for distinct u and v; set c(u, u) = 0. Choose the TSP bound B = m. Construction takes O(m²) time. These costs are metric: for three distinct vertices every direct cost is at most 2 and the sum of two costs is at least 2; repeated-vertex cases are immediate.')
p('If H has a Hamiltonian cycle, its m edges produce a TSP tour of cost m. Conversely, every Hamiltonian tour uses m edges of cost at least 1. A tour of cost at most m must use only cost-1 edges, so it is a Hamiltonian cycle in H. Hence Hamiltonian Cycle ≤ₚ metric TSP.')
doc.add_heading('Metric TSP to CVRP',2)
p('Take a metric TSP instance with m vertices and bound B. Designate any vertex as depot 0; the other n = m − 1 vertices become clinics. Preserve all distances and B, set qᵢ = 1 for every clinic, Q = n, and K = 1. This transformation is polynomial and preserves the metric.')
p('Every TSP tour is a feasible single CVRP route of the same cost, since its total demand is n. Conversely, a feasible CVRP solution must serve all n clinics using its only vehicle; it is therefore a Hamiltonian depot tour of the same cost. The answers coincide. Composing polynomial constructions remains polynomial because a polynomial-size first output is processed in polynomial time by the second transformation. Thus metric CVRP is NP-hard, and its finite-encoded decision version is NP-complete.')
doc.add_heading('Bin Packing inside fleet feasibility',2)
p('Take a Bin Packing decision instance with positive integer item sizes a₁, …, aₙ ≤ C, bin capacity C and at most k bins. Create one clinic per item, set qᵢ = aᵢ, Q = C and K = k. Choose any complete metric, for example d(i, j) = 1 for distinct vertices, because distance is ignored. This construction is polynomial. A packing into at most k bins gives one depot route per nonempty bin in any order. Conversely, the clinic sets of at most k capacity-feasible routes give a valid packing. Fleet feasibility is also in NP by checking this partition, so it is NP-complete.')
p('This means that even obtaining a feasible initial solution can be hard in general. A capacity-respecting ordering or greedy merge can still require too many vehicles. Our later GA decoder and Tabu Search must check both capacity and the fleet limit; a total-capacity lower bound alone does not guarantee feasibility.')
h('4 The Bosphorus penalty remains metric')
p('Let s(i) = 0 when xᵢ < 500 and s(i) = 1 otherwise, including the depot at x₀ = 500. Define δ(i, j) = |s(i) − s(j)| and e(i, j) as Euclidean distance. The project cost is d(i, j) = e(i, j) + 150δ(i, j). Both terms are symmetric and nonnegative. For any vertices i, j, k:')
eq('e(i, k) ≤ e(i, j) + e(j, k),      δ(i, k) ≤ δ(i, j) + δ(j, k).')
p('The second inequality follows from the triangle inequality for absolute values. Multiplying it by 150 and adding the Euclidean inequality gives d(i, k) ≤ d(i, j) + d(j, k). Also d(i, i) = 0; distinct generated coordinates give positive off-diagonal costs. Therefore the crossing surcharge preserves the metric. No nearest-integer rounding is applied to the team instance; CVRPLIB’s rounding convention is a separate benchmark rule.')

doc.add_page_break()
h('5 Team seed and generated instance')
table=doc.add_table(rows=1,cols=3); table.style='Table Grid'
for c,t in zip(table.rows[0].cells,['Team member','Student ID','Last four digits']): c.text=t
for name,sid,last in [('Yiğit Erel','***3739','3739'),('Ahmet Enes Dağ','***5258','5258'),('Enes Kurt','***6791','6791'),('Mirac Mert Güler','***2953','2953')]:
    for c,t in zip(table.add_row().cells,[name,sid,last]): c.text=t
for row in table.rows:
    for c in row.cells:
        for para in c.paragraphs:
            para.paragraph_format.space_after=Pt(3); para.paragraph_format.space_before=Pt(3)
borders=OxmlElement('w:tblBorders')
for edge in ['top','left','bottom','right','insideH','insideV']:
    el=OxmlElement('w:'+edge); el.set(qn('w:val'),'single'); el.set(qn('w:sz'),'4'); el.set(qn('w:color'),'D9D9D9'); borders.append(el)
table._tbl.tblPr.append(borders)
for c in table.rows[0].cells:
    shade=OxmlElement('w:shd'); shade.set(qn('w:fill'),'EDEDED'); c._tc.get_or_add_tcPr().append(shade)
eq('Team seed = 3739 + 5258 + 6791 + 2953 = 18741.')
p('We use one local Python random.Random(18741) generator. The depot is (500, 500). We generate 16 clinics around each of five fixed centers, in this order: (180, 220), (210, 740), (400, 470), (710, 240), (790, 740). For each clinic, x and y are drawn independently with random.gauss, using the center coordinate as the mean and standard deviation 60. Both coordinates are redrawn if either falls outside [0, 1000]. These are generation choices within the brief’s 4–6-cluster rule.')
p('After these 80 clinics, we draw 20 further clinics using uniform(0, 1000), x then y for each clinic. Coordinates retain their generated precision. Only after all coordinates are generated, we draw each demand with randint(1, 30), in clinic order. This fixes the random-call order for reproducibility. The crossing penalty is P = 150 and vehicle capacity is Q = 100.')
p(f'The generated total demand is {total}; hence K = ⌈{total}/100⌉ + 1 = {K}. There are {eu} European-side and {100-eu} Asian-side clinics. The demand range is {min(r[4] for r in rows)}–{max(r[4] for r in rows)}. The chosen K follows the brief; it is not a proof that the instance can be packed into K routes.')
doc.add_picture(str(OUT/'clinic_plot.png'),width=Inches(6.7))
cap=p('Figure 1. Team instance with 100 clinics and depot. Outlined points are the 20 uniform customers. The dashed line marks x = 500; the depot is assigned to the Asian side by the specified boundary rule.'); cap.style='Caption'; cap.paragraph_format.space_after=Pt(6)
doc.add_heading('Source and AI assistance',2)
p('Source: G. Eroğlu, CMP3005 Term Project 2026–27, Sections 2, 4, 5 and 7, supplied course brief. The constructions and metric argument above are stated explicitly for verification. AI assistance: OpenAI ChatGPT/Codex supported the report draft, proof exposition, instance generation and figure preparation. Team members should review and be able to explain all submitted material; the final report must include the detailed AI usage appendix required by the brief.')
doc.save(OUT/'CMP3005_M1_Report_Seed_18741.docx')
print(json.dumps({'seed':SEED,'demand':total,'K':K,'european':eu,'asian':100-eu,'docx':str(OUT/'CMP3005_M1_Report_Seed_18741.docx')}))
