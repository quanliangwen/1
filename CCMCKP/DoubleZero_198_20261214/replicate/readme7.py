from report7 import *
from finalize7 import table
a=json.loads((dest/'audit.json').read_bytes())
z=table("frontier.csv");m={x['scheme']:x for x in z}
p=table("price_keys.csv")
r=m["strict_short_2"]
health={x['scheme']:x for x in table("topology_checks.csv")}
u=health['strict_short_2']
w=health['shared_full_2']
c=table("max_depth_coverage.csv")
t=table("availability.csv")
def formatrow(key):
    x=m[key]
    return '| '+' | '.join([key,x['epoch'],x['classes'],x['options'].replace('|','、'),x['items'],x['windows'],x['min_item']+'–'+x['max_item'],x['all_complete'],x['max_hops']])+' |'
text=f"""# DoubleZero 的 CCMCKP 数据可用性核查

核查日期为 2026 年 12 月 14 日。扫描了主网公测历史快照第 31–228 期，连续 198 期，合计 {a['bytes']:,} 字节。逐份核对文件长度、单段或多段 S3 ETag，另计算 SHA-256。快照中起止时间覆盖 {a['first'][:10]} 至 {a['last'][:10]} UTC。筛选后有实测值的不同链路公钥共 {a['links']} 个，所用序列中正 RTT 共 {a['positive']:,} 条，零值标记 {a['zero']:,} 条。已忽略 1,134 条不匹配活跃链路的序列，排除第 205、206 期各 4 条位置不符的序列，另有 208 条序列全为零，不参与选路。上述统计包含不同方向和不同周期，不能当作同一件物品的样本。

**结论**　可以构造设备接续的候选路径，逐链路 RTT 来自实测。公开数据未给出与链路公钥一一对应的合同租金，不能据此宣称“全真实成本最小化”。候选路径由拓扑构造，历史快照不能证明流量曾沿整条组合路径转发，也不能证明各段可单独购买或底层光纤完全分离。

**主要取舍**　严格的 9 类双选实例出自第 179 期，有 512 种串联组合，18 条备选路径共使用 51 条不同登记链路，具有同一个登记拓扑键。每类的两条跨区主链路也分别来自不同贡献方。51 条中 47 条健康标记为 Pending、4 条为 ReadyForService。马赛经新加坡、东京、西雅图、芝加哥、纽约、伦敦、阿姆斯特丹、法兰克福抵达华盛顿的绕行十分明显。适合用作有指定途经点的压力测试，普通点对点业务要先用真实业务路线限定途经点。

举例看第 179 期的新加坡至东京。第一件是 dz-sg1-sw01 → dz-ty9-sw01，第二件是 dz-sg1-sw01 → dz100a-sgp1-tsw → dz115a-tyo2-tsw → dz-ty9-sw01，登记瓶颈带宽都是 100 Gbps。选择后一件只加三段 RTT。封装在同一类别中的前一件不参与求和。

## 单期规模

先最大化连续类别数，再最大化物品总数。每类对应两个相邻都市区之间的一段，每件物品是一条完整备选路径。都市区按 exchange 公钥区分，沿整条路径不回访，段内恰跨一个都市区边界。每类至少两个方案，起点和终点按设备公钥严格相等，相邻类别在同一台设备接续。设备和链路都须 Activated，匹配当期方向、位置及实际探测。任意组合中无重复设备或链路，邻段只共用连接点。**这是一组有明确限制的最大规模，不能外推到任意分段规则。**

|方案|期号|类别|各类物品数|总物品|每件共同时间槽|逐件有效样本范围|全物品同时有效|最长单件跳数|
|---|---:|---:|---|---:|---:|---:|---:|---:|
"""
for key in ['strict_short_2','strict_short_0','strict_full_2','strict_full_0','strict_short_3','strict_short_4','distinct_full_2','shared_short_2','shared_full_2','shared_full_3','shared_full_4','shared_full_5','shared_full_105']:
    if key in m:text+=formatrow(key)+'\n'
