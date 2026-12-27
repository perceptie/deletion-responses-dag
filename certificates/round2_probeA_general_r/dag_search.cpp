// Literal independent path/deletion enumeration; every edge bit is a distinct label.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <map>
#include <random>
#include <set>
#include <string>
#include <vector>
using namespace std;
using E=pair<int,int>;
using P=uint32_t;
struct Sample{int n=0,score=-1;vector<E> edges;P marked=0,word=0;};
struct Band{long long attempted=0,unit=0;array<Sample,2> best;};
map<pair<string,int>,Band> bands;
vector<array<int,4>> small(1<<16);
map<P,array<int,4>> large;
vector<P> touched;
array<int,2> eval(string group,int n,const vector<E>&edges,P marked){
    vector<vector<pair<int,P>>> adj(n);
    for(size_t i=0;i<edges.size();i++)adj[edges[i].first].push_back({edges[i].second,marked&(1u<<i)});
    vector<vector<P>> paths(n);paths[0]={0};
    for(int u=0;u<n;u++)for(auto[v,bit]:adj[u])for(P w:paths[u])paths[v].push_back(w|bit);
    auto&band=bands[{group,int(edges.size())-n+1}];++band.attempted;
    bool use_small=edges.size()<=16;
    auto cell=[&](P x)->array<int,4>&{
        auto &a=use_small?small[x]:large[x];
        if(a==array<int,4>{})touched.push_back(x);
        return a;
    };
    bool unit=true;
    for(P w:paths.back())if(++cell(w)[0]>1){unit=false;break;}
    array<int,2> score={-1,-1};array<P,2>witness{};
    if(unit){
        ++band.unit;score={0,0};
        for(P w:paths.back())for(P i=w;i;i&=i-1){
            P x=w^(i&-i);++cell(x)[1];
            for(P j=i&(i-1);j;j&=j-1){
                P y=x^(j&-j);++cell(y)[2];
                for(P k=j&(j-1);k;k&=k-1)++cell(y^(k&-k))[3];
            }
        }
        for(P w:touched){auto&a=use_small?small[w]:large[w];
            int kind=a[0]?1:((!a[1]&&!a[2])?0:-1);
            if(kind>=0&&score[kind]<a[3]){score[kind]=a[3];witness[kind]=w;}
        }
        for(int k=0;k<2;k++)if(score[k]>band.best[k].score)
            band.best[k]={n,score[k],edges,marked,witness[k]};
    }
    if(use_small)for(auto w:touched)small[w]={};else large.clear();
    touched.clear();return score;
}
bool legal(int n,const vector<E>&edges){
    vector<int> in(n),out(n);
    for(auto[u,v]:edges){in[v]++;out[u]++;}
    return all_of(in.begin()+1,in.end(),[](int k){return k>0;})&&all_of(out.begin(),out.end()-1,[](int k){return k>0;});
}
void exhaustive(int n,int cap){
    vector<E> all;
    for(int u=0;u<n;u++)for(int v=u+1;v<n;v++)all.push_back({u,v});
    for(P top=0;top<(1u<<all.size());top++){
        if(__builtin_popcount(top)>cap)continue;
        vector<E>edges;
        for(size_t i=0;i<all.size();i++)if(top&(1u<<i))edges.push_back(all[i]);
        if(!legal(n,edges))continue;
        for(P mask=0;mask<(1u<<edges.size());mask++)eval("exhaustive_V"+to_string(n),n,edges,mask);
    }
}
void evolve(){
    mt19937 rng(356023);
    for(int n:{7,8})for(int b=1;b<=8;b++)for(int sector:{0,1})for(int restart=0;restart<12;restart++){
        vector<E> edges,extra;
        for(int i=0;i<n;i++)for(int j=i+1;j<n;j++)(j==i+1?edges:extra).push_back({i,j});
        shuffle(extra.begin(),extra.end(),rng);
        edges.insert(edges.end(),extra.begin(),extra.begin()+b);
        P mask=(1u<<edges.size())-1;
        auto old=eval("structured_V"+to_string(n),n,edges,mask);
        for(int iter=0;iter<120;iter++){
            auto e=edges;P m=mask;
            if(rng()%3==0){
                int k=rng()%e.size();int u=rng()%(n-1),v=u+1+rng()%(n-u-1);
                if(find(e.begin(),e.end(),E{u,v})!=e.end())continue;
                e[k]={u,v};if(!legal(n,e))continue;
            }else m^=1u<<(rng()%e.size());
            auto score=eval("evolution_V"+to_string(n),n,e,m);
            if(score[sector]>=old[sector]||rng()%30==0){old=score;mask=m;edges=e;}
        }
    }
}
int main(){
    for(int n=2;n<=6;n++)exhaustive(n,n==6?11:n*(n-1)/2);
    evolve();cout<<"[\n";bool first=true;
    for(auto&[key,band]:bands){
        if(!first)cout<<",\n";first=false;
        cout<<"{\"stratum\":\""<<key.first<<"\",\"b\":"<<key.second<<",\"legal\":"<<band.attempted<<",\"unit\":"<<band.unit<<",\"zero_full\":[";
        for(int k=0;k<2;k++){
            auto&s=band.best[k];if(k)cout<<',';
            cout<<"{\"score\":"<<s.score<<",\"V\":"<<s.n<<",\"word_mask\":"<<s.word<<",\"edges\":[";
            for(size_t j=0;j<s.edges.size();j++){if(j)cout<<',';cout<<'['<<s.edges[j].first<<','<<s.edges[j].second<<','<<((s.marked>>j)&1u)<<']';}
            cout<<"]}";
        }
        cout<<"]}";
    }
    cout<<"\n]\n";
}
