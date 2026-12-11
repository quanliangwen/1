#include <algorithm>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
using namespace std;
typedef uint64_t U64;typedef uint32_t U32;
const vector<string> HEADER={"timestamp","traceid","service","rpc_id","rpctype","um","uminstanceid","interface","dm","dminstanceid","rt"};
bool protocol(const string&s){return s=="rpc"||s=="http"||s=="mc"||s=="db"||s=="mq";}
// RFC-style quoted fields, including escaped quotes and multiline records.
bool record(istream&in,vector<string>&fields){
 string line;if(!getline(in,line))return false;fields.clear();string value;bool quoted=false;
 while(true){
  if(!line.empty()&&line.back()=='\r')line.pop_back();
  for(size_t i=0;i<line.size();++i){char ch=line[i];
   if(ch=='"'){
    if(quoted&&i+1<line.size()&&line[i+1]=='"'){value+='"';++i;}
    else if(quoted)quoted=false;
    else if(value.empty())quoted=true;
    else value+=ch;
   }else if(ch==','&&!quoted){fields.push_back(value);value.clear();}else value+=ch;
  }
  if(!quoted){fields.push_back(value);return true;}
  value+='\n';if(!getline(in,line))throw runtime_error("Unterminated CSV quotation");
 }
}
struct Intern{
 unordered_map<string,U32> lookup;vector<string> values;
 U32 id(const string&s){auto p=lookup.find(s);if(p!=lookup.end())return p->second;
  if(values.size()>=0xffffffffULL)throw runtime_error("Intern table overflow");
  U32 n=static_cast<U32>(values.size());values.push_back(s);lookup.emplace(s,n);return n;
 }
 U32 at(const string&s)const{auto p=lookup.find(s);if(p==lookup.end())throw runtime_error("Pass2 dictionary mismatch");return p->second;}
 void save(const string&p)const{ofstream f(p.c_str(),ios::binary);U32 n=values.size();f.write((const char*)&n,4);
  for(const auto&s:values){U32 len=s.size();f.write((const char*)&len,4);f.write(s.data(),len);}if(!f)throw runtime_error("ID table write failed");
 }
 void load(const string&p){ifstream f(p.c_str(),ios::binary);U32 n=0;f.read((char*)&n,4);values.reserve(n);lookup.reserve(n);
  for(U32 i=0;i<n;++i){U32 len=0;f.read((char*)&len,4);string s(len,'\0');if(len)f.read(&s[0],len);if(!f)throw runtime_error("Invalid ID table");id(s);}
 }
};
U64 key(U32 t,U32 r){return (U64(t)<<32)|r;}
void save_set(const string&p,const unordered_set<U64>&set){vector<U64>v(set.begin(),set.end());sort(v.begin(),v.end());ofstream f(p.c_str(),ios::binary);f.write((const char*)v.data(),v.size()*8);if(!f)throw runtime_error("Parent table write failed");}
unordered_set<U64> load_set(const string&p){ifstream f(p.c_str(),ios::binary);unordered_set<U64>s;U64 x;while(f.read((char*)&x,8))s.insert(x);return s;}
void stats(const string&p,const map<string,U64>&c){ofstream f(p.c_str());f<<"{";bool first=true;for(const auto&a:c){if(!first)f<<",";first=false;f<<"\""<<a.first<<"\":"<<a.second;}f<<"}\n";}
bool number(const string&s,double&v){char*end=nullptr;v=strtod(s.c_str(),&end);return end!=s.c_str()&&*end=='\0';}
struct Pod{U64 n=0,sum=0,sum2=0;};
#pragma pack(push,1)
struct Observation{uint16_t slot,rt;U32 timestamp;U64 source_row;U32 trace_index,rpc_index;};
#pragma pack(pop)
static_assert(sizeof(Observation)==24,"Unexpected record layout");
int main(int argc,char**argv){try{
#ifdef _WIN32
 _setmode(_fileno(stdin),_O_BINARY);
#endif
 ios::sync_with_stdio(false);cin.tie(nullptr);if(argc<5)throw runtime_error("usage: mode prefix shard [trainids mapping output]");
 string mode=argv[1],prefix=argv[2];int shard=atoi(argv[3]);int split_shard=atoi(argv[4]);vector<string>row;if(!record(cin,row)||row!=HEADER)throw runtime_error("CSV header mismatch");
 map<string,U64>c;c["shard_id"]=shard;Intern traces,rpcs;auto start=chrono::steady_clock::now();
 if(mode=="parents"){
  unordered_set<U64>parents,allkeys;allkeys.reserve(12000000);parents.reserve(3000000);traces.lookup.reserve(2000000);
  while(record(cin,row)){
   ++c["total_rows"];
   if(row.size()>=2)traces.id(row[1]);
   if(row.size()!=11){++c["invalid_width"];continue;}
   if(!protocol(row[4])){++c["invalid_rpctype"];continue;}
   U32 t=traces.at(row[1]),r=rpcs.id(row[3]);U64 k=key(t,r);
   if(!allkeys.insert(k).second)++c["duplicate_rpc_key_rows_before_leaf_and_value_filters"];
   size_t dot=row[3].rfind('.');if(dot!=string::npos)parents.insert(key(t,rpcs.id(row[3].substr(0,dot))));
   if(c["total_rows"]%2000000==0)cerr<<"PARENTS shard="<<shard<<" rows="<<c["total_rows"]<<endl;
  }
  c["unique_parent_keys"]=parents.size();c["unique_traceids_all_rows"]=traces.values.size();c["unique_rpc_keys_before_value_filters"]=allkeys.size();
  traces.save(prefix+".traceids.bin");rpcs.save(prefix+".rpcids.bin");save_set(prefix+".parents.bin",parents);
  c["elapsed_milliseconds"]=chrono::duration_cast<chrono::milliseconds>(chrono::steady_clock::now()-start).count();stats(prefix+".pass1.json",c);
 }else if(mode=="extract"||mode=="candidate"){
  if(argc!=8)throw runtime_error("extract needs trainids, mapping and output");
  traces.load(prefix+".traceids.bin");rpcs.load(prefix+".rpcids.bin");auto parents=load_set(prefix+".parents.bin");
  unordered_set<string>training_ids;if(string(argv[5])!="-"){ifstream f(argv[5],ios::binary);U32 n=0;f.read((char*)&n,4);training_ids.reserve(n);for(U32 i=0;i<n;++i){U32 len=0;f.read((char*)&len,4);string s(len,'\0');if(len)f.read(&s[0],len);if(!f)throw runtime_error("Invalid training trace table");training_ids.insert(s);}}
  unordered_map<string,uint16_t>mapping;if(string(argv[6])!="-"){
   ifstream f(argv[6]);string dm,pod;unsigned slot;while(f>>dm>>pod>>slot){assert(slot<65535);mapping.emplace(dm+"|"+pod,slot);}
  }
  ofstream output;if(string(argv[7])!="-")output.open(argv[7],ios::binary);
  Intern selected_pods;unordered_set<U64>seen;seen.reserve(5000000);unordered_map<string,Pod>pods;
  while(record(cin,row)){
   U64 rowid=++c["total_rows"];if(rowid>=0x100000000ULL)throw runtime_error("Source row overflow");
   if(row.size()!=11){++c["invalid_width"];continue;}if(!protocol(row[4])){++c["invalid_rpctype"];continue;}
   U32 ti=traces.at(row[1]),ri=rpcs.at(row[3]);U64 k=key(ti,ri);
   if(parents.count(k)){++c["nonleaf_dropped"];continue;}
   if(shard>=split_shard&&training_ids.count(row[1])){++c["cross_boundary_trace_dropped"];continue;}
   if(row[8].compare(0,3,"MS_")||row[9].compare(0,3,"MS_")){++c["invalid_dm_or_pod"];continue;}
   double rt,ts;if(!number(row[10],rt)||!number(row[0],ts)){++c["invalid_numeric"];continue;}
   if(!isfinite(rt)||!isfinite(ts)){++c["nonfinite"];continue;}
   if(rt<=0){++c[rt==0?"zero_rt":"negative_rt"];continue;}if(rt>60000){++c["above_60000ms"];continue;}
   if(rt!=floor(rt)){++c["noninteger_rt"];continue;}
   if(ts!=floor(ts)||(shard<split_shard?!(ts>=0&&ts<1260000):!(ts>=1260000&&ts<1800000))){++c["invalid_timestamp"];continue;}
   if(!seen.insert(k).second){++c["dup_valid_leaf_dropped"];continue;}
   ++c["leaf_valid_rows"];string pk=row[8]+"|"+row[9];Pod&a=pods[pk];++a.n;a.sum+=U64(rt);a.sum2+=U64(rt)*U64(rt);
   auto it=mapping.find(pk);if(it!=mapping.end()){
    Observation o={it->second,uint16_t(rt),U32(ts),(U64(shard)<<32)|rowid,ti,ri};output.write((const char*)&o,sizeof(o));if(mode=="candidate"){U32 pi=selected_pods.id(pk);output.write((const char*)&pi,4);}++c["selected_leaf_rows"];
   }
   if(c["total_rows"]%2000000==0)cerr<<"EXTRACT shard="<<shard<<" rows="<<c["total_rows"]<<endl;
  }
  if(mode=="candidate")selected_pods.save(prefix+".selected_podids.bin");
  if(output.is_open()){output.close();if(!output)throw runtime_error("Observation output write failed");}
  vector<string>names;for(const auto&a:pods)names.push_back(a.first);sort(names.begin(),names.end());ofstream pf((prefix+".pods.tsv").c_str());
  pf<<"dm\tpod\tcount\tsum_rt\tsum_rt2\n";for(const auto&n:names){const Pod&a=pods.at(n);size_t sep=n.find('|');pf<<n.substr(0,sep)<<'\t'<<n.substr(sep+1)<<'\t'<<a.n<<'\t'<<a.sum<<'\t'<<a.sum2<<'\n';}
  c["unique_parent_keys"]=parents.size();c["valid_leaf_unique_keys"]=seen.size();c["elapsed_milliseconds"]=chrono::duration_cast<chrono::milliseconds>(chrono::steady_clock::now()-start).count();stats(prefix+".pass2.json",c);
 }else throw runtime_error("Unknown mode");
 cout<<"SCANNER_DONE "<<mode<<" shard="<<shard<<" rows="<<c["total_rows"]<<endl;return 0;
}catch(const exception&e){cerr<<"ERROR: "<<e.what()<<endl;return 2;}}
