from pathlib import Path
import json,re,html,subprocess,copy
from PIL import Image as PI
from fontTools.ttLib import TTFont as FT
from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.cu2quPen import Cu2QuPen
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,Image,KeepTogether,PageBreak,CondPageBreak
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
O=Path(__file__).resolve().parents[1];R=O;D=O/'docs';F=D/'figures';obj=json.loads((D/'report-content.json').read_text())
(R/'tmp').mkdir(exist_ok=True)
base='graph [rankdir=TB,bgcolor="white",pad="0.15",nodesep="0.35",ranksep="0.25"]; node [shape=box,style="solid",fillcolor="white",color="black",fontname="Noto Serif CJK KR",fontsize=12,margin="0.14,0.09"]; edge [color="black",fontname="Noto Serif CJK KR",fontsize=10];'
dots={
'architecture':'''pc [label="실습 PC · 브라우저 / k6\nVPN + LB2 SSH 터널"]; vip [label="서비스 VIP"]; lb1 [label="LB1 · Nginx / Keepalived\n평상시 활성"]; lb2 [label="LB2 · Nginx / Keepalived\n대기"]; a1 [label="APP1 · 화면 + API\nFlask / Gunicorn"]; a2 [label="APP2 · 화면 + API\nFlask / Gunicorn"]; data [label="DATA\nPostgreSQL · Redis · Prometheus"];pc->vip;vip->lb1;vip->lb2[style=dashed,label="장애 시"];lb1->a1;lb1->a2;lb2->a1[style=dashed];lb2->a2[style=dashed];a1->data;a2->data;lb1->lb2[dir=both,style=dotted,label="VRRP"];{rank=same;lb1;lb2;}{rank=same;a1;a2;}''',
'request-flow':'''req[label="조회 POST\n입력·발표 시각 검사"]; auth[label="DB 해시 조회·비밀번호 검증"];cache[label="인증 후 Redis 결과 조회"];db[label="DB 결과 조회\nMISS / OFF / BYPASS"];reply[label="조회 결과 + APP 식별\nCache-Control: no-store"]; req->auth->cache;cache->reply[label="HIT"];cache->db[label="미적중·미사용·오류"];db->reply;''',
'deployment':'''check[label="fmt · validate · TFLint\nplan 확인"];infra[label="Terraform apply\n네트워크·VM·보안 규칙"];data[label="DATA 설치\n역할·스키마·비밀 설정"];app[label="APP1 · APP2 설치\nDB·Redis 인증 설정"];lb[label="LB 설치\nVIP·분산 확인"];verify[label="조회·수집 대상 확인\n최종 전체 plan"];check->infra;infra->data;data->app;app->lb;lb->verify;{rank=same;check;app;lb;}{rank=same;infra;data;verify;}check->app[style=invis];data->verify[style=invis];''',
'incident':'''normal[label="평상시 LB1 활성 / LB2 대기"];stop[label="LB1 Nginx 정지\nLB1 실제 조회 감시 / LB2 VIP 관측"];detect[label="Keepalived 검사 실패\nLB1 VIP 해제"];move[label="LB2 VIP 인계\n응답 재개"];repair[label="LB1 Nginx 시작\nVIP 복귀 확인"];normal->stop->detect->move->repair;'''}
for name,body in dots.items():
 src=F/(name+'.dot');src.write_text('digraph G {'+base+('graph [rankdir=LR];' if name=='deployment' else '')+body+'}')
 for ext in ['png','svg']:subprocess.run(['dot','-T'+ext,'-Gdpi=170',str(src),'-o',str(F/(name+'.'+ext))],check=True)
