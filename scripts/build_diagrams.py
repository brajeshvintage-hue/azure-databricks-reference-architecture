"""Build original topology-first Azure diagrams (SVG + editable draw.io + PNG).
Run from the repository root with Python 3; use --png for Inkscape exports.
The service-icon bytes are from the official icon package in diagrams/icons.
"""
from pathlib import Path
from urllib.parse import quote_from_bytes
from html import escape
from xml.etree.ElementTree import Element, SubElement, ElementTree
import argparse, base64, subprocess, hashlib, re, tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "diagrams"
W,H=1600,1000
INK="#172B3A"; MUTED="#435766"; AZ="#0078D4"; BORDER="#7999B2"; GRAY="#536575"; TEAL="#0B817D"
PALE="#F4FAFF"; LIGHT="#F7F9FB"; GREEN="#ECF8F6"; PURPLE="#F5F3FA"
DASH={"config":None,"auth":"8 6","data":None}
WEIGHT={"config":1.7,"auth":2.1,"data":3.4}
DIAGRAMS=[]
def esc(s):
    return escape(str(s),quote=True)

class Diagram:
    def __init__(self,name,title,subtitle,note):
        self.name,self.title,self.subtitle,self.note=name,title,subtitle,note
        self.bg=[];self.lines=[];self.front=[]
        self.mx=Element("mxfile",{"host":"app.diagrams.net","compressed":"false"})
        d=SubElement(self.mx,"diagram",{"name":title,"id":name})
        self.model=SubElement(d,"mxGraphModel",{"page":"1","pageWidth":str(W),"pageHeight":str(H),"pageScale":"1","grid":"1","gridSize":"10","background":"#ffffff","dx":str(W),"dy":str(H)})
        self.root=SubElement(self.model,"root")
        SubElement(self.root,"mxCell",{"id":"0"});SubElement(self.root,"mxCell",{"id":"1","parent":"0"})
        self.cells={"bg":[],"lines":[],"front":[]};self.counter=1
        self.label(45,50,title,34,weight="700",align="start",width=1500)
        self.label(45,81,subtitle,19,color=MUTED,align="start",width=1500)
        self.bg.append('<line x1="45" y1="100" x2="1555" y2="100" stroke="#CBD5DD" stroke-width="1.2"/>')
    def cell(self,layer,x,y,w,h,v,style,ident=None):
        self.counter+=1
        c=Element("mxCell",{"id":ident or "c"+str(self.counter),"value":v,"style":style,"vertex":"1","parent":"1"})
        SubElement(c,"mxGeometry",{"x":str(x),"y":str(y),"width":str(w),"height":str(h),"as":"geometry"})
        self.cells[layer].append(c);return c.attrib["id"]
    def label(self,x,y,t,size=18,weight="400",color=INK,align="middle",width=None,layer="front",background=False,ident=None):
        # y is SVG baseline, labels live on a separate editable text shape.
        w=width or max(36,len(t)*size*.56+18)
        anchor={"middle":"middle","start":"start","end":"end"}[align]
        left=x-w/2 if align=="middle" else (x if align=="start" else x-w)
        dst=getattr(self,layer)
        if background:
            dst.append(f'<rect x="{left}" y="{y-size+1}" width="{w}" height="{size+7}" rx="3" fill="white" opacity=".97"/>')
        dst.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}" fill="{color}">{esc(t)}</text>')
        just={"middle":"center","start":"left","end":"right"}[align]
        self.cell(layer,left,y-size-2,w,size+7,t,f'text;html=0;fontSize={size};fontFamily=Arial;align={just};verticalAlign=middle;whiteSpace=wrap;overflow=visible;strokeColor=none;fontColor={color};fontStyle={1 if weight=="700" else 0};fillColor={"#ffffff" if background else "none"};spacing=0;',ident)
    def group(self,x,y,w,h,title,kind="rg",icon=None,sub=None):
        style={
            "subscription":("#FFFFFF","#7890A4",1.4,"8 5"),
            "rg":("#FFFFFF","#A4B5C2",1.2,"4 4"),
            "vnet":(PALE,AZ,1.7,None),
            "subnet":("#FFFFFF","#86A9C5",1.3,None),
            "vendor":(LIGHT,"#728294",1.5,"8 5"),
            "tenant":("#FFFFFF","#7D86A5",1.5,"7 5"),
            "external":("#FFFFFF","#9AA9B1",1.4,"5 4"),
            "logical":("#FFFFFF","#94A7B6",1.2,"4 4"),
        }[kind]
        fill,stroke,sw,dash=style
        da=f' stroke-dasharray="{dash}"' if dash else ""
        self.bg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{da}/>')
        self.cell("bg",x,y,w,h,"",f'rounded=0;fillColor={fill};strokeColor={stroke};strokeWidth={sw};dashed={1 if dash else 0};')
        ox=x+12
        if icon:
            self.icon(icon,x+11,y+9,23,layer="front");ox=x+44
        self.label(ox,y+25,title,17,"700",AZ if kind=="vnet" else INK,"start",width=w-(ox-x)-10)
        if sub:self.label(ox,y+47,sub,14,color=MUTED,align="start",width=w-(ox-x)-10)
    def icon(self,icon,x,y,size,layer="front"):
        data=(OUT/"icons"/(icon+".svg")).read_bytes()
        uri="data:image/svg+xml;base64,"+base64.b64encode(data).decode()
        getattr(self,layer).append(f'<image x="{x}" y="{y}" width="{size}" height="{size}" preserveAspectRatio="xMidYMid meet" xlink:href="{uri}"/>')
        # mxGraph styles cannot include literal semicolons in data URI.
        # Percent-encoded XML preserves original icon bytes when decoded.
        drawuri="data:image/svg+xml,"+quote_from_bytes(data,safe="")
        self.cell(layer,x,y,size,size,"",f'shape=image;image={drawuri};imageAspect=1;aspect=fixed;verticalLabelPosition=bottom;verticalAlign=top;')
    def node(self,x,y,ico,title,*details,size=56,width=220):
        self.icon(ico,x-size/2,y,size)
        if isinstance(title,str):title=(title,)
        by=y+size+23
        for i,s in enumerate(title):self.label(x,by+i*21,s,18,"700",width=width)
        by+=len(title)*21
        for i,s in enumerate(details): self.label(x,by+i*18,s,15,color=MUTED,width=width)
    def logical(self,x,y,w,h,title,*details,fill="#FFFFFF",stroke="#9BABBA"):
        self.front.append(f'<rect x="{x-w/2}" y="{y}" width="{w}" height="{h}" rx="5" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>')
        self.cell("front",x-w/2,y,w,h,"",f'rounded=1;arcSize=6;fillColor={fill};strokeColor={stroke};strokeWidth=1.3;')
        self.label(x,y+25,title,18,"700",width=w-10)
        for i,s in enumerate(details):self.label(x,y+48+i*18,s,15,color=MUTED,width=w-10)
    def edge(self,pts,kind="config",label=None,at=None,both=False,arrow=True):
        # Explicit orthogonal paths, editable as waypoints in Draw.io.
        assert all(x1==x2 or y1==y2 for (x1,y1),(x2,y2) in zip(pts,pts[1:])),(self.name,pts)
        da=f' stroke-dasharray="{DASH[kind]}"' if DASH[kind] else ""
        end=' marker-end="url(#arrow)"' if arrow else ""
        begin=' marker-start="url(#arrow)"' if both else ""
        self.lines.append(f'<polyline points="{" ".join(f"{x},{y}" for x,y in pts)}" fill="none" stroke="{GRAY}" stroke-width="{WEIGHT[kind]}" stroke-linejoin="round"{da}{begin}{end}/>')
        self.counter+=1
        c=Element("mxCell",{"id":"c"+str(self.counter),"edge":"1","parent":"1","style":f'edgeStyle=segmentEdgeStyle;rounded=0;strokeColor={GRAY};strokeWidth={WEIGHT[kind]};dashed={1 if DASH[kind] else 0};startArrow={"block" if both else "none"};endArrow={"block" if arrow else "none"};endFill=1;startFill=1;'})
        geo=SubElement(c,"mxGeometry",{"relative":"1","as":"geometry"})
        SubElement(geo,"mxPoint",{"x":str(pts[0][0]),"y":str(pts[0][1]),"as":"sourcePoint"})
        SubElement(geo,"mxPoint",{"x":str(pts[-1][0]),"y":str(pts[-1][1]),"as":"targetPoint"})
        if len(pts)>2:
            a=SubElement(geo,"Array",{"as":"points"})
            for x,y in pts[1:-1]:SubElement(a,"mxPoint",{"x":str(x),"y":str(y)})
        self.cells["lines"].append(c)
        if label and at:self.label(at[0],at[1],label,15,color=GRAY,background=True)
    def callout(self,x,y,w,title,lines):
        self.label(x,y,title,17,"700",AZ,"start",width=w)
        for i,l in enumerate(lines):self.label(x,y+23+i*21,l,15,color=MUTED,align="start",width=w)
    def save(self):
        # Shared legend, not an architectural component.
        self.bg.append('<line x1="45" y1="896" x2="1555" y2="896" stroke="#CBD5DD" stroke-width="1.2"/>')
        for x,k,lab in [(65,"data","Data / network traffic"),(507,"auth","Authentication / authorization"),(1035,"config","Configuration / association")]:
            self.edge([(x,921),(x+70,921)],k)
            self.label(x+83,927,lab,17,color=INK,align="start",width=360)
        self.label(45,960,self.note,16,color=MUTED,align="start",width=1500,ident="legend")
        self.label(45,985,"Original conceptual reference design | Azure icons: Microsoft Azure Architecture Center | Not deployed",13,color=MUTED,align="start",width=1500)
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="title desc"><title id="title">{esc(self.title)}</title><desc id="desc">{esc(self.subtitle+" "+self.note)}</desc><defs><marker id="arrow" viewBox="0 0 12 12" markerWidth="8" markerHeight="8" refX="10" refY="6" orient="auto-start-reverse"><path d="M1 1 L11 6 L1 11 Z" fill="{GRAY}"/></marker></defs><rect width="{W}" height="{H}" fill="white"/><g font-family="Arial, DejaVu Sans, sans-serif">{"".join(self.bg+self.lines+self.front)}</g></svg>'
        (OUT/(self.name+".svg")).write_text(svg,encoding="utf-8")
        for layer in ("bg","lines","front"):
            for c in self.cells[layer]:self.root.append(c)
        ElementTree(self.mx).write(OUT/(self.name+".drawio"),encoding="utf-8",xml_declaration=True)
        DIAGRAMS.append(self)
