from pathlib import Path
import json,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
W=Path(__file__).resolve().parent;S=W/'stage';z=json.loads((S/'ANALYSIS.json').read_text(encoding='utf-8'))
font=Path('C:/Windows/Fonts/msyh.ttc')
if font.exists():font_manager.fontManager.addfont(str(font));plt.rcParams['font.family']=font_manager.FontProperties(fname=str(font)).get_name()
plt.rcParams.update({'axes.unicode_minus':False,'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'path'})
for metric,title,ylabel,name in [('future_mean','增大训练样本量后的未来经验概率','未来概率（%）','OOS_probability_by_L'),('positive_gap_mean','增大训练样本量后的正向泛化掉点','正向掉点（百分点）','Positive_gap_by_L')]:
 fig,axs=plt.subplots(2,3,figsize=(12.8,7.2));fig.suptitle(title,fontsize=16,y=.99)
 for base,ax in enumerate(axs.flat,1):
  gg=[g for g in z['groups'] if g['base_case_index']==base];xs=np.array([g['L'] for g in gg]);ys=np.array([g[metric]*100 if g[metric] is not None else np.nan for g in gg]);cis=np.array([[v*100 if v is not None else np.nan for v in g[metric+'_CI95']] for g in gg]);err=np.maximum(0,np.array([ys-cis[:,0],cis[:,1]-ys]))
  ax.errorbar(xs,ys,yerr=err,color='#245587',marker='o',capsize=4,linewidth=1.7,markersize=5);a=gg[0];ax.set_title(f"{a['m']}类 {'紧' if a['intensity']=='tight' else '松'}约束  T={a['T_ms']} ms");ax.set_xticks(xs);ax.set_xlabel('每个物品的训练样本量 L');ax.set_ylabel(ylabel);ax.grid(axis='y',alpha=.22)
  if metric=='future_mean':ax.axhline(99,color='#9B3F36',linestyle='--',linewidth=1,label='0.99门槛')
  else:
   ax.axhline(0,color='#777777',linewidth=.8)
   if np.nanmax(np.nan_to_num(cis))<.01:ax.set_ylim(-.005,.05)
  if any(g['valid']<30 for g in gg):ax.text(.02,.03,'存在未返回方案 均值仅含有效返回',transform=ax.transAxes,fontsize=8,color='#9B3F36')
 fig.text(.5,.018,'30组独立配对训练抽样的均值与95% Bootstrap区间。未来经验池固定；区间不代表真实生产请求概率的置信界。',ha='center',fontsize=9);fig.tight_layout(rect=[0,.045,1,.95]);fig.savefig(S/(name+'.png'),dpi=220,bbox_inches='tight');fig.savefig(S/(name+'.svg'),bbox_inches='tight');plt.close(fig)
print('PLOTTED_TWO_SIX_PANEL_FIGURES')
