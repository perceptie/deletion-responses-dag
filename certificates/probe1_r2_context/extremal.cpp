// Enumerate legal forward topologies by their edge sets, then all monitoring masks.
// Each distinct word is an edge bitset, since all observed labels are globally unique.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <fstream>
#include <functional>
#include <iostream>
#include <map>
#include <random>
#include <set>
#include <string>
#include <tuple>
#include <vector>
using namespace std;
using Edge=pair<int,int>;
using Key=tuple<int,int,int>;
const array<string,4> names={"zero","full","zero_full_a1_zero","zero_all_a1_zero"};
const set<int> targets={2,3,4,6,9};
struct Hist {int best=-1; long long count=0;};
struct Cloud{int a=0,b=0,c=0;};
map<Key,Hist> front;
map<pair<int,int>,int> minE,minS;
map<pair<int,int>,long long> equality;
map<string,long long> volume;
vector<Cloud> cloud;
ofstream records,samples;
vector<int> touched;
vector<int> paths(int n,const vector<Edge>& es){
    vector<vector<int>> p(n);p[0]={0};
    for(int i=0;i<(int)es.size();++i){auto [u,v]=es[i];
        for(auto x:p[u])p[v].push_back(x|(1<<i));}
    return p.back();
}
void emit(ostream& out,int n,const vector<Edge>& es,int mask,int h,int kind,int witness){
    out<<"{\"sector\":\""<<names[kind]<<"\",\"H\":"<<h<<",\"V\":"<<n<<",\"E\":"<<es.size()<<",\"witness_mask\":"<<witness<<",\"edges\":[";
    for(int i=0;i<(int)es.size();++i){if(i)out<<',';out<<'['<<es[i].first<<','<<es[i].second<<','<<((mask>>i)&1)<<']';}
    out<<"]}\n";
}
void evaluate(int n,const vector<Edge>& es,const vector<int>& pp,int mask,bool second){
    bool unit=true;
    auto cell=[](int x)->Cloud&{auto &c=cloud[x];if(!(c.a||c.b||c.c))touched.push_back(x);return c;};
    for(int path:pp)if(++cell(path&mask).a>1){unit=false;break;}
    if(unit){
        for(int path:pp){int w=path&mask;
            for(int i=w;i;i&=i-1){int a=i&-i;++cell(w^a).b;
                for(int j=i&(i-1);j;j&=j-1)++cell(w^a^(j&-j)).c;}}
        array<int,4> h{},wit{};int maxfull=0,maxall=0;
        for(int x:touched){auto v=cloud[x];maxall=max(maxall,v.b);
            if(v.a)maxfull=max(maxfull,v.b);
            int k=v.a?1:(!v.b?0:-1);
            if(k>=0&&v.c>h[k]){h[k]=v.c;wit[k]=x;}}
        if(!maxfull){h[2]=h[0];wit[2]=wit[0];}
        if(!maxall){h[3]=h[0];wit[3]=wit[0];}
        int E=es.size();
        for(int k=0;k<4;++k){
            if((k==2&&maxfull)||(k==3&&maxall))continue;
            auto key=make_pair(k,h[k]);
            if(second){if(targets.count(h[k])&&minE.count(key)&&E==minE[key]){
                ++equality[key];emit(records,n,es,mask,h[k],k,wit[k]);}
                continue;}
            auto &f=front[{k,n,E}];if(h[k]>f.best)f={h[k],0};if(h[k]==f.best)++f.count;
            if(!minE.count(key)||E<minE[key])minE[key]=E;
            if(!minS.count(key)||E-n<minS[key]){minS[key]=E-n;emit(samples,n,es,mask,h[k],k,wit[k]);}
        }
        if(!second)++volume["unit_V"+to_string(n)];
    }
    for(int w:touched)cloud[w]={};
    touched.clear();
}
void enumerate(int n,int edgeLimit,bool second,int minEdges=0){
    vector<Edge> all,es;for(int i=0;i<n;i++)for(int j=i+1;j<n;j++)all.emplace_back(i,j);
    vector<int> din(n),dout(n);
    function<void(int)> rec=[&](int idx){
        if(idx==(int)all.size()){
            int E=es.size(),need=10000;if(E<minEdges)return;
            if(second){for(auto [key,budget]:minE)if(targets.count(key.second)&&budget==E)need=min(need,key.second);
                if(need==10000)return;}
            auto pp=paths(n,es);if(second&&(int)pp.size()<need)return;
            if(!second)volume["legal_V"+to_string(n)]+=1LL<<E;
            if(cloud.size()<(1u<<E))cloud.resize(1u<<E);
            for(int mask=0;mask<(1<<E);++mask)evaluate(n,es,pp,mask,second);
            return;
        }
        auto [u,v]=all[idx];
        if((dout[u]||v!=n-1)&&(din[v]||u!=v-1))rec(idx+1);
        if((int)es.size()==edgeLimit)return;
        ++din[v];++dout[u];es.push_back({u,v});rec(idx+1);es.pop_back();--din[v];--dout[u];
    };rec(0);
}
int main(){
    samples.open("extremal_witnesses.jsonl");
    for(int n=2;n<=6;n++)enumerate(n,n*(n-1)/2,false);
    // The 7-vertex targeted exhaustive stratum E<=10 and random monitored dense samples.
    enumerate(7,10,false);
    mt19937 rng(734289);for(int j=0;j<30000;++j){
        vector<Edge> es;int mask=0;
        for(int a=0;a<7;a++)for(int b=a+1;b<7;b++)if(b==a+1||rng()%100<42){
            if(rng()%100<65)mask|=1<<es.size();es.emplace_back(a,b);}
        if(es.size()<=11)continue;
        if(cloud.size()<(1u<<es.size()))cloud.resize(1u<<es.size());
        auto pp=paths(7,es);evaluate(7,es,pp,mask,false);++volume["random_V7_Egt11"];}
    // Explicit upper witnesses also set budgets for H=1..16. Two serial fans have p*q paths;
    // a separate two-marked branch realizes the residual, and one silent edge adds a full witness.
    for(int h=1;h<=16;h++)for(int affine=0;affine<=1;affine++){
        int p=int(sqrt(h)),q=h/p,r=h-p*q;
        vector<tuple<int,int,int>> ed;int next=1;
        auto fan=[&](int src,int k){vector<int> mid;for(int i=1;i<k;i++)mid.push_back(next++);
            int dst=next++;ed.emplace_back(src,dst,1);
            for(int x:mid){ed.emplace_back(src,x,1);ed.emplace_back(x,dst,0);}return dst;};
        int center=fan(0,p);int left=fan(center,q),right=-1;
        if(r){int alt=next++;ed.emplace_back(0,alt,1);right=fan(alt,r);}
        int sink=next++;ed.emplace_back(left,sink,0);if(r)ed.emplace_back(right,sink,0);
        if(affine)ed.emplace_back(0,sink,0);
        // Contract the artificial final silent connectors by merging the two branch endpoints.
        vector<Edge> es;int mask=0;
        for(auto [a,b,o]:ed){if((a==left||a==right)&&b==sink)continue;
            if(b==left||b==right)b=sink;
            if(o)mask|=1<<es.size();es.emplace_back(a,b);}
        set<int> used;for(auto [a,b]:es){used.insert(a);used.insert(b);}
        vector<int> ren(used.begin(),used.end());for(auto &[a,b]:es){
            a=lower_bound(ren.begin(),ren.end(),a)-ren.begin();b=lower_bound(ren.begin(),ren.end(),b)-ren.begin();}
        // These constructions have only an empty-word two-erasure contribution. No parallel edge collision.
        int k=affine?1:0,E=es.size(),n=ren.size();auto key=make_pair(k,h);
        if(!minE.count(key)||E<minE[key])minE[key]=E;
        if(!minS.count(key)||E-n<minS[key]){minS[key]=E-n;emit(samples,n,es,mask,h,k,0);}
        if(!affine){key={2,h};if(!minE.count(key)||E<minE[key])minE[key]=E;
            if(!minS.count(key)||E-n<minS[key]){minS[key]=E-n;emit(samples,n,es,mask,h,2,0);}}
    }
    records.open("extremal_equality.jsonl");
    // beta>=ceil(log2 H) since all surviving paths differ by cycle-space elements.
    // Search every as-yet uncovered cell up to its witness budget, improving it when necessary.
    int maxN=0;
    for(auto [key,e]:minE)if(targets.count(key.second))maxN=max(maxN,e+1-(int)ceil(log2(key.second)));
    for(int n=7;n<=maxN;n++){
        int cap=0;for(auto [key,e]:minE)if(targets.count(key.second)&&n<=e+1-(int)ceil(log2(key.second)))cap=max(cap,e);
        if(n>7||cap>10)enumerate(n,cap,false,n==7?11:0);
    }
    for(int n=2;n<=maxN;n++){
        int cap=0;for(auto [key,e]:minE)if(targets.count(key.second)&&n<=e+1-(int)ceil(log2(key.second)))cap=max(cap,e);
        if(cap)enumerate(n,cap,true);}
    ofstream f("extremal.json");f<<"{\"frontier\":[";bool first=true;
    for(auto [key,v]:front){auto[k,n,e]=key;if(!first)f<<',';first=false;f<<"[\""<<names[k]<<"\","<<n<<','<<e<<','<<v.best<<','<<v.count<<']';}
    f<<"],\"minimum\":[";first=true;for(auto [key,e]:minE){if(!first)f<<',';first=false;f<<"[\""<<names[key.first]<<"\","<<key.second<<','<<e<<','<<minS[key]<<','<<equality[key]<<']';}
    f<<"],\"volume\":{";first=true;for(auto [k,v]:volume){if(!first)f<<',';first=false;f<<'"'<<k<<"\":"<<v;}f<<"}}\n";
}