def D(name,title,subtitle,note):return Diagram(name,title,subtitle,note)

# Overview: customer topology in the Azure region, separate managed boundary.
d=D("00-overview","Enterprise Azure data platform","Topology-first overview | shared connectivity, classic compute and governed data","ADF, Purview and serverless are separate workloads or managed capabilities, not classic compute subnets.")
d.group(30,124,230,710,"Enterprise network","external")
d.node(145,197,"users","Engineers","Browser / API")
d.logical(145,415,180,72,"Source systems","Oracle / files / APIs")
d.node(145,624,"expressroute","ExpressRoute","Private peering")
d.group(280,124,1000,710,"Azure customer subscriptions","subscription","subscription")
d.group(300,178,300,628,"Connectivity subscription","rg","resource-group")
d.group(315,228,270,555,"Hub VNet","vnet","vnet")
d.group(330,285,240,142,"GatewaySubnet","subnet")
d.node(450,319,"gateway","ER gateway",size=48)
d.group(330,450,240,134,"AzureFirewallSubnet","subnet")
d.node(450,480,"firewall","Azure Firewall",size=48)
d.node(450,642,"resolver","DNS Private Resolver",size=50)
d.group(620,178,638,628,"Data workload subscription","rg","subscription")
d.group(635,225,606,400,"Databricks spoke VNet","vnet","vnet")
d.group(650,277,270,148,"Host subnet (delegated)","subnet")
d.node(785,312,"vm","Driver / workers",size=49)
d.group(650,448,270,148,"Container subnet (delegated)","subnet")
d.logical(785,489,185,70,"Spark runtime","NSG + UDR")
d.group(935,277,287,320,"Endpoint subnet","subnet")
d.node(1078,310,"private-endpoint","Workspace UI / API PE",size=48)
d.node(1078,462,"private-endpoint","ADLS DFS / Blob PEs",size=48)
d.group(635,645,289,140,"Separate ingestion workload","rg")
d.node(707,681,"adf","ADF",size=42,width=90)
d.node(845,681,"vm","SHIR VM",size=42,width=110)
d.group(935,645,287,140,"Data resource group","rg")
d.node(1003,680,"storage","ADLS Gen2",size=45,width=130)
d.node(1150,680,"keyvault","Key Vault",size=45,width=115)
d.group(1300,124,270,710,"Databricks managed","vendor")
d.node(1435,187,"databricks",("Azure Databricks","control plane"),"Workspace / SCC",size=60,width=245)
d.logical(1435,387,220,88,"Unity Catalog","Metadata / privileges","Storage credential")
d.logical(1435,635,220,83,"Serverless compute","Separate managed network")
d.edge([(175,225),(270,225),(270,113),(1247,113),(1247,298),(1078,298),(1078,310)],"data","Private client via approved connectivity",(720,110))
d.edge([(175,650),(305,650),(305,343),(426,343)],"data")
d.edge([(474,343),(552,343),(552,504),(474,504)],"data")
d.edge([(570,507),(650,507)],"data","Peering",(610,491),both=True)