# New TrueType subsets from the original Korean faces.
alltext=(D/'REPORT.md').read_text()+''.join(chr(i) for i in range(32,127))+'목차 과목 담당 교수 학번 이름 남재현 인프라 설계 및 구축 모의 대학 합격자 조회 서비스 이효빈 32223745'
for weight,name in [('Regular','KR'),('Bold','KRB')]:
 f=FT('/usr/share/fonts/opentype/noto/NotoSerifCJK-'+weight+'.ttc',fontNumber=1);sub=subset.Subsetter();sub.populate(text=alltext);sub.subset(f);order=f.getGlyphOrder();gs=f.getGlyphSet();glyphs={}
 for n in order:
  pen=TTGlyphPen(None);gs[n].draw(Cu2QuPen(pen,max_err=1,reverse_direction=True));glyphs[n]=pen.glyph()
 fb=FontBuilder(f['head'].unitsPerEm,isTTF=True);fb.setupGlyphOrder(order);fb.setupCharacterMap(f.getBestCmap());fb.setupGlyf(glyphs);fb.setupHorizontalMetrics({n:f['hmtx'][n] for n in order});fb.setupHorizontalHeader(ascent=f['hhea'].ascent,descent=f['hhea'].descent);fb.setupNameTable({'familyName':'Admission Serif','styleName':weight,'uniqueFontIdentifier':'AdmissionPlain'+weight,'fullName':'Admission Embedded '+weight,'psName':'AdmissionSerif-'+weight});fb.setupOS2(sTypoAscender=f['OS/2'].sTypoAscender,sTypoDescender=f['OS/2'].sTypoDescender,usWinAscent=f['OS/2'].usWinAscent,usWinDescent=f['OS/2'].usWinDescent);fb.setupPost();fb.setupMaxp();path=R/'tmp'/('report-final-'+weight+'.ttf');fb.save(path);pdfmetrics.registerFont(TTFont(name,str(path)))
pdfmetrics.registerFontFamily('KR',normal='KR',bold='KRB',italic='KR',boldItalic='KRB')
for name,file in [('Mono','DejaVuSansMono.ttf'),('MonoB','DejaVuSansMono-Bold.ttf'),('Math','DejaVuSerif.ttf'),('MathI','DejaVuSerif-Italic.ttf')]:
 pdfmetrics.registerFont(TTFont(name,'/usr/share/fonts/truetype/dejavu/'+file))
W=506.28;blue=colors.black;ink=colors.black;edge=colors.black
body=ParagraphStyle('body',fontName='KR',fontSize=10,leading=12,spaceAfter=6,alignment=4,wordWrap='CJK',textColor=ink,allowWidows=0,allowOrphans=0)
h1=ParagraphStyle('h1',parent=body,fontName='KRB',fontSize=15,leading=20,spaceBefore=22,spaceAfter=14,keepWithNext=True,textColor=blue)
h2=ParagraphStyle('h2',parent=body,fontName='KRB',fontSize=11.5,leading=15,spaceBefore=16,spaceAfter=8,keepWithNext=True,textColor=blue)
cap=ParagraphStyle('cap',parent=body,fontSize=9,leading=11.5,spaceBefore=5,spaceAfter=10,textColor=colors.black)
cell=ParagraphStyle('cell',parent=body,fontSize=9,leading=11.5,spaceAfter=0,alignment=0)
cellhead=ParagraphStyle('cellhead',parent=cell,fontName='KRB')
code=ParagraphStyle('code',parent=body,fontName='Mono',fontSize=8.5,leading=11,leftIndent=9,rightIndent=9,spaceBefore=3,spaceAfter=3)
toc1=ParagraphStyle('toc1',parent=body,fontName='KRB',fontSize=12,leading=13.2,spaceAfter=0,alignment=0,textColor=blue)
toc2=ParagraphStyle('toc2',parent=body,fontSize=12,leading=13.2,leftIndent=13,spaceAfter=0,alignment=0)
pageidx={};figures=[]
def p(s,style=body):
 text=html.escape(s)
 if style in [body,cell,cellhead,cap]:
  pattern=r"(?<![A-Za-z0-9_/])(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.(?:tfvars\.example|tfvars|tfstate|tf|py|md|json|sql|sh|ps1|yml|yaml|conf|service|pgpass|dump|txt|html)(?![A-Za-z0-9_.])"
  text=re.sub(pattern,lambda m:'<font name="MonoB" size="8.5">'+m.group(0)+'</font>' if style is cellhead else '<font name="Mono" size="8.5">'+m.group(0)+'</font>',text)
  text=text.replace('HIT/(HIT+MISS)','<font name="Math" size="12">HIT/(HIT+MISS)</font>')
  text=text.replace('72/U','<font name="Math" size="12">72/<font name="MathI">U</font></font>')
 return Paragraph(text,style)
def title(s,level):
 x=p(s,h1 if level==1 else h2);x.heading_key=s;x.heading_level=level;return x
def tbl(rows):
 n=len(rows[0]);widths={2:[.27,.73],3:[.28,.35,.37],4:[.17,.26,.25,.32],5:[.18,.13,.22,.22,.25],6:[.115,.095,.22,.22,.17,.18]}.get(n,[1/n]*n)
 t=Table([[p(x,cellhead if ri==0 else cell) for x in row] for ri,row in enumerate(rows)],colWidths=[W*x for x in widths],repeatRows=1,hAlign='LEFT');t.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.4,edge),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3)]));return t

