import fs from 'node:fs/promises';import path from 'node:path';import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const W=path.dirname(new URL(import.meta.url).pathname).replace(/^\/([A-Za-z]:)/,'$1'),S=path.join(W,'stage'),O=path.join(W,'outputs','alibaba_b1_lattice_ab');await fs.mkdir(O,{recursive:true});
const z=JSON.parse(await fs.readFile(path.join(S,'COMPARISON.json'),'utf8')),wb=Workbook.create();
const sum=wb.worksheets.add('对照汇总'),data=wb.worksheets.add('逐次记录'),pairs=wb.worksheets.add('同种子配对');
function base(sh,r){sh.showGridLines=false;sh.getRange(r).format.font={name:'Arial',size:11,color:'#172333'};sh.getRange(r).format.rowHeight=24;sh.getRange(r).format.columnWidth=18;sh.getRange(r).format.verticalAlignment='center';}
function title(sh,t){sh.getRange('A2').values=[[t]];sh.getRange('A2').format.font={name:'Arial',size:16,bold:true,color:'#253E61'};}
function head(sh,r){sh.getRange(r).format={fill:'#253E61',font:{name:'Arial',size:11,bold:true,color:'#FFFFFF'},rowHeight:34,horizontalAlignment:'center',verticalAlignment:'center'};}
base(sum,'A1:H19');base(data,'A1:Q95');base(pairs,'A1:M35');sum.tabColor='#253E61';title(sum,'60类松约束：原版与整数CDF修复版');
sum.getRange('A4:H4').values=[['版本与资源条件','成功/30','成本（有效均值）','训练概率','未来概率','未来达标/30','平均总耗时 (s)','平均CDF耗时 (s)']];head(sum,'A4:H4');sum.getRange('A4:A7').format.columnWidth=38;sum.getRange('B4:B7').format.columnWidth=13;sum.getRange('C4:H7').format.columnWidth=22;
data.getRange('A1').values=[['来源：冻结算例及本轮PROTOCOL、COMPARISON.json；整数计数决定达标标记。']];
data.getRange('A2').values=[['https://github.com/quanliangwen/1/tree/2a0c6d413321c161d85171882efb71d69dfb8c7f/CCMCKP/alibaba_plan2_b1_oos_20261212']];
data.getRange('A3').values=[['标记1=是、0=否；失败运行的成本及概率留空。历史30次与本轮60次分别标注。']];
data.getRange('A4:Q4').values=[['运行ID','组别','种子','重复','CPU核','有效 (1/0)','相对成本','训练概率','未来概率','未来达标 (1/0)','总耗时 (s)','CDF耗时 (s)','用户CPU (s)','系统CPU (s)','亲和偏移次数','代表 (1/0)','失败原因']];head(data,'A4:Q4');
const flag=v=>v==null?null:(v?1:0);const rows=z.rows.map(r=>[r.identity,r.arm,r.seed,r.rep,r.cpu??null,flag(r.valid),r.cost??null,r.training?.probability??null,r.future?.probability??null,flag(r.future?.passes_099),r.whole_seconds,r.native_CDF_elapsed??null,r.usage?.user_seconds??null,r.usage?.system_seconds??null,r.arm==='historical_original'?null:0,flag(r.representative),r.technical_failure??r.scientific_failure??null]);
data.getRange('A5:Q94').values=rows;data.tables.add('A4:Q94',true,'AllNinetyRuns');data.freezePanes.freezeRows(4);data.freezePanes.freezeColumns(2);data.getRange('A4:B94').format.columnWidth=29;data.getRange('G5:G94').setNumberFormat('0.000000');data.getRange('H5:I94').setNumberFormat('0.000000%');data.getRange('K5:N94').setNumberFormat('0.000');data.getRange('Q5:Q94').format.columnWidth=48;
for(const col of ['F','J','O','P'])data.getRange(`${col}5:${col}94`).format.horizontalAlignment='center';
const labels=['原版历史：混合共享资源','原版本轮：固定绑核','修复版本轮：固定绑核'];
for(let i=0;i<3;i++){
 const row=i+5,a=i*30+5,b=a+29,r=c=>`'逐次记录'!${c}${a}:${c}${b}`;sum.getRange(`A${row}`).values=[[labels[i]]];
 sum.getRange(`B${row}:H${row}`).formulas=[[`=SUM(${r('F')})`,`=IF(B${row}>0,AVERAGE(${r('G')}),"NA")`,`=IF(B${row}>0,AVERAGE(${r('H')}),"NA")`,`=IF(B${row}>0,AVERAGE(${r('I')}),"NA")`,`=SUM(${r('J')})`,`=AVERAGE(${r('K')})`,`=IF(COUNT(${r('L')})>0,AVERAGE(${r('L')}),"NA")`]];
}
sum.getRange('C5:C7').setNumberFormat('0.0000');sum.getRange('D5:E7').setNumberFormat('0.000000%');sum.getRange('G5:H7').setNumberFormat('0.000');
sum.getRange('A9').values=[['本轮：同种子同CPU配对，原/修复各30次；单线程、最多30个优化器，先后顺序交替。']];
sum.getRange('A10').values=[['资源为非独占固定绑核；记录核心及SMT兄弟核负载，不等同于管理员划定的独占CPU。']];
sum.getRange('A11').values=[['严格事件 P(总延迟 < 479ms) ≥ 0.99；60类×20物品×1800训练样本，每次预算600秒。']];
sum.getRange('A12').values=[['成本与概率只统计有效方案，失败保留在30次分母中；NA表示未取得可汇总的有效方案。']];
sum.getRange('A13').values=[['训练方案全部冻结后评价未来窗；历史结果单独列示，未替代本轮原版对照。']];
sum.getRange('A14').values=[['相对成本代理；独立经验边际组合概率。该半合成基准不代表已观测完整生产链SLA。']];
sum.getRange('A15').values=[['修复：整数毫秒精确CDF点证书；先认证本次候选中的高FFT分数方案，再改进成本。']];
sum.getRange('A16').values=[['平均总耗时包含失败运行；正式搜索结束后才启动审计，审计耗时不计入搜索时间。']];
title(pairs,'固定CPU上的同种子配对');pairs.getRange('A4:M4').values=[['重复','种子','CPU核','运行顺序','原版有效','修复有效','原版成本','修复成本','成本变化','原版耗时 (s)','修复耗时 (s)','原版未来概率','修复未来概率']];head(pairs,'A4:M4');
const pr=z.paired_rows.map(p=>[p.rep,p.seed,p.cpu,p.order[0]==='original'?'原版→修复':'修复→原版',flag(p.original_valid),flag(p.repaired_valid),p.original_cost??null,p.repaired_cost??null,null,p.original_seconds,p.repaired_seconds,p.original_future??null,p.repaired_future??null]);pairs.getRange('A5:M34').values=pr;
for(let i=5;i<=34;i++)pairs.getRange(`I${i}`).formulas=[[`=IF(AND(E${i}=1,F${i}=1),H${i}-G${i},"")`]];
pairs.tables.add('A4:M34',true,'ThirtyPairs');pairs.freezePanes.freezeRows(4);pairs.freezePanes.freezeColumns(3);pairs.getRange('G5:I34').setNumberFormat('0.000000');pairs.getRange('J5:K34').setNumberFormat('0.000');pairs.getRange('L5:M34').setNumberFormat('0.000000%');pairs.getRange('J4:M34').format.columnWidth=22;pairs.getRange('D5:F34').format.horizontalAlignment='center';
wb.recalculate();const values=sum.getRange('B5:H7').values;
for(let i=0;i<3;i++){
 const g=z.groups[i],v=values[i];if(v[0]!==g.valid||v[4]!==g.future_pass_count)throw Error('Count mismatch '+i);
 if(g.valid>0){if(Math.abs(v[1]-g.cost_mean)>1e-8||Math.abs(v[2]-g.training_probability_mean)>1e-12||Math.abs(v[3]-g.future_probability_mean)>1e-12)throw Error('Summary mismatch '+i);}else if(v[1]!=='NA'||v[2]!=='NA'||v[3]!=='NA')throw Error('Missing values concealed');
 if(Math.abs(v[5]-g.mean_seconds)>1e-8)throw Error('Timing mismatch '+i);
}
const errors=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:100},maxChars:3000});await fs.writeFile(path.join(O,'FORMULA_SCAN.txt'),errors.ndjson);
for(const [sh,range,name]of [[sum,'A1:H17','summary'],[data,'A4:Q12','runs'],[pairs,'A1:M12','pairs']]){const b=await wb.render({sheetName:sh.name,range,scale:1.2,format:'png'});await fs.writeFile(path.join(O,name+'.png'),new Uint8Array(await b.arrayBuffer()));}
const out=await SpreadsheetFile.exportXlsx(wb);await out.save(path.join(O,'B1_Integer_CDF_Fixed_Affinity_Comparison.xlsx'));await fs.copyFile(path.join(O,'B1_Integer_CDF_Fixed_Affinity_Comparison.xlsx'),path.join(S,'B1_Integer_CDF_Fixed_Affinity_Comparison.xlsx'));console.log(JSON.stringify({status:'RECALCULATED_RECONCILED_EXPORTED',summary:values}));