d.edge([(1107,335),(1268,335),(1268,217),(1402,217)],"data","HTTPS",(1272,326))
d.edge([(878,527),(955,527),(955,486),(1054,486)],"data")
d.edge([(1102,486),(1208,486),(1208,635),(1003,635),(1003,680)],"data")
d.edge([(810,337),(926,337),(926,264),(1288,264),(1288,235),(1406,235)],"data","SCC / TLS (back-end path)",(1105,255))
d.edge([(1435,475),(1435,635)],"auth","UC authorization",(1435,563))
d.edge([(728,704),(824,704)],"config")
d.save()

# Foundation: explicit hierarchy and VNet peering.
d=D("01-foundation","Azure landing zone and hub-spoke foundation","Regional landing zone | dedicated subscriptions, delegated subnets and private endpoint subnet","Illustrative prefix lengths only. A peering is not transitive; use an approved gateway and symmetric inspected routes.")
d.group(36,125,1528,710,"Tenant / management group hierarchy","tenant","mg")
d.group(56,186,488,624,"Connectivity subscription","subscription","subscription")
d.group(74,238,452,548,"rg-connectivity / hub VNet","vnet","vnet","HUB_CIDR /16")
d.group(94,303,410,129,"GatewaySubnet /26","subnet","subnet")
d.node(299,341,"gateway","ExpressRoute gateway",size=48)
d.group(94,454,410,129,"AzureFirewallSubnet /26","subnet","subnet")
d.node(299,492,"firewall","Azure Firewall",size=48)
d.group(94,605,205,155,"Resolver subnet /28","subnet")
d.node(196,649,"resolver","Private Resolver",size=50,width=200)
d.node(395,649,"dns","Private DNS zones",size=50,width=200)
d.group(750,186,792,624,"Production workload subscription","subscription","subscription")
d.group(770,239,754,412,"rg-network-prod / spoke VNet","vnet","vnet","SPOKE_PROD_CIDR /16")
d.group(788,309,344,138,"Host subnet /24","subnet","subnet")
d.node(960,348,"vm","Driver / worker VMs",size=48)
d.group(788,473,344,138,"Container subnet /24","subnet","subnet")
d.logical(960,515,230,67,"Spark runtime","Delegated compute")
d.group(1150,309,355,302,"Endpoint subnet /27","subnet","subnet")
d.node(1327,365,"private-endpoint","Private endpoints","Storage / workspace",size=60,width=300)
d.group(770,674,754,112,"Separate resources (outside VNet)","rg","resource-group")
d.node(913,708,"databricks","Workspace",size=44,width=170)
d.node(1150,708,"storage","ADLS Gen2",size=44,width=170)
d.node(1387,708,"keyvault","Key Vault",size=44,width=160)
d.group(558,622,174,189,"Nonprod spoke","vnet","vnet")
d.label(645,686,"Separate VNet",16,"700");d.label(645,710,"Separate state",15,color=MUTED)
d.label(645,734,"No implicit transit",14,color=MUTED)
d.edge([(526,517),(770,517)],"config","Hub / spoke peering",(648,503),both=True)
d.edge([(526,706),(558,706)],"config",both=True)
d.edge([(1132,375),(1150,375)],"config")
d.edge([(1357,395),(1487,395),(1487,655),(1150,655),(1150,708)],"config","Private Link",(1260,643))
d.callout(568,281,164,"Sizing",["/24: 251 Azure-","usable addresses","per subnet.","Budget both subnet","capacities + headroom."])
d.save()