def blocks(text):
 a=[];lines=text.splitlines();i=0
 while i<len(lines):
  line=lines[i].strip()
  if not line:i+=1;continue
  if line.startswith('```'):
   i+=1;raw=[]
   while i<len(lines) and not lines[i].startswith('```'):raw.append(lines[i]);i+=1
   if any('├' in row or '└' in row for row in raw):
    tree_style=ParagraphStyle('tree',parent=body,fontName='KR',fontSize=9,leading=12,spaceAfter=0,alignment=0)
    def tree_text(value):
     runs=re.findall(r'[\x00-\x7f]+|[^\x00-\x7f]+',value)
     markup=''.join('<font name="Mono" size="8.5">'+html.escape(run).replace(' ','&#160;')+'</font>' if run.isascii() else html.escape(run) for run in runs)
     return Paragraph(markup,tree_style)
    rows=[]
    for row in raw:
     pieces=re.split(r' {3,}',row,maxsplit=1)
     rows.append([tree_text(pieces[0]),tree_text(pieces[1] if len(pieces)>1 else '')])
    tree=Table(rows,colWidths=[220,W-220],hAlign='LEFT')
    tree.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),4),('TOPPADDING',(0,0),(-1,-1),0),('BOTTOMPADDING',(0,0),(-1,-1),1)]))
    a.extend([KeepTogether([tree]),Spacer(1,8)])
   else:a.append(KeepTogether([p(row,code) for row in raw]))
   i+=1;continue
  if line.startswith('|'):
   rows=[]
   while i<len(lines) and lines[i].strip().startswith('|'):
    vals=[x.strip() for x in lines[i].strip().strip('|').split('|')]
    if not all(re.fullmatch(r'[:\- ]+',x) for x in vals):rows.append(vals)
    i+=1
   t=tbl(rows);a.extend([KeepTogether([t]) if len(rows)<10 else t,Spacer(1,8)]);continue
  if line.startswith('!['):
   m=re.fullmatch(r'!\[(.*)\]\((.*)\)',line);assert m,line;c,rel=m.groups();im=PI.open(D/rel);iw,ih=im.size;stem=(D/rel).stem
   maxh={'app1-vs-app2-cacheon-10rps-vu50-cpu':210,'F09-memory-baseline':185,'F01-service':300,'architecture':320,'request-flow':285,'deployment':160,'incident':250,'S1-failover-timeline':390,'S2-cpu-comparison':445,'S2-memory-comparison':445,'S2-p95-comparison':280}.get(stem,190)
   sc=min(W/iw,maxh/ih);part=[Image(str(D/rel),width=iw*sc,height=ih*sc),p(c,cap)]
   if stem in ['F03-vms-running','F11-vip-return'] and a and isinstance(a[-1],KeepTogether):a[-1]=KeepTogether(a[-1]._content+part)
   else:a.append(KeepTogether(part))
   figures.append({'image':rel,'caption':c});i+=1;continue
  if line.startswith('#'):
   s=line.lstrip('#').strip();a.append(title(s,2));i+=1;continue
  parts=[line];i+=1
  while i<len(lines) and lines[i].strip() and not lines[i].strip().startswith(('#','![','|','```')):parts.append(lines[i].strip());i+=1
  paragraph=p(' '.join(parts))
  a.append(KeepTogether([paragraph]) if parts[0].startswith('Python 표준 라이브러리로 Terraform plan') else paragraph)
 return a
class ReportDoc(SimpleDocTemplate):
 def afterFlowable(self,f):
  if hasattr(f,'heading_key'):
   pageidx[f.heading_key]=self.page
   key='section'+str(len(pageidx));self.canv.bookmarkPage(key);self.canv.addOutlineEntry(f.heading_key,key,f.heading_level-1,False)

def draw_cover(c):
 c.setFillColor(colors.black)
 logo=D/'assets/dankook-logo-original.webp'
 c.drawImage(ImageReader(str(logo)),406,841.89-40-156*126/330,width=156,height=156*126/330,mask=[0,64,0,64,0,64])
 def spaced(text,y,size,spacing):
  c.saveState()
  width=pdfmetrics.stringWidth(text,'KR',size)+spacing*(len(text)-1)
  t=c.beginText((595.28-width)/2,y);t.setFont('KR',size);t.setCharSpace(spacing);t.textOut(text);c.drawText(t);c.restoreState()
 spaced('인프라 설계 및 구축',476,18,2.5)
 spaced('모의 대학 합격자 조회 서비스',426,18,2.3)
 covercell=ParagraphStyle('covercell',parent=cell,fontSize=10,leading=12,alignment=1)
 rows=[['과목','인프라 설계 및 구축'],['담당 교수','남재현'],['학번 / 이름','32223745 / 이효빈']]
 t=Table([[p(x,covercell) for x in row] for row in rows],colWidths=[85,185],rowHeights=[25,25,25]);t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.5,colors.black),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LEFTPADDING',(0,0),(-1,-1),4),('RIGHTPADDING',(0,0),(-1,-1),4)]));t.wrapOn(c,270,75);t.drawOn(c,(595.28-270)/2,180)

