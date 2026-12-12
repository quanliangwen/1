import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const W=path.dirname(new URL(import.meta.url).pathname).replace(/^\/([A-Za-z]:)/,'$1');
const S=path.join(W,'stage'), O=path.join(W,'outputs','alibaba_b1_oos_20261212');await fs.mkdir(O,{recursive:true});
const data=JSON.parse(await fs.readFile(path.join(S,'OOS_EVALUATION.json'),'utf8'));
const wb=Workbook.create();const summary=wb.worksheets.add('六例对比'),stats=wb.worksheets.add('30次统计'),runs=wb.worksheets.add('运行明细');
const all=[summary,stats,runs];
function base(sh,range){sh.showGridLines=false;sh.getRange(range).format.font={name:'Arial',size:11,color:'#172333'};sh.getRange(range).format.rowHeight=24;sh.getRange(range).format.verticalAlignment='center';sh.getRange(range).format.columnWidth=16;}
function head(sh,r){const q=sh.getRange(r);q.format={fill:'#253E61',font:{name:'Arial',size:11,bold:true,color:'#FFFFFF'},rowHeight:32,horizontalAlignment:'center',verticalAlignment:'center'};}
function title(sh,text){sh.getRange('A2').values=[[text]];sh.getRange('A2').format.font={name:'Arial',size:16,bold:true,color:'#253E61'};}
base(summary,'A1:H19');base(stats,'A1:L15');base(runs,'A1:R185');
summary.tabColor='#253E61';title(summary,'B1：成本、训练概率与未来概率');
summary.getRange('A4:H4').values=[['规模 m×N×L','约束','T (ms)','固定方案','成本（相对值）','训练概率','未来概率','未来 ≥ 0.99']];head(summary,'A4:H4');
const header=['运行ID','案例','类别m','物品N','样本L','约束','T (ms)','重复','种子','有效 (1/0)','成本（相对值）','训练概率','未来概率','训练达标 (1/0)','未来达标 (1/0)','总耗时 (s)','代表 (1/0)','失败原因'];
runs.getRange('A1').values=[['原始数据与实验来源（版本及校验和见随附协议和 JSON 结果）']];
runs.getRange('A2').values=[['https://github.com/quanliangwen/1/tree/fee633a7a2a5658251458a596a3741c7a8fec974/CCMCKP/alibaba_plan2_3d_stress_20261211']];
runs.getRange('A3').values=[['标记：1=是，0=否；达标阈值99/100。无有效方案时成本、概率及达标标记留空。']];
runs.getRange('A4:R4').values=[header];head(runs,'A4:R4');
const flag=v=>v==null?null:(v?1:0);
const rows=data.rows.map(r=>{const c=r.case;const reason=r.technical_failure?'硬截止未完成':r.scientific_failure?('预算内未获认证解'+(r.audit_issue?'；CDF回收审计问题':'')):null;return [r.identity,c.index,c.m,c.N,c.L,c.intensity==='tight'?'紧':'松',c.tmax,r.rep,r.seed,flag(r.valid),r.cost??null,r.training?.probability??null,r.future?.probability??null,flag(r.training?.passes_099),flag(r.future?.passes_099),r.whole_seconds,flag(r.representative),reason];});
runs.getRange('A5:R184').values=rows;runs.tables.add('A4:R184',true,'AllRuns');runs.freezePanes.freezeRows(4);runs.freezePanes.freezeColumns(1);runs.getRange('R4:R184').format.columnWidth=48;
runs.getRange('K5:K184').setNumberFormat('0.000000');runs.getRange('L5:M184').setNumberFormat('0.000000%');runs.getRange('P5:P184').setNumberFormat('0.000');runs.getRange('A4:A184').format.columnWidth=17;runs.getRange('J4:Q184').format.columnWidth=20;
runs.getRange('F5:F184').format.horizontalAlignment='center';runs.getRange('R5:R184').format.columnWidth=64;
for(const col of ['J','N','O','Q'])runs.getRange(`${col}5:${col}184`).format.horizontalAlignment='center';
for(let i=0;i<data.representatives.length;i++){
 const r=data.representatives[i],c=r.case,k=data.rows.findIndex(x=>x.identity===r.identity)+5,t=i+5;
 summary.getRange(`A${t}:D${t}`).values=[[`${c.m}×${c.N}×${c.L}`,c.intensity==='tight'?'紧':'松',c.tmax,r.identity]];
 summary.getRange(`E${t}:H${t}`).formulas=[[`='运行明细'!K${k}`,`='运行明细'!L${k}`,`='运行明细'!M${k}`,`=IF('运行明细'!O${k},"达标","未达标")`]];
}
summary.getRange('A4:A10').format.columnWidth=23;summary.getRange('B4:C10').format.columnWidth=11;summary.getRange('D4:H10').format.columnWidth=20;
summary.getRange('E5:E10').setNumberFormat('0.0000');summary.getRange('F5:G10').setNumberFormat('0.000000%');
for(const col of ['B','D','H'])summary.getRange(`${col}5:${col}10`).format.horizontalAlignment='center';
summary.getRange('A12').values=[['代表方案：每例30次中训练成本最低者；成本相同时按重复编号和物品编号排序。']];
summary.getRange('A13').values=[['全部方案先冻结，再读取未来窗；未按未来概率选择方案或调整门槛。']];
summary.getRange('A14').values=[[`60类松约束：${data.groups[5].valid}/30次有效；其余五例均30/30次有效。`]];
summary.getRange('A15').values=[['成本为原冻结数据的相对成本代理，不是美元或实测云账单。']];
summary.getRange('A16').values=[['概率为独立经验边际乘积分布下 P(总延迟 < T)，不是完整生产调用链的达标率。']];
summary.getRange('A17').values=[['达标按整数计数严格比较99/100；显示概率仅作阅读，不参与判断。']];
title(stats,'每例30次：成本与未来表现稳定性');
stats.getRange('A4:L4').values=[['案例','类别m','约束','有效/30','失败/30','平均成本','成本标准差','最低成本','未来达标/30','平均未来概率','最低未来概率','平均耗时 (s)']];head(stats,'A4:L4');
for(let i=0;i<6;i++){
 const c=data.groups[i].case,t=i+5,a=i*30+5,b=a+29;
 stats.getRange(`A${t}:C${t}`).values=[[c.index,c.m,c.intensity==='tight'?'紧':'松']];
 const rr=col=>`'运行明细'!${col}${a}:${col}${b}`;
 stats.getRange(`D${t}:L${t}`).formulas=[[`=SUM(${rr('J')})`,`=30-D${t}`,`=IF(D${t}>0,AVERAGE(${rr('K')}),"")`,`=IF(D${t}>1,STDEV.S(${rr('K')}),"")`,`=IF(D${t}>0,MIN(${rr('K')}),"")`,`=SUM(${rr('O')})`,`=IF(D${t}>0,AVERAGE(${rr('M')}),"")`,`=IF(D${t}>0,MIN(${rr('M')}),"")`,`=AVERAGE(${rr('P')})`]];
}
stats.getRange('F5:H10').setNumberFormat('0.0000');stats.getRange('J5:K10').setNumberFormat('0.000000%');stats.getRange('L5:L10').setNumberFormat('0.000');stats.getRange('D4:L10').format.columnWidth=20;
stats.getRange('C5:C10').format.horizontalAlignment='center';
stats.getRange('A12').values=[['成本及概率仅对有效方案统计；含硬截止在内的失败计入分母30，不补跑，详见明细原因。']];
stats.getRange('A13').values=[['30个优化随机种子不代表30个独立未来数据集，不能据此构造总体SLA置信区间。']];
for(const sh of [summary,stats]){sh.getRange('A12:L17').format.wrapText=false;}
summary.getRange('H5:H10').conditionalFormats.add('containsText',{text:'未达标',format:{fill:'#FCE7E7',font:{color:'#A22222'}}});
wb.recalculate();
const sv=summary.getRange('E5:H10').values,st=stats.getRange('D5:L10').values;
for(let i=0;i<6;i++){
 const r=data.representatives[i],g=data.groups[i];
 if(Math.abs(sv[i][0]-r.cost)>1e-9 || Math.abs(sv[i][1]-r.training.probability)>1e-12 || Math.abs(sv[i][2]-r.future.probability)>1e-12 || sv[i][3]!== (r.future.passes_099?'达标':'未达标'))throw Error('Summary mismatch '+i);
 if(st[i][0]!==g.valid || st[i][5]!==g.future_pass_count || Math.abs(st[i][2]-g.cost_mean)>1e-8)throw Error('Statistics mismatch '+i+' '+JSON.stringify(st[i]));
}
const inspect=await wb.inspect({kind:'region',sheetId:summary.name,range:'A4:H10',maxChars:4500});
await fs.writeFile(path.join(O,'INSPECT.txt'),inspect.ndjson);
const errors=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:100},maxChars:3000});
await fs.writeFile(path.join(O,'FORMULA_SCAN.txt'),errors.ndjson);
for(const [sh,range,name]of [[summary,'A1:H18','summary'],[stats,'A1:L14','statistics'],[runs,'A4:Q13','runs'],[runs,'J167:R179','failures']]){
 const blob=await wb.render({sheetName:sh.name,range,scale:1.3,format:'png'});await fs.writeFile(path.join(O,name+'.png'),new Uint8Array(await blob.arrayBuffer()));
}
const x=await SpreadsheetFile.exportXlsx(wb);await x.save(path.join(O,'Alibaba_B1_Training_Future_Comparison.xlsx'));
await fs.copyFile(path.join(O,'Alibaba_B1_Training_Future_Comparison.xlsx'),path.join(S,'Alibaba_B1_Training_Future_Comparison.xlsx'));
console.log(JSON.stringify({status:'EXPORTED_VERIFIED',summary:sv,statistics:st,output:O}));