text+=f"""
- strict 同类各路径之间也不共用内部设备或链路。后缀 2、3、4 表示每类固定件数，0 表示允许各类不同。相同规模时优先全物品同时有效数，其次共同时间槽数。
- distinct 同类允许共享接入段，每个跨都市区链路只算一个选项。shared 允许同类互斥选项共享部分线路，物品按不同的完整路径区分。这两组的后缀表示每类物品数下限。共享段只在选中路径中计一次。两种口径选择满足最大类别及总件数的一组拓扑代表后计样本，在各期代表间取共同有效数较高的方案。样本数不声称在所有同规模替代方案中最优。
- short 限制每件至多 4 跳，full 允许任意简单路径长度，仍不借道第三个都市区。大规模方案可能绕行。若按同一对设备间的直接跨区链路定义物品，198 期每一期的最大平行边数均为 1，不能用城市间多条线路代替设备间的平行边。
- 遍历所有符合条件的单段路径。严格口径按内部设备不相交枚举组合，使用访问过的都市区、交界设备和时间窗剪枝。另两种口径用动态规划枚举到达侧内部设备集合。固定拓扑下多加入一个满足掩码的方案不会恶化拓扑规模。共同时间窗由结果再核验。

**线路独立性与状态**　shared_full_2 的每类不同跨区主链路数依次为 {w['distinct_intermetro_links'].replace('|','、')}，其中只有一条跨区主链路的类别仅提供进出城路径差异。strict_short_2 的设备链路具有 {u['explicit_topology_keys_common']} 个共同登记的拓扑键，{u['declared_ready']} 条标记 ReadyForService，{u['pending']} 条标记 Pending，{u['other_or_absent']} 条其他或未提供。Activated、存在 RTT 和正式交付状态属于不同信息。本次按快照激活和观测记录选取，未要求商用交付。详见 topology_checks.csv。

## 实验建议和 99% 约束

优先检查第 {r['epoch']} 期的 strict_short_2，串联顺序为 **{r['metros']}**。设备为 `{r['devices']}`。共 {r['links']} 条不同链路，{r['combinations']} 种组合。最长标称采样时差 {r['max_offset_s']} 秒。选这期是为了展示较完整数据，不能用这项事后选择证明网络长期达标。

|规则|达到最大类别的期数|按期计候选路径组数|其中至少一个组合观测覆盖率达 99%|所有物品共同覆盖达 99%|
|---|---:|---:|---:|---:|
"""
for h in ['short','full']:
    v=[x for x in c if x['mode']==h]
    text+='| '+h+' | '+str(len(v))+' | '+' | '.join(str(sum(int(x[k]) for x in v)) for k in ['families','at_least_one_selection_99','joint_99'])+' |\n'
text+="""
上表仅对严格且每类两件的最长链。覆盖率只判断是否有有效读数。对每个组合、每个共同时间槽，把沿途每条链路出发端探测的 RTT 各加一次，不再加反向 RTT。任一选中段缺测或丢包时将该槽视作未成功，分母保持不变。余下各槽中，合计 RTT 严格小于约定阈值的次数除以总槽数应至少为 0.99。未给定业务阈值，因此本文不判定时延 SLA 是否达标。可根据独立业务目标预设阈值，在未参与选线的时间段验证。

实测单位为微秒。使用序列起始时间及 10 秒间隔恢复标称时刻，四舍五入到最近 UTC 10 秒槽，取各物品同窗交集。0 是丢失标志。全物品同时有效列只说明可提取多少行完整数值，若只保留完整行，可能高估成功率。逐段 RTT 之和是双向时延代理，无法还原同一个包的端到端单向时延，且存在时钟偏移、时间相关性和共因拥塞。以同槽联合观测复核有助于保留相关性，独立卷积需另作假设。

单独最大化单期严格双选的完整槽数时，第 106 期可达 16,088 个，但只剩一类。第 210 期法兰克福至阿姆斯特丹有 105 条允许共享的简单路径，合计仅涉及 22 条登记链路，不代表能购入 105 条独立专线。各维度最大值不能组合成一个算例。

## 跨期同一组路径

逐期锁定每件物品的设备、方向、链路公钥、都市区、位置、贡献方和带宽，在对应规格的最大类别数上枚举同一路径组。按时间合并，重叠槽优先保留起始较早的周期，间断处不补值。下表为各规格总槽最多的路径组。未要求连续出现，不能把它当成一段连续的 SLA 合同。

|限制|类别×每类件数|覆盖期数|每件时间槽|逐件有效范围|全部共同有效|满足 99% 观测覆盖的组合数|
|---|---|---:|---:|---:|---:|---:|
"""
for x in t:
    key=x['scheme']
    if not key.startswith('stable_') or not key.endswith('_0'):continue
    text+='| '+' | '.join([key.split('_')[1],x['classes']+' × '+x['items'].split('|')[0],str(len(x['epochs'].split('|'))),x['slots'],x['min_item']+'–'+x['max_item'],x['all_complete'],x['at_least_99pct_observable']+'/'+x['selections']])+' |\n'