def decorate(c,d):
 if d.page==1:draw_cover(c)
 else:
  c.setFillColor(colors.black);c.setFont('KR',9);c.drawCentredString(595.28/2,28,f'- {d.page} -')

def story_for(known):
 global figures
 figures=[]
 s=[Spacer(1,1),PageBreak(),p('목차',h1),Spacer(1,8)]
 for c in obj['chapters']:
  entries=[(c['title'],1)]+[(m,2) for m in re.findall(r'^### (.+)$',c['body'],re.M)]
  group=[]
  for t,lev in entries:
   row=Table([[p(t,toc1 if lev==1 else toc2),p(str(known.get(t,'')) if lev==1 else '',toc2)]],colWidths=[W-34,34]);row.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),0),('TOPPADDING',(0,0),(-1,-1),0),('BOTTOMPADDING',(0,0),(-1,-1),0)]));group.append(row)
  group.append(Spacer(1,2));s.append(KeepTogether(group))
 s.append(PageBreak())
 for c in obj['chapters']:
  if c['title'].startswith('10.'):
   items=blocks(c['body']);ending=[title(c['title'],1)]
   for item in items:ending.extend(item._content if isinstance(item,KeepTogether) else [item])
   s.append(KeepTogether(ending));continue
  s.extend([CondPageBreak(125),title(c['title'],1)]);items=blocks(c['body'])
  # Keep the complete 2.1 and UI section together; other sections flow normally.
  if c['title'].startswith(('2.','3.')):
   next_section='2.2' if c['title'].startswith('2.') else '3.2'
   boundary=next(i for i,x in enumerate(items) if getattr(x,'heading_key','').startswith(next_section))
   section=[]
   for item in items[:boundary]:
    section.extend(item._content if isinstance(item,KeepTogether) else [item])
   s.append(KeepTogether(section));s.extend(items[boundary:])
  else:s.extend(items)
 grouped=[];i=0
 while i<len(s):
  if hasattr(s[i],'heading_key'):
   group=[s[i]];i+=1
   while i<len(s) and hasattr(s[i],'heading_key'):group.append(s[i]);i+=1
   if i<len(s):
    if isinstance(s[i],KeepTogether):group.extend(s[i]._content)
    else:group.append(s[i])
    i+=1
   if i<len(s) and isinstance(s[i],KeepTogether) and len(group)<=3 and isinstance(group[-1],Paragraph) and len(group[-1].getPlainText())<350:
    group.extend(s[i]._content);i+=1
   grouped.append(KeepTogether(group))
  else:grouped.append(s[i]);i+=1
 return grouped
for _ in range(3):
 known=copy.deepcopy(pageidx);pageidx.clear()
 ReportDoc(str(D/'REPORT.pdf'),pagesize=(595.28,841.89),leftMargin=38.5,rightMargin=38.5,topMargin=67,bottomMargin=52,title='모의 대학 합격자 조회 서비스 - 최종 보고서',author='이효빈').build(story_for(known),onFirstPage=decorate,onLaterPages=decorate)
 if pageidx==known:break
else:raise RuntimeError('TOC did not stabilize')
(D/'PDF-LAYOUT.json').write_text(json.dumps({'figures':figures,'heading_pages':pageidx},ensure_ascii=False,indent=2))
# The same body and hierarchy, including TOC, in Markdown.
toc=[]
for c in obj['chapters']:
 toc.append('- '+c['title'])
 toc.extend('  - '+m for m in re.findall(r'^### (.+)$',c['body'],re.M))
md=obj['header']+'\n\n## 목차\n\n'+'\n'.join(toc)+'\n\n'+'\n\n'.join('## '+c['title']+'\n\n'+c['body'] for c in obj['chapters'])+'\n'
(D/'REPORT.md').write_text(md)
print('Rendered PDF; heading pages:',json.dumps({k:v for k,v in pageidx.items() if re.match(r'^\d+\. ',k)},ensure_ascii=False))
