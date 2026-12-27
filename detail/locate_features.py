from dots import *
from scipy.optimize import least_squares
data={
'A':{
'small':[(164,120),(441,125),(716,130),(978,141),None, (158,341),(434,345),(706,347),(970,353),None,(162,562),(436,567),(708,566),(973,571),None,(163,787),(438,790),(710,788),(975,793),None],
'line_inside':[(138,164),(409,162),(679,161),(942,164),(1215,164),None,(406,377),(677,375),(940,376),(1211,370),None,(409,600),(676,598),(940,603),None,(139,829),(407,828),(673,825),(936,827),(1209,817)],
'line_rim':[(132,58),(404,50),(691,47),(961,53),(1234,58),None,(406,284),(687,279),(959,281),(1233,286),None,(406,494),(686,491),(961,495),None,(130,715),(406,710),(687,714),(960,715),(1231,718)]},
'B':{
'round':[(148,92),(419,90),(687,87),(958,87),(1228,90),(141,314),(415,312),(686,311),(957,310),(1230,312),(143,531),(415,529),(686,527),(957,529),(1228,529),(144,747),(417,746),(685,744),(956,746),(1227,745)],
'small':[(112,109),(378,116),(648,122),(926,131),(1204,137),(114,333),(383,335),(656,340),(932,343),(1212,347),(114,555),(382,556),(654,559),(931,563),(1208,565),(112,777),(379,777),(650,778),(928,779),(1206,780)],
'line_inside':[None,None,(688,153),(960,151),(1235,150),None,None,(685,369),(960,368),(1238,367),None,None,(688,592),(963,594),(1238,593),None,None,(687,817),(963,817),(1236,815)],
'line_rim':[(147,42),(409,43),(678,41),(945,47),(1218,59),(142,274),(409,271),(677,277),(945,280),(1218,286),(143,486),(410,485),(677,487),(946,493),(1218,499),(141,708),(411,699),(676,701),(947,706),(1219,717)]}}
outcomes={}
for s,datum in data.items():
    O,M=load(s)
    outcomes[s]={}
    for label,pts in datum.items():
        centers=json.loads((D/(s+('line' if 'line' in label else 'dots')+'.json')).read_text())
        uv=[]
        for k,(n,cc) in enumerate(centers.items()):
            if pts[k] is None:continue
            xy=(np.array(pts[k])-[272*(k%5),220*(k//5)]-.5)*.5+cc-[68,55]
            uv.append((n,xy))
        def residual(q):
            return np.stack([project([q],C[n])[0]-xy for n,xy in uv])
        X=least_squares(lambda q: residual(q).ravel(),O,loss='soft_l1',f_scale=1.0).x
        ds=np.linalg.norm(residual(X),axis=1)
        print(s,label,'world',X.round(3),'local',((X-O)@M).round(3),'median',round(np.median(ds),2),'n',len(ds))
        outcomes[s][label]=dict(world=X.tolist(),local=((X-O)@M).tolist(),median_px=float(np.median(ds)),N=len(ds),p95_px=float(np.percentile(ds,95)),clicks={n:xy.tolist() for n,xy in uv})
(D/'detail_points.json').write_text(json.dumps(outcomes,indent=2))