text+=f"""
## 目标成本

检查全部快照的链路字段，未见线路月租、安装费或逐链路报价。{sum(int(x['metro_prices_in_snapshot']) for x in p)} 期含 metro_prices，共 {sum(int(x['keys']) for x in p)} 个按期计的键，{sum(int(x['exchange_matches']) for x in p)} 个匹配都市区、{sum(int(x['active_link_matches']) for x in p)} 个匹配活跃链路。[奖励计算说明](https://github.com/malbeclabs/doublezero/tree/main/offchain/crates/contributor-rewards#reward-calculation-methodology)将目的地价格用于业务需求优先级，Shapley 分配为贡献者的奖励。[Edge 订阅费](https://docs.malbeclabs.com/solana/edge/subscribe/)按接收机器和城市计费，[TeraSwitch 定价](https://teraswitch.com/pricing)按服务器和区域流量计价，均无法核对为指定链路的实际租金。

quotes.csv 按期号和链路公钥去重，保留贡献方、两端设备和申报带宽，报价留空。取得同一服务等级与合同期的正式报价后，若各段可独立采购，可把月租加一次性费用除以合同月数，得到每条链路的月均成本，再沿每件路径求和，最小化所选物品的总月均成本。共用端口、捆绑费和跨段折扣需要另行处理。没有正式报价时只可报告链路数量等明确标注的代理目标。

## 附件与复核

- epochs.csv 含各期下载地址、SHA-256、ETag 与规模。all_cases.csv 为逐期代表，frontier.csv 为跨期筛选的单期代表。shared 在每类下限大于 10 时只保留类别数改变的分界点。
- paths.csv 按方案、类别、物品列出设备和链路。rtt_checks.csv 从原始数组重新计算各物品，inf 表示按丢测算失败时 99% 分位无有限值。availability.csv 为指定严格方案所有组合的观测检查，max_depth_coverage.csv 为最长双选链的逐期覆盖。price_keys.csv 记录逐期价格键检查。
- selected.json 列明每个代表的路径与时间槽。stable 文件后缀 0 按跨期总槽优先，1 按全物品共同有效数优先。used 各行为期号、起始槽、终止槽，左闭右开，乘 10 得 UTC Unix 秒。
- [快照来源](https://github.com/malbeclabs/doublezero/tree/main/offchain/crates/contributor-rewards#fetching-snapshots-from-s3) · [设备与链路](https://docs.malbeclabs.com/contribute-provisioning/) · [遥测](https://github.com/malbeclabs/doublezero/blob/main/smartcontract/programs/doublezero-telemetry/README.md) · [零值处理](https://github.com/malbeclabs/doublezero/blob/main/controlplane/telemetry/internal/data/stats/aggregate.go#L72-L76)

Python 3.10 或更高版本，在 replicate 目录运行以下命令。仅依赖标准库，至少预留 22 GB，原始快照不随报告重复分发。最后一条命令加 --export 可另存对齐的微秒级路径数据，空单元格表示该槽未取得完整 RTT。

```text
python get7.py
python extract.py
python checks7.py
python all7.py
python wide7.py
python wan7.py
python stable7.py
python report7.py
python prices7.py
python topo7.py
python coverage7.py
python proof7.py
python rtt7.py
```
"""
(dest/'README.md').write_bytes(text.encode())