d=D("01a-hybrid-routing","Hybrid data path over ExpressRoute","Classic Spark JDBC to a private database | inspect the forward and return route","The shown symmetric path is a design intent; confirm gateway, BGP, FastPath and firewall constraints in the approved lab.")
d.group(35,145,290,660,"On-premises network","external")
d.logical(180,246,230,85,"Private database","Oracle example","TCP 1521 / TLS as required")
d.logical(180,499,230,75,"Enterprise router","BGP routes / return path")
d.group(350,145,820,660,"Connectivity subscription","subscription","subscription")
d.group(370,201,780,330,"Hub VNet","vnet","vnet")
d.group(390,269,360,198,"GatewaySubnet","subnet","subnet")
d.node(570,328,"gateway","ExpressRoute gateway",size=65,width=320)
d.group(770,269,360,198,"AzureFirewallSubnet","subnet","subnet")
d.node(950,328,"firewall","Azure Firewall","Allow private DB port",size=65,width=300)
d.node(760,610,"expressroute","ExpressRoute circuit","Private peering / BGP",size=65,width=300)
d.group(1190,145,375,660,"Workload subscription","subscription","subscription")
d.group(1208,201,339,571,"Spoke VNet","vnet","vnet")
d.group(1224,269,307,200,"Container subnet","subnet","subnet")
d.logical(1378,327,230,90,"Spark JDBC","Source: container prefix","Destination: DB prefix")
d.node(1295,573,"nsg","NSG","Allow DB port",size=52,width=128)
d.node(1464,573,"route-table","UDR","DB prefix to firewall",size=52,width=153)
d.edge([(1263,350),(983,350)],"data","Forward query",(1145,337))
d.edge([(917,350),(603,350)],"data","Inspected route",(760,335))
d.edge([(537,355),(340,355),(340,520),(295,520)],"data","Private peering",(445,341))
d.edge([(180,499),(180,331)],"data")
d.edge([(205,331),(205,499)],"data")
d.edge([(295,550),(343,550),(343,385),(537,385)],"data","Return",(434,372))
d.edge([(603,380),(917,380)],"data","Return via firewall",(760,398))
d.edge([(983,380),(1263,380)],"data")
d.edge([(1295,573),(1295,469)],"config")
d.edge([(1464,573),(1464,469)],"config")
d.edge([(570,467),(570,579),(760,579),(760,610)],"config","Circuit association",(657,566))
d.callout(45,837,1500,"Validation",["Resolve the private hostname from Spark; check effective routes and NSG; confirm firewall logs and return route."])
d.save()

d=D("02-network-paths","Classic compute | NSG, routes and firewall","Three different destination paths from the same delegated subnet","NSG and UDR are controls, not physical hops. A more-specific PE or service-endpoint route can bypass a default firewall route.")
d.group(36,125,1240,701,"Azure customer subscription","subscription","subscription")
d.group(56,177,700,624,"Databricks spoke VNet","vnet","vnet")
d.group(76,229,660,288,"Dedicated host + container subnets","subnet","subnet")
d.node(178,293,"nsg","NSG","Stateful L3/L4 allow",size=56,width=190)
d.node(405,286,"vm","Classic Spark node","Source subnet",size=68,width=225)
d.node(635,293,"route-table","Route table","Effective next hop",size=56,width=185)
d.group(76,557,660,222,"Endpoint subnet","subnet","subnet")
d.node(405,620,"private-endpoint","ADLS DFS / Blob PEs","Private destination",size=66,width=320)
d.group(782,177,473,300,"Shared hub VNet","vnet","vnet")
d.group(805,235,427,211,"AzureFirewallSubnet","subnet","subnet")
d.node(1018,298,"firewall","Azure Firewall","Approved egress rules",size=65,width=320)
d.group(782,495,473,306,"Service endpoint alternative","logical")
d.node(1018,569,"vnet","Service endpoint","Microsoft.Storage route",size=65,width=350)
d.group(1300,125,265,701,"Destination services","external")
d.logical(1432,221,230,82,"Approved public FQDN","HTTPS / explicit egress")
d.node(1432,480,"storage","ADLS Gen2","Private or selected networks",size=66,width=250)
d.edge([(206,321),(371,321)],"config","Filter",(286,307))
d.edge([(439,321),(607,321)],"config","Route lookup",(520,307))
d.edge([(405,405),(405,620)],"data","A: private IP route",(405,548))
d.edge([(439,337),(486,337),(486,428),(761,428),(761,330),(985,330)],"data","B: default UDR",(861,315))
d.edge([(1051,330),(1280,330),(1280,262),(1317,262)],"data","Allowed HTTPS",(1173,314))
d.edge([(439,350),(470,350),(470,462),(766,462),(766,601),(985,601)],"data","C: service route",(870,591))
d.edge([(1051,601),(1293,601),(1293,530),(1399,530)],"data","Public service IP",(1169,587))
d.edge([(438,653),(735,653),(735,745),(1285,745),(1285,500),(1399,500)],"data","Private Link",(860,731))
d.save()

