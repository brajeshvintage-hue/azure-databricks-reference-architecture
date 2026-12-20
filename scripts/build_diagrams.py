"""Build original SVG reference diagrams from a declarative layout and embedded Azure icons."""
from pathlib import Path
import base64, html, xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'diagrams'
W=1500; CW=320; GAP=39; X=[42,401,760,1119]; Y=144; DY=142
BG='#0b1018'; TEXT='#f1f5f9'; GRAY='#aebcce'
COLORS={'management':'#60a5fa','control':'#c4b5fd','compute':'#fdba74','network':'#facc15','identity':'#86efac','data':'#67e8f9','governance':'#fda4af','operations':'#93c5fd'}
def e(s): return html.escape(str(s),quote=True)
def icon(k):
    p=OUT/'icons'/f'{k}.svg'
    return 'data:image/svg+xml;base64,'+base64.b64encode(p.read_bytes()).decode() if k and p.exists() else ''
def draw(name,title,subtitle,lanes,nodes,edges,footer):
    # node: id, col, row, label, detail (list), icon, category
    rows=max(n[2] for n in nodes)+1; H=Y+rows*DY+130
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="title desc"><title id="title">{e(title)}</title><desc id="desc">{e(subtitle+" "+footer)}</desc><defs><marker id="a" viewBox="0 0 12 12" refX="10" refY="6" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M1 1 L11 6 L1 11 Z" fill="{GRAY}"/></marker></defs><rect width="{W}" height="{H}" fill="{BG}"/>']
    def txt(x,y,s,size=18,fill=TEXT,weight='normal'):
        svg.append(f'<text x="{x}" y="{y}" font-family="Arial, sans-serif" font-size="{size}" fill="{fill}" font-weight="{weight}">{e(s)}</text>')
    txt(42,42,title,29,TEXT,'bold');txt(42,74,subtitle,16,'#b9c5d5')
    mx=ET.Element('mxfile',{'host':'app.diagrams.net'}); diag=ET.SubElement(mx,'diagram',{'name':title}); model=ET.SubElement(diag,'mxGraphModel',{'pageWidth':str(W),'pageHeight':str(H),'background':BG,'page':'1','grid':'1'}); root=ET.SubElement(model,'root');ET.SubElement(root,'mxCell',{'id':'0'});ET.SubElement(root,'mxCell',{'id':'1','parent':'0'})
    def cell(i,x,y,w,h,v,style):
        c=ET.SubElement(root,'mxCell',{'id':i,'value':v,'style':style,'vertex':'1','parent':'1'});ET.SubElement(c,'mxGeometry',{'x':str(x),'y':str(y),'width':str(w),'height':str(h),'as':'geometry'})
    cell('heading',42,8,W-84,80,title+'\n'+subtitle,'text;html=0;fontSize=24;fontColor=#ffffff;align=left;verticalAlign=middle;')
    for c,(label,kind) in enumerate(lanes):
        x=X[c]-10; color=COLORS[kind]; hh=rows*DY+10
        svg.append(f'<rect x="{x}" y="102" width="{CW+20}" height="{hh+38}" rx="10" fill="#101925" stroke="{color}" stroke-width="1.5"/>')
        txt(x+14,128,label,16,color,'bold')
        cell('lane'+str(c),x,102,CW+20,hh+38,label,f'rounded=1;fillColor=#101925;strokeColor={color};fontColor={color};fontSize=16;fontStyle=1;verticalAlign=top;align=left;spacing=12;')
    pos={n[0]:(X[n[1]],Y+n[2]*DY,CW,104) for n in nodes}
    # Paths follow column gutters to avoid passing through cards; label on a horizontal segment where supplied.
    for j,(src,dst,kind,label) in enumerate(edges):
        a=pos[src];b=pos[dst]; ax,ay,aw,ah=a; bx,by,bw,bh=b
        if ax==bx:
            if by==ay+DY: pts=[(ax+aw/2,ay+ah),(bx+bw/2,by)]
            elif by==ay-DY: pts=[(ax+aw/2,ay),(bx+bw/2,by+bh)]
            else:
                gx=ax+aw+5+(j%3)*4
                pts=[(ax+aw,ay+ah*(.30+(j%3)*.18)),(gx,ay+ah*(.30+(j%3)*.18)),(gx,by+bh*(.30+(j%3)*.18)),(bx+bw,by+bh*(.30+(j%3)*.18))]
        elif ay==by and abs(ax-bx)==CW+GAP:
            pts=[(ax+aw,ay+ah/2),(bx,by+bh/2)] if bx>ax else [(ax,ay+ah/2),(bx+bw,by+bh/2)]
        else:
            # Route across a row gap, then enter target from the adjacent column gutter.
            sx=ax+aw*(.28+(j%3)*.20)
            gx=bx-5-(j%3)*4 if bx>ax else bx+bw+5+(j%3)*4
            tx=bx if bx>ax else bx+bw
            ty=by+bh*(.28+(j%3)*.20)
            if by>=ay:
                yy=ay+ah+8+(j%3)*8
                pts=[(sx,ay+ah),(sx,yy),(gx,yy),(gx,ty),(tx,ty)]
            else:
                yy=ay-8-(j%3)*8
                pts=[(sx,ay),(sx,yy),(gx,yy),(gx,ty),(tx,ty)]
        dashed=' stroke-dasharray="7 5"' if kind=='auth' else ''
        width=4.0 if kind=='data' else 1.8
        path=' '.join(('M' if i==0 else 'L')+f'{p[0]} {p[1]}' for i,p in enumerate(pts))
        svg.append(f'<path d="{path}" stroke="{GRAY}" stroke-width="{width}"{dashed} fill="none" marker-end="url(#a)" stroke-linejoin="round"/>')
        # Only very short edge labels fit the narrow row gap; longer semantics are in card detail/docs.
        if label and len(label)<=22 and len(pts)>2:
            (x1,y1),(x2,y2)=pts[1],pts[2]
            xx=(x1+x2)/2; yy=(y1+y2)/2-4
            if abs(x2-x1)>len(label)*8:
                svg.append(f'<rect x="{xx-len(label)*3.9-5}" y="{yy-12}" width="{len(label)*7.8+10}" height="17" rx="3" fill="{BG}"/>')
                txt(xx-len(label)*3.9,yy,label,12,'#e2e8f0')
        edge=ET.SubElement(root,'mxCell',{'id':'edge'+str(j),'value':label,'edge':'1','parent':'1','source':src,'target':dst,'style':f'edgeStyle=orthogonalEdgeStyle;rounded=0;strokeColor={GRAY};fontColor=#ffffff;labelBackgroundColor={BG};endArrow=block;endFill=1;strokeWidth={width};dashed={1 if kind=="auth" else 0};'});ET.SubElement(edge,'mxGeometry',{'relative':'1','as':'geometry'})
    for id,col,row,label,detail,ico,kind in nodes:
        x,y,w,h=pos[id];color=COLORS[kind]; uri=icon(ico)
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#192637" stroke="{color}" stroke-width="1.6"/>')
        text_x=x+14
        if uri:
            svg.append(f'<rect x="{x+12}" y="{y+15}" width="52" height="52" rx="6" fill="#ffffff"/><image x="{x+19}" y="{y+22}" width="38" height="38" xlink:href="{uri}" preserveAspectRatio="xMidYMid meet"/>')
            text_x=x+76
        txt(text_x,y+25,label,14 if uri and len(label)>22 else 16,TEXT,'bold')
        for i,s in enumerate(detail):txt(text_x,y+47+i*18,s,14,'#c5d0df')
        cell(id,x,y,w,h,label+'\n'+'\n'.join(detail),f'rounded=1;fillColor=#192637;strokeColor={color};fontColor=#ffffff;fontSize=14;align=left;verticalAlign=top;spacingLeft={76 if uri else 14};spacingTop=9;whiteSpace=wrap;html=0;')
        if uri:cell(id+'-icon',x+16,y+19,42,42,'',f'shape=image;image={uri};aspect=fixed;')
    yy=H-76
    for x,k,w in [(42,'Logical / configuration',1.8),(420,'Authentication / authorization',1.8),(855,'Data-plane traffic',4)]:
        dash=' stroke-dasharray="7 5"' if 'Authentication' in k else ''
        svg.append(f'<path d="M{x} {yy} H{x+62}" stroke="{GRAY}" stroke-width="{w}"{dash} marker-end="url(#a)"/>');txt(x+76,yy+5,k,15)
    txt(42,H-29,footer,14,'#9eb0c4')
    cell('legend',42,H-92,W-84,44,'Legend: thin gray — logical/configuration   |   dashed gray — authentication/authorization   |   thick gray — data-plane traffic','text;html=0;fontSize=16;fontColor=#ffffff;align=left;')
    cell('footer',42,H-44,W-84,30,footer,'text;html=0;fontSize=14;fontColor=#9eb0c4;align=left;')
    svg.append('</svg>');(OUT/(name+'.svg')).write_text('\n'.join(svg))
    ET.ElementTree(mx).write(OUT/(name+'.drawio'),encoding='utf-8',xml_declaration=True)
# Four lanes: left-to-right plane ordering. All resource labels are generic.
def n(id,c,r,label,detail,ico,cat):return (id,c,r,label,detail,ico,cat)
def ed(a,b,k='logical',l=''):return(a,b,k,l)
draw('01-foundation','01 | Azure landing zone and hybrid connectivity','Regional hub-and-spoke foundation; separate production and non-production address plans.',
[('Enterprise network','network'),('Connectivity subscription','network'),('Workload subscription','management'),('Managed services','data')],
[n('corp',0,0,'Corporate site',['Corporate clients','Private WAN'],'users','management'),
n('er',0,1,'ExpressRoute circuit',['Private peering / BGP','Provider connectivity'],'expressroute','network'),
n('hub',1,0,'Hub virtual network',['<HUB-CIDR>','Connectivity resource group'],'vnet','network'),
n('gw',1,1,'ExpressRoute gateway',['GatewaySubnet','Gateway transit'],'gateway','network'),
n('fw',1,2,'Central firewall',['AzureFirewallSubnet','Approved egress policy'],'firewall','network'),
n('spoke',2,0,'Production spoke VNet',['<PROD-SPOKE-CIDR>','Separate workload RG'],'vnet','network'),
n('host',2,1,'Databricks host subnet',['Dedicated / delegated','NSG + UDR'],'subnet','compute'),
n('container',2,2,'Container subnet',['Dedicated / delegated','NSG + UDR'],'subnet','compute'),
n('nonprod',2,3,'Non-production spoke',['Independent address plan','Separate environment'],'vnet','network'),
n('core',3,0,'Endpoint subnet',['Storage / workspace PEs','Independent permissions'],'private-endpoint','network'),
n('dbx',3,1,'Azure Databricks',['Classic workspace','VNet injection + SCC'],'databricks','control'),
n('adls',3,2,'Azure Storage',['ADLS Gen2','Private data endpoint'],'storage','data')],
[ed('corp','er','data'),ed('er','gw','data'),ed('hub','gw'),ed('hub','spoke',l='VNet peering'),ed('gw','fw',l='Policy route'),ed('spoke','host'),ed('host','container',l='Separate subnet'),ed('spoke','core'),ed('host','dbx'),ed('container','adls','data'),ed('fw','container','data'),ed('nonprod','hub',l='Separate peering')],
'Conceptual topology: peering alone does not provide transit or enforce firewall inspection; verify both directions.')
draw('02-network-paths','02 | DNS, routing and storage connectivity','Choose the path from the resolved destination IP; identity authorization remains separate.',
[('Source and DNS','compute'),('Effective routing','network'),('Azure network path','network'),('Target service','data')],
[n('spark',0,0,'Classic Spark runtime',['Storage hostname','Source subnet NSG'],'databricks','compute'),
n('dns',0,1,'Private DNS resolver',['Normal service FQDN','Private or public answer'],'resolver','network'),
n('private',1,0,'Private endpoint route',['Private IP destination','Check effective route'],'route-table','network'),
n('service',1,1,'Service endpoint route',['Public service address','Subnet identity enabled'],'route-table','network'),
n('tag',1,2,'Service-tag route',['Destination service match','Next hop per UDR'],'route-table','network'),
n('default',1,3,'Default / corporate route',['Other destination prefix','Virtual appliance next hop'],'route-table','network'),
n('pe',2,0,'Storage private endpoint',['DFS / Blob subresource','Private Link'],'private-endpoint','network'),
n('backbone',2,1,'Service endpoint',['Azure backbone','No extra NIC'],'vnet','network'),
n('pub',2,2,'Direct public endpoint',['Internet next hop if chosen','Explicit outbound required'],'vnet','network'),
n('fw',2,3,'Azure Firewall / NVA',['Allow approved source,','destination, port; log'],'firewall','network'),
n('adls',3,0,'ADLS private access',['Storage data authorization','No public endpoint needed'],'storage','data'),
n('selected',3,1,'ADLS public endpoint',['Selected network rules','Identity still required'],'storage','data'),
n('other',3,3,'Hybrid source / SaaS',['E.g. Oracle TCP 1521','Symmetric return path'],'gateway','data')],
[ed('spark','dns'),ed('spark','private','data'),ed('dns','service'),ed('dns','tag'),ed('dns','default'),ed('private','pe','data'),ed('pe','adls','data'),ed('service','backbone','data'),ed('backbone','selected','data'),ed('tag','pub','data'),ed('pub','selected','data'),ed('default','fw','data'),ed('fw','other','data')],
'Routes and NSGs are logical evaluations, not intermediate devices. Service endpoint and service-tag UDR are different mechanisms.')
draw('03-identity','03 | Enterprise identity and access boundaries','Human, deployment and storage identities have different lifecycles and permission scopes.',
[('Principals','identity'),('Microsoft Entra / Azure','identity'),('Authorization layer','governance'),('Protected resource','data')],
[n('human',0,0,'Human operator',['Group membership','MFA / Conditional Access'],'users','identity'),
n('pipeline',0,1,'CI/CD workload',['Federated token','No stored client secret'],None,'identity'),
n('dbx',0,2,'Databricks workload',['Runtime identity','Separate from user'],'databricks','compute'),
n('entra',1,0,'Entra authentication',['User session / OAuth','Identity provider'],None,'identity'),
n('fed',1,1,'Federated identity',['Issuer / subject / audience','Scoped deployment SP'],'sp','identity'),
n('mi',1,2,'Managed identity',['System or user assigned','Access Connector if UC MI'],'mi','identity'),
n('pim',2,0,'PIM + Azure RBAC',['Eligible role activation','Resource-scope permissions'],'pim','governance'),
n('deploy',2,1,'Deployment RBAC',['Environment-specific scope','Approval for changes'],'policy','governance'),
n('uc',2,2,'UC + storage RBAC',['Table / path privileges','Underlying storage rights'],'databricks','governance'),
n('arm',3,0,'Azure resources',['ARM management plane','No automatic data access'],'subscription','management'),
n('infra',3,1,'Terraform deployment',['Remote state is protected','No direct data grants'],'resource-group','management'),
n('adls',3,2,'ADLS Gen2',['Data-plane operations','RBAC or applicable ACL'],'storage','data'),
n('kv',3,3,'Key Vault',['Legacy secret retrieval','Least privilege'],'keyvault','identity')],
[ed('human','entra','auth'),ed('entra','pim','auth'),ed('pim','arm','auth'),ed('pipeline','fed','auth'),ed('fed','deploy','auth'),ed('deploy','infra'),ed('dbx','mi','auth'),ed('mi','uc','auth'),ed('uc','adls','auth'),ed('dbx','adls','data'),ed('mi','kv','auth')],
'Identity authenticates, authorization grants scoped operations, and network controls decide reachability.')
# Classic and serverless patterns each retain consistent layers and authorization vs data paths.
draw('04a-legacy-classic','04A | Classic compute with legacy storage access','Migration reference only: legacy Hive metastore and independently configured Spark OAuth.',
[('Azure identity / management','identity'),('Databricks control plane','control'),('Customer VNet / compute','compute'),('Azure network / data','data')],
[n('user',0,0,'User or job identity',['Entra ID / OAuth','Workspace access'],'users','identity'),
n('sp',0,1,'Entra service principal',['Tenant / client identity','Storage data role'],'sp','identity'),
n('kv',0,2,'Azure Key Vault',['Client secret, SAS or key','Optional backing for scope'],'keyvault','identity'),
n('arm',0,3,'ARM + Terraform',['Provision resources','Not a query hop'],'resource-group','management'),
n('ws',1,0,'Workspace UI / API',['Jobs + cluster orchestration','SCC relay path'],'databricks','control'),
n('hms',1,1,'Hive metastore',['Table metadata','Path references'],None,'control'),
n('secret',1,2,'Secret scope',['Secret retrieval','Databricks or Key Vault'],None,'identity'),
n('compute',2,0,'Classic compute nodes',['Host + container subnets','Separate NSG / UDR'],'vm','compute'),
n('spark',2,1,'Spark runtime',['Table or direct ABFSS','Legacy mounts / passthrough'],None,'compute'),
n('oauth',2,2,'Spark OAuth settings',['Client credentials flow','Storage access token'],None,'identity'),
n('alt',2,3,'Historical alternatives',['SAS / shared key','User credential passthrough'],None,'identity'),
n('dns',3,0,'Private DNS',['Resolve DFS / Blob FQDN','Private address'],'dns','network'),
n('pe',3,1,'DFS / Blob endpoints',['Approved Private Link','HTTPS 443'],'private-endpoint','network'),
n('storage',3,2,'ADLS Gen2',['Validate credential','Delta / Parquet files'],'storage','data')],
[ed('user','ws','auth'),ed('ws','compute'),ed('spark','hms'),ed('sp','oauth','auth'),ed('kv','secret','auth'),ed('secret','oauth','auth'),ed('compute','spark'),ed('spark','oauth','auth'),ed('spark','alt','auth'),ed('arm','compute'),ed('compute','dns'),ed('spark','pe','data'),ed('pe','storage','data'),ed('oauth','storage','auth'),ed('alt','storage','auth')],
'Legacy features and access modes vary; DBFS mounts and credential passthrough are not recommendations for new deployments.')
draw('04b-uc-classic','04B | Unity Catalog with classic compute','UC controls the permitted operation; runtime reaches data directly, using scoped credentials.',
[('Azure identity / management','identity'),('Control plane / Unity Catalog','control'),('Customer VNet / compute','compute'),('Azure network / data','data')],
[n('user',0,0,'User / job principal',['Entra sign-in / OAuth','Account-level identity'],'users','identity'),
n('mi',0,1,'Access Connector',['Conditional managed identity','System or user assigned'],'mi','identity'),
n('sp',0,2,'Service principal',['UC credential alternative','Or legacy Spark OAuth'],'sp','identity'),
n('rbac',0,3,'Azure storage permissions',['Data role scoped to storage','ACL where applicable'],'policy','identity'),
n('ws',1,0,'Workspace UI / API',['Jobs + orchestration','UC-enabled workspace'],'databricks','control'),
n('uc',1,1,'UC authorization',['Catalog / schema / table','SELECT, MODIFY, path grants'],None,'governance'),
n('location',1,2,'Storage locations',['External location + path','Managed storage hierarchy'],None,'governance'),
n('cred',1,3,'UC storage credential',['MI connector ID or SPN','Long-lived identity reference'],None,'identity'),
n('vend',1,4,'Credential vending',['Temporary scoped credential','Logical flow, not exact API'],None,'identity'),
n('compute',2,0,'Classic driver + workers',['Host + container subnet','SCC; NSG + UDR'],'vm','compute'),
n('query',2,1,'Spark / SQL runtime',['Table name or UC path','Request authorized access'],None,'compute'),
n('legacy',2,2,'Optional independent access',['Legacy Spark SPN OAuth','Where access mode permits'],None,'identity'),
n('temp',2,4,'Temporary credential',['Runtime storage request','Authorized operations only'],None,'identity'),
n('dns',3,0,'Private DNS',['Resolve normal FQDN','Private address'],'dns','network'),
n('pe',3,1,'DFS / Blob endpoints',['Storage private endpoints','HTTPS 443'],'private-endpoint','network'),
n('data',3,2,'ADLS Gen2',['Managed / external data','Azure validates credential'],'storage','data')],
[ed('user','ws','auth'),ed('ws','compute'),ed('compute','query'),ed('query','uc','auth'),ed('uc','location'),ed('location','cred'),ed('cred','mi','auth'),ed('cred','sp','auth'),ed('cred','vend','auth'),ed('vend','temp','auth'),ed('temp','query','auth'),ed('query','legacy','auth'),ed('compute','dns'),ed('query','pe','data'),ed('pe','data','data'),ed('rbac','data','auth'),ed('temp','data','auth'),ed('sp','legacy','auth')],
'Access Connector not mandatory for SPN storage credentials or independent legacy OAuth; private endpoints carry data, not identity.')
draw('04c-uc-serverless','04C | Unity Catalog with serverless compute','Account-level network configuration differs from classic; UC authorization and storage identity still matter.',
[('Azure identity / management','identity'),('Databricks control / account','control'),('Databricks-managed network','compute'),('Customer Azure resources','data')],
[n('user',0,0,'User / job principal',['Entra authentication','Workspace permissions'],'users','identity'),
n('mi',0,1,'Access Connector',['If UC credential uses MI','Storage data role'],'mi','identity'),
n('sp',0,2,'Service principal',['Alternative UC credential','Secret lifecycle overhead'],'sp','identity'),
n('rbac',0,3,'Storage data permissions',['Underlying identity scope','Applicable RBAC / ACL'],'policy','identity'),
n('ws',1,0,'Workspace + orchestration',['Jobs / notebooks / SQL','Serverless launch'],'databricks','control'),
n('uc',1,1,'Unity Catalog',['Table / path privileges','Storage location mapping'],None,'governance'),
n('cred',1,2,'Storage credential',['MI or SPN reference','Temporary credential vending'],None,'identity'),
n('ncc',1,3,'Regional NCC',['Workspace association','Private endpoint rules'],None,'network'),
n('policy',1,4,'Serverless network policy',['Control permitted egress','Feature availability varies'],None,'governance'),
n('sv',2,0,'Serverless compute',['Databricks-managed lifecycle','No customer NSG / UDR'],'databricks','compute'),
n('q',2,1,'SQL / Spark runtime',['Governed table or path','Scoped credentials'],None,'compute'),
n('pe',2,2,'Managed private endpoint',['NCC configures supported PE','Managed DNS / networking'],'private-endpoint','network'),
n('approval',3,2,'Connection approval',['Target resource owner','Approve required subresources'],'private-link','network'),
n('data',3,3,'ADLS Gen2',['DFS / Blob as required','Validate data permissions'],'storage','data')],
[ed('user','ws','auth'),ed('ws','sv'),ed('sv','q'),ed('q','uc','auth'),ed('uc','cred','auth'),ed('cred','mi','auth'),ed('cred','sp','auth'),ed('cred','q','auth'),ed('ncc','pe'),ed('policy','q','auth'),ed('q','pe','data'),ed('pe','approval'),ed('pe','data','data'),ed('rbac','data','auth')],
'Serverless compute does not inherit the customer hub firewall or injected subnets. NCC configures connectivity, not authorization.')
draw('05-07-govern-operate','05–07 | Governance, delivery and operations','Separate the deployment identity from runtime identities; monitor policies and workload health.',
[('Governance','governance'),('Delivery / management','management'),('Workload / data','compute'),('Operations','operations')],
[n('policy',0,0,'Azure Policy',['Management-group initiative','Audit before deny'],'policy','governance'),
n('uc',0,1,'Unity Catalog',['Catalog binding + grants','Lineage and audit'],'databricks','governance'),
n('pur',0,2,'Microsoft Purview',['Discovery / classification','Not the query gate'],None,'governance'),
n('git',1,0,'Version control / CI',['Static checks + review','No deploy on untrusted PR'],None,'management'),
n('oidc',1,1,'Federated deploy identity',['Environment approvals','Scoped Azure RBAC'],'sp','identity'),
n('tf',1,2,'Terraform + remote state',['Protected storage backend','Plan then approved apply'],'resource-group','management'),
n('vnet',2,0,'Network and security',['Hub/spoke + private DNS','Firewall and NSGs'],'vnet','network'),
n('dbx',2,1,'Databricks workspace',['Compute and data governance','DEV / TEST / PROD'],'databricks','compute'),
n('adls',2,2,'Storage account',['Private data','Least privilege'],'storage','data'),
n('mon',3,0,'Azure Monitor',['Resource metrics + alerts','Activity logs'],'monitor','operations'),
n('log',3,1,'Log Analytics',['Diagnostic settings','Central security triage'],'logs','operations'),
n('cost',3,2,'Cost / system tables',['DBUs + Azure costs','Tags, budgets, alerts'],None,'operations')],
[ed('policy','vnet'),ed('uc','dbx','auth'),ed('pur','adls'),ed('git','oidc','auth'),ed('oidc','tf','auth'),ed('tf','vnet'),ed('tf','dbx'),ed('tf','adls'),ed('dbx','adls','data'),ed('vnet','mon'),ed('dbx','log'),ed('adls','log'),ed('dbx','cost')],
'Management-plane policies, data-plane grants and monitoring controls are complementary; review evidence before production rollout.')