d=D("02a-private-dns","Private endpoints and hybrid DNS resolution","Normal resource FQDN | conditional forwarding, private DNS zones and direct data access","DNS selects the target address, not a network path or permission. Validate the private answer from every intended client.")
d.group(35,130,310,686,"Enterprise network","external")
d.node(190,224,"users","Private client","Normal service FQDN",size=60,width=285)
d.logical(190,474,246,83,"Enterprise DNS","Conditional forwarder")
d.group(365,130,850,686,"Azure customer subscription","subscription","subscription")
d.group(386,183,387,610,"Hub VNet","vnet","vnet")
d.group(405,250,350,174,"Resolver inbound subnet","subnet","subnet")
d.node(580,309,"resolver","Inbound endpoint",size=60,width=310)
d.node(580,580,"dns","Private DNS zones",("DFS / Blob / workspace"),size=60,width=320)
d.group(793,183,402,610,"Workload spoke","vnet","vnet")
d.group(813,250,362,174,"Compute subnet","subnet","subnet")
d.node(994,304,"vm","Spark / approved client",size=60,width=335)
d.group(813,505,362,242,"PE subnet","subnet","subnet")
d.node(893,564,"private-endpoint","DFS PE",size=56,width=140)
d.node(1095,564,"private-endpoint","Blob PE",size=56,width=140)
d.group(1235,130,330,686,"Azure service resources","rg","resource-group")
d.node(1400,512,"storage","ADLS Gen2","TLS / storage authorization",size=70,width=300)
d.edge([(190,342),(190,474)],"config","DNS query",(190,405))
d.edge([(313,515),(375,515),(375,339),(550,339)],"config","Forward suffix",(456,327))
d.edge([(580,415),(580,580)],"config","Resolve private zone",(580,495))
d.edge([(964,334),(773,334)],"config","DNS",(865,319))
d.edge([(610,607),(780,607),(780,516),(813,516)],"config","Zone group / A records",(693,593))
d.edge([(994,424),(994,468),(893,468),(893,564)],"data","HTTPS 443",(940,455))
d.edge([(994,468),(1095,468),(1095,564)],"data")
d.edge([(921,590),(975,590),(975,686),(1210,686),(1210,547),(1365,547)],"data","Private Link",(1100,674))
d.edge([(1123,590),(1210,590)],"data")
d.save()

# Identity: same service size, explicitly separate authorization paths.
d=D("03-identity","Identity and access boundaries","Four principals, four authorization paths | least privilege across Azure and Databricks","A management-plane deployment role does not automatically confer data permissions. PIM and CA are human-access controls.")
d.group(40,130,520,708,"Microsoft Entra tenant","tenant")
d.node(167,214,"users","Human engineer","Group-based access",size=62,width=230)
d.node(425,214,"groups","Entra groups","MFA / Conditional Access",size=62,width=235)
d.node(295,414,"pim","PIM","Eligible admin elevation",size=62,width=310)
d.node(167,646,"sp","App registration","Federated service principal",size=58,width=245)
d.node(425,646,"mi","Managed identity","Access Connector identity",size=58,width=237)
d.group(582,130,488,708,"Azure authorization","subscription","subscription")
d.node(826,223,"resources","Azure Resource Manager","Azure RBAC: resource actions",size=65,width=410)
d.node(826,446,"keyvault","Key Vault","Secret access separately scoped",size=65,width=410)
d.node(826,666,"storage","ADLS Gen2","Data-plane role / ACL",size=65,width=410)
d.group(1090,130,470,708,"Databricks account and workspace","vendor")
d.node(1325,215,"databricks","Azure Databricks","Workspace roles and job ACLs",size=65,width=410)
d.logical(1325,440,360,94,"Unity Catalog","Account groups / catalog grants","Run-as principal authorization")
d.logical(1325,670,360,90,"Storage credential","Access Connector MI reference","No direct user storage role")
d.edge([(198,245),(394,245)],"auth","Group access",(296,232))
d.edge([(425,335),(425,365),(295,365),(295,414)],"auth","Eligible admin",(360,354))
d.edge([(326,445),(570,445),(570,255),(793,255)],"auth","Activate Azure RBAC",(677,243))
d.edge([(196,674),(242,674),(242,600),(565,600),(565,277),(793,277)],"auth","OIDC deployment",(677,289))
d.edge([(456,675),(793,700)],"auth") if False else d.edge([(456,675),(575,675),(575,700),(793,700)],"auth","Scoped data role",(673,687))
d.edge([(457,245),(550,245),(550,196),(1080,196),(1080,247),(1292,247)],"auth","SSO / workspace access",(820,185))
d.edge([(1325,335),(1325,440)],"auth","Job run-as",(1325,390))
d.edge([(1325,534),(1325,670)],"auth","Credential vending",(1325,607))
d.edge([(1145,715),(1058,715),(1058,800),(425,800),(425,761)],"auth","Identity reference, not packet path",(775,790))
d.save()

# Classic shared topology function: UI/control separate from customer subnets;
# legacy/UC differ in metadata and credentials.
def classic(name,title,uc):
    d=D(name,title,
        "Classic compute in customer VNet | SCC control traffic and private storage data path",
        "The Access Connector is an identity reference, not a network proxy." if uc else "Legacy Hive / direct Spark OAuth is a migration pattern, not the recommended new-platform design.")
    d.group(36,125,1528,170,"Databricks-managed services (control plane)","vendor")
    d.node(235,176,"databricks","Workspace UI / API",size=52,width=270)
    d.logical(650,188,300,78,"SCC relay","Cluster-initiated control channel")
    d.logical(1210,188,465,78,"Unity Catalog" if uc else "Hive metastore",
              "Metastore, grants, external location" if uc else "Table metadata; not the Delta files")
    d.group(36,325,1528,527,"Customer Azure workload subscription","subscription","subscription")
    d.group(56,377,1030,451,"Databricks spoke VNet","vnet","vnet","Dedicated NSGs and route tables")
    d.group(76,449,485,145,"Host subnet (delegated)","subnet","subnet")
    d.node(207,491,"vm","Driver",size=48,width=140)
    d.node(429,491,"vm","Workers",size=48,width=150)
    d.group(76,626,485,174,"Container subnet (delegated)","subnet","subnet")
    d.logical(318,684,315,82,"Spark runtime","Read/write authorized ABFSS path")
    d.group(581,449,485,351,"Private endpoint subnet","subnet","subnet")
    d.node(701,497,"private-endpoint","UI/API PE",size=48,width=200)
    d.node(955,497,"private-endpoint","Back-end PE",size=48,width=200)
    d.node(701,679,"private-endpoint","DFS PE",size=48,width=200)
    d.node(955,679,"private-endpoint","Blob PE",size=48,width=200)
    d.group(1106,377,437,451,"Data and identity resource group","rg","resource-group")
    if uc:
        d.node(1325,432,"mi","Access Connector MI","UC storage credential",size=60,width=390)
    else:
        d.node(1325,432,"sp","Service principal","OAuth client credentials",size=60,width=400)
        d.node(1462,558,"keyvault","Key Vault",size=45,width=155)
    d.node(1325,686,"storage","ADLS Gen2","Data-plane role / ACL",size=60,width=390)
    # Explicit orthogonal control and data paths
    d.edge([(725,521),(837,521),(837,308),(235,308),(235,270)],"data","Private UI/API (approved client via PE)",(455,296))
    d.edge([(955,497),(955,318),(650,318),(650,266)],"data","SCC (back-end PL)",(815,307))
    d.edge([(453,515),(570,515),(570,432),(955,432),(955,497)],"data")
    d.edge([(207,594),(207,626)],"config")
    d.edge([(429,594),(429,626)],"config")
    d.edge([(475,712),(677,712)],"data","TLS 443",(580,700))
    d.edge([(500,712),(500,605),(955,605),(955,679)],"data")
    d.edge([(979,703),(1095,703),(1095,716),(1295,716)],"data","Private Link",(1160,690))
    d.edge([(725,703),(740,703),(740,785),(1100,785),(1100,716)],"data",arrow=False)
    if uc:
        d.edge([(1210,266),(1210,350),(1325,350),(1325,432)],"auth","Credential reference",(1322,338))
    else:
        d.edge([(475,735),(568,735),(568,812),(1548,812),(1548,470),(1355,470)],"auth","Spark OAuth token request / use service principal",(893,802))
    d.edge([(1325,552),(1325,686)],"auth","Scoped storage access",(1325,620))
    if not uc:
        d.edge([(1548,580),(1485,580)],"auth","Secret access",(1502,552))
    d.edge([(159,714),(112,714),(112,610),(42,610),(42,286),(1130,286),(1130,266)],"auth","UC privilege / metadata request" if uc else "Metadata lookup",(925,275))
    d.save()
classic("04a-legacy-classic","Classic compute | Hive metastore and legacy Spark OAuth",False)
classic("04b-uc-classic","Classic compute | Unity Catalog and managed identity",True)

d=D("04c-uc-serverless","Serverless compute | Unity Catalog and NCC","Managed serverless networking is outside the customer VNet; NCC rules request private endpoints","NCC is configuration, not a traffic-forwarding gateway. Customer NSGs/UDRs/firewall do not automatically govern serverless egress.")
d.group(36,125,480,709,"Customer access network","subscription","subscription")
d.group(56,176,440,360,"Transit VNet","vnet","vnet")
d.node(276,236,"users","Engineer / API client",size=60,width=385)
d.group(76,372,400,148,"Endpoint subnet","subnet","subnet")
d.node(276,413,"private-endpoint","Workspace UI/API PE",size=50,width=365)
d.node(276,655,"dns","Private DNS","Workspace DNS",size=57,width=355)
d.group(536,125,600,709,"Databricks-managed boundary","vendor")
d.node(700,195,"databricks","Control plane","Workspace / API",size=59,width=265)
d.logical(1003,199,230,84,"Unity Catalog","Grants + credential")
d.group(556,339,560,468,"Serverless compute plane","vendor")
d.logical(836,389,470,80,"Regional NCC","Attached workspace; endpoint rules")
d.logical(836,514,470,80,"Serverless compute","Network policy controls outbound")
d.node(836,680,"private-endpoint","NCC-managed private endpoints","DFS / Blob where required",size=60,width=450)
d.group(1156,125,408,709,"Customer Azure data subscription","subscription","subscription")
d.node(1360,241,"mi","Access Connector MI","Storage credential identity",size=65,width=350)
d.node(1360,654,"storage","ADLS Gen2","Approve endpoint requests",size=65,width=350)
d.logical(1360,446,335,77,"Azure resource approval","Only expected private endpoint")
d.edge([(276,343),(276,413)],"data","HTTPS",(276,359))
d.edge([(301,438),(525,438),(525,224),(670,224)],"data","Front-end Private Link",(513,421))
d.edge([(729,224),(888,224)],"config")
d.edge([(1003,283),(1003,339)],"auth","UC grant check",(1003,320))
d.edge([(836,469),(836,514)],"config","Attach NCC",(836,496))
d.edge([(836,594),(836,680)],"data","TLS / approved egress",(836,642))
d.edge([(866,710),(1327,710)],"data","Private Link data",(1121,697))
d.edge([(1071,430),(1175,430),(1175,484),(1193,484)],"config","Request",(1150,418))
d.edge([(1360,523),(1360,654)],"config","Approve",(1360,585))
d.edge([(1118,241),(1327,241)],"auth","Identity reference",(1220,228))
d.edge([(1393,274),(1549,274),(1549,686),(1393,686)],"auth","Data role / ACL",(1480,631))
d.edge([(276,655),(276,536)],"config","Zone record",(276,593))
d.save()

d=D("05-07-govern-operate","Governance and environment separation","Azure Policy controls resource configuration; Unity Catalog controls data access","Purview discovery is an existing-estate integration, not Unity Catalog privilege enforcement. Check current product lifecycle guidance.")
d.group(35,124,1530,714,"Entra tenant and Azure management groups","tenant","mg")
d.node(207,190,"policy","Azure Policy","Initiative / audit / deny",size=58,width=290)
d.node(610,190,"pim","PIM / Azure RBAC","Scoped role assignments",size=58,width=300)
d.logical(1030,195,345,85,"Unity Catalog metastore","Regional; workspace bindings")
d.logical(1400,195,270,85,"Discovery / lineage","Existing Purview integration")
for x,env in [(55,"DEV"),(555,"QA"),(1055,"PROD")]:
    d.group(x,356,480,456,env+" subscription","subscription","subscription")
    d.group(x+18,409,444,380,"Independent workspace and data","rg","resource-group")
    d.node(x+125,475,"databricks",env+" workspace",size=60,width=210)
    d.node(x+355,475,"mi",env+" storage MI",size=60,width=210)
    d.logical(x+240,607,260,72,env.lower()+" catalog","Scoped group grants")
    d.node(x+240,720,"storage",env+" lake",size=44,width=260)
    d.edge([(x+125,576),(x+125,593),(x+240,593),(x+240,607)],"auth")
    d.edge([(x+355,576),(x+355,696),(x+240,696),(x+240,720)],"auth")
    d.edge([(x+240,679),(x+240,720)],"auth")
d.edge([(207,303),(207,332),(1295,332)],"config",arrow=False)
for x in (295,795,1295): d.edge([(x,332),(x,356)],"config")
d.edge([(1030,280),(1030,315),(395,315),(395,356)],"auth","Workspace/catalog bindings",(821,303))
d.edge([(1030,315),(895,315),(895,356)],"auth")
d.edge([(1030,315),(1395,315),(1395,356)],"auth")
d.edge([(1500,280),(1520,280),(1520,356)],"config","Metadata scan",(1465,292))
d.save()

d=D("06-deployment","Infrastructure delivery | federated Terraform workflow","Validation stays credential-free; approved deployment uses scoped federation and isolated remote state","No automatic apply. Validate provider schemas and plan in an approved network context; do not commit state or identifiers.")
d.group(36,130,420,695,"Source and CI","external")
d.logical(246,215,333,90,"Git repository","HCL modules, diagrams, docs","Pull request / reviewed diff")
d.logical(246,402,333,100,"Validation workflow","fmt / init -backend=false","validate / static link tests")
d.node(246,650,"devops","Deployment pipeline","GitHub Actions or Azure DevOps",size=65,width=370)
d.group(478,130,455,695,"Microsoft Entra tenant","tenant")
d.node(705,222,"sp","Federated app / SP","Exact issuer, subject, audience",size=64,width=405)
d.node(705,445,"pim","Approval and RBAC","Scope deployment privileges",size=64,width=410)
d.node(705,674,"mi","Runtime MI","Separate from deployer",size=60,width=410)
d.group(955,130,610,695,"Azure environment","subscription","subscription")
d.group(975,183,570,182,"State resource group","rg","resource-group")
d.node(1260,237,"storage","Remote state","Entra auth / scoped state access",size=60,width=500)
d.group(975,394,570,405,"Workload resource groups","rg","resource-group")
d.node(1115,452,"vnet","Network module",size=65,width=230)
d.node(1405,452,"databricks","Workspace module",size=65,width=230)
d.node(1115,658,"storage","Storage module",size=65,width=230)
d.node(1405,658,"mi","Access Connector",size=65,width=230)
d.edge([(246,305),(246,402)],"config","PR checks",(246,356))
d.edge([(246,502),(246,650)],"config","Approved change",(246,579))
d.edge([(278,680),(467,680),(467,254),(673,254)],"auth","OIDC assertion",(581,242))
d.edge([(705,337),(705,445)],"auth","Token + scoped role",(705,394))
d.edge([(737,254),(942,254),(942,267),(1230,267)],"auth","Backend access",(1032,242))
d.edge([(737,477),(967,477),(967,484),(1082,484)],"config","Reviewed plan",(908,464))
d.edge([(1148,484),(1372,484)],"config","Dependency",(1260,470))
d.edge([(1115,567),(1115,658)],"config")
d.edge([(1405,567),(1405,658)],"config")
d.edge([(1372,691),(1148,691)],"auth","Scoped storage role",(1260,678))
d.save()

d=D("07-operations","Monitoring and operational readiness","Resource diagnostics and workload telemetry | retain, correlate, alert and respond","System tables remain in Databricks; Azure diagnostic log schemas and supported categories must be validated for each resource.")
d.group(36,130,1075,697,"Data platform subscriptions","subscription","subscription")
d.group(56,182,490,610,"Network resources","rg","resource-group")
d.node(176,242,"firewall","Azure Firewall","Network / application logs",size=65,width=215)
d.node(426,242,"nsg","NSGs / routes","Effective rules and routes",size=65,width=215)
d.node(176,495,"resolver","Private DNS resolver","Resolution and reachability",size=65,width=215)
d.node(426,495,"gateway","ExpressRoute gateway","Connectivity / metrics",size=65,width=215)
d.group(566,182,525,610,"Data platform resources","rg","resource-group")
d.node(699,242,"databricks","Databricks workspace","Job / cluster events",size=65,width=235)
d.node(958,242,"storage","ADLS Gen2","Requests / capacity",size=65,width=230)
d.logical(828,493,435,98,"Databricks system tables","Audit, billing, lineage and job telemetry","Query in governed workspace")
d.group(1132,130,432,697,"Management subscription","subscription","subscription")
d.node(1348,217,"monitor","Azure Monitor","Activity log / metrics",size=66,width=385)
d.node(1348,441,"logs","Log Analytics workspace","Resource diagnostics",size=66,width=385)
d.node(1258,672,"alerts","Alert rules",size=60,width=165)
d.node(1460,672,"cost","Cost Management",size=60,width=184)
d.edge([(176,357),(176,408),(552,408),(552,439),(1121,439),(1121,473),(1315,473)],"config","Diagnostic settings",(990,427))
d.edge([(990,274),(1121,274),(1121,473)],"config")
d.edge([(731,274),(775,274),(775,381),(828,381),(828,493)],"config","Workload telemetry",(840,369))

d.edge([(1348,332),(1348,441)],"config","Central logging",(1348,387))
d.edge([(1348,559),(1348,619),(1258,619),(1258,672)],"config","Alert evaluation",(1266,606))
d.edge([(1348,274),(1535,274),(1535,627),(1460,627),(1460,672)],"config","Usage / billing",(1449,615))
d.callout(78,692,445,"Troubleshoot in sequence",["Identity → DNS → route → NSG / firewall","→ endpoint → data RBAC / ACL → UC grants"])
d.save()

# Supplement 04B1: workspace-owned storage versus separately managed business data.
d=D("04b1-workspace-resources","Databricks workspace-managed resources","Classic workspace | automatic Unity Catalog enablement and enterprise storage separation","The connector provides identity, not a data proxy. Internal resources vary by configuration; event subscribers must be verified.")
d.group(35,124,1530,222,"Databricks-managed control plane","vendor","databricks")
d.logical(400,185,610,104,"Default workspace catalog","Workspace catalog → external location → storage credential","Automatically provisioned in eligible workspaces",fill=LIGHT)
d.logical(1190,185,610,104,"Enterprise Unity Catalog catalogs","Catalog / schema → managed location or external location → credential","Platform-defined governance and scope",fill=LIGHT)
d.group(35,366,1530,500,"Customer Azure workload subscription","subscription","subscription")
d.group(55,419,900,427,"Workspace managed resource group","rg","resource-group")
d.group(975,419,570,427,"Enterprise identity and data resources","rg","resource-group")
d.node(220,479,"mi",("Workspace Access","Connector"),"Example: system-assigned MI",size=52,width=235)
d.node(510,479,"storage","Workspace storage","System data / legacy root","unity-catalog-storage",size=52,width=255)
d.node(805,479,"mi",("Workspace managed","identity"),"Separate UAMI where present","Scope: verify role assignments",size=52,width=245)
d.logical(510,680,250,85,"Event Grid system topic","Storage event metadata","If configured",fill=LIGHT)
d.logical(805,680,224,85,"Event subscriber","Queue or other destination","Verify actual subscription",fill=LIGHT)
d.node(1085,479,"mi",("Enterprise Access","Connector"),"Approved MI and RBAC",size=52,width=210)
d.node(1430,479,"storage","Enterprise ADLS","Domain data / approved paths",size=52,width=220)
d.edge([(400,289),(400,319),(455,319),(455,463),(220,463),(220,479)],"auth","Default credential",(505,309))
d.edge([(1190,289),(1190,319),(1515,319),(1515,463),(1085,463),(1085,479)],"auth","Enterprise credential",(1360,309))
d.edge([(248,505),(484,505)],"auth","Scoped storage RBAC",(366,494))
d.edge([(1112,505),(1404,505)],"auth","Scoped storage RBAC",(1258,494))
d.edge([(510,625),(510,680)],"config","File events (if enabled)",(510,653))
d.edge([(635,722),(693,722)],"data")
d.callout(80,805,810,"Managed lifecycle",["Do not independently recreate or delete workspace-managed resources."])
d.callout(1000,804,520,"Independent data lifecycle",["Verify network, credential and catalog bindings separately."])
d.save()

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--png",action="store_true")
    opts=parser.parse_args()
    if opts.png:
        for d in DIAGRAMS:
            source=OUT/(d.name+".svg")
            with tempfile.TemporaryDirectory() as tmp:
                export=Path(tmp)/source.name
                def enlarge(match):
                    icon=ET.fromstring(base64.b64decode(match.group(1)))
                    view=icon.get("viewBox","0 0 18 18").replace(","," ").split()
                    width,height=map(float,view[2:4])
                    factor=180/max(width,height)
                    icon.set("width",str(width*factor)); icon.set("height",str(height*factor))
                    data=ET.tostring(icon,encoding="utf-8")
                    return "data:image/svg+xml;base64,"+base64.b64encode(data).decode()
                ET.register_namespace("", "http://www.w3.org/2000/svg")
                enlarged=re.sub(r"data:image/svg\+xml;base64,([A-Za-z0-9+/=]+)",enlarge,source.read_text())
                export.write_text(enlarged)
                subprocess.run(["inkscape",str(export),"--export-type=png",f"--export-filename={OUT/(d.name+'.png')}"],check=True,capture_output=True)
                # Lossless optimization of the actual rendered image if Pillow is installed.
                try:
                    from PIL import Image
                    with Image.open(OUT/(d.name+".png")) as im:
                        im.convert("RGB").save(OUT/(d.name+".png"),optimize=True)
                except ImportError:
                    pass
    print(f"Built {len(DIAGRAMS)} diagram sets.")
