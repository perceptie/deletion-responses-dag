#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <map>
#include <numeric>
#include <set>
#include <tuple>
#include <utility>
#include <vector>
#include <sys/resource.h>
using namespace std;
using P=pair<int,int>;
using H=vector<P>;
using State=pair<P,H>;
P prod(P x,P y){return {x.first*y.first,x.first*y.second+x.second*y.first};}
P add(P x,P y){return {x.first+y.first,x.second+y.second};}
P ray(P x){int g=gcd(x.first,x.second);return {x.first/g,x.second/g};}
H hull(H v){
    sort(v.begin(),v.end(),[](P a,P b){return a.first!=b.first?a.first<b.first:a.second>b.second;});
    H h;
    for(auto x:v){
        if(!h.empty() && h.back().first==x.first)continue;
        while(!h.empty()){
            auto b=h.back();
            long long dy=b.second-x.second,dx=x.first-b.first;
            if(h.size()==1){if(dy>dx)break;}
            else{
                auto a=h[h.size()-2];
                if(dy*(b.first-a.first)>(long long)(a.second-b.second)*dx)break;
            }
            h.pop_back();
        }
        h.push_back(x);
    }
    return h;
}
State merge_state(const State& l,const State& r,bool series){
    H w;
    if(series){
        for(auto a:l.second){
            w.push_back(prod(a,r.first));
            for(auto b:r.second)w.push_back(prod(a,b));
        }
        for(auto b:r.second)w.push_back(prod(l.first,b));
    }else{
        w=l.second; w.insert(w.end(),r.second.begin(),r.second.end());
    }
    return {series?prod(l.first,r.first):add(l.first,r.first),hull(w)};
}
template<class T,class Op,class Visit,class Finish>
void enumerate(int N, const vector<T>& base,Op op,Visit visit,Finish finish){
    array<set<T>,2> seen;
    vector<array<vector<T>,2>> layer(N+1);
    for(int b=3;b<=N;b++){
        auto put=[&](int flag,T x){
            if(seen[flag].insert(x).second)layer[b][flag].push_back(std::move(x));
        };
        if(b==3)for(auto x:base)put(1,x);
        for(bool series:{true,false}){
            for(int i=3;i<b;i++){
                int j=b+(series?1:2)-i;
                if(j<i||j>=b)continue;
                for(int f=0;f<2;f++)for(int g=0;g<2;g++){
                    if(!series&&f&&g)continue;
                    for(auto const& l:layer[i][f])for(auto const& r:layer[j][g]){
                        put(series?0:(f|g),op(l,r,series));
                    }
                }
            }
        }
        visit(b,layer[b],seen);
    }
    finish();
}
int main(int argc,char**argv){
    if(argc<3)return 1;
    int N=atoi(argv[2]);string mode=argv[1];
    auto start=chrono::steady_clock::now();
    auto seconds=[&](){return chrono::duration<double>(chrono::steady_clock::now()-start).count();};
    if(mode=="empty"){
        set<P> all;
        ofstream mincost("empty_minimum.tsv");
        mincost<<"budget\tflag\ta\tb\n";
        cout<<"B\tempty\tratio\tseconds\n";
        enumerate<P>(N,{{1,0},{0,1}},[](P x,P y,bool s){return s?prod(x,y):add(x,y);},
            [&](int b,const auto& layer,const auto&){
                for(int f=0;f<2;f++)for(auto x:layer[f]){
                    all.insert(x);mincost<<b<<"\t"<<f<<"\t"<<x.first<<"\t"<<x.second<<"\n";
                }
                cout<<b<<"\t"<<all.size()<<"\t"<<log2(all.size())/b<<"\t"<<seconds()<<endl;
            },[&](){mincost.flush();cout.flush();std::_Exit(0);});
    }else{
        set<P> aff,word,nonempty,emptyactive;
        array<set<P>,2> raw_single;
        ofstream single("single_piece_offsets.tsv");single<<"budget\tflag\ta\tb\n";
        ofstream rays("ray_minimum.tsv");rays<<"budget\tclass\ta\tb\n";
        ofstream modules("modules.tsv");modules<<"budget\tflag\ta\tb\tmax_slope\tmax_at_one\n";
        auto record=[&](set<P>& dest,P x,int b,string name){
            P k=ray(x);if(dest.insert(k).second)rays<<b<<"\t"<<name<<"\t"<<k.first<<"\t"<<k.second<<"\n";
        };
        cout<<"B\taff\tword\tempty_active\tnonempty_active\tstates_new\tseconds\n";
        enumerate<State>(N,{{{1,0},{}},{{0,1},{{1,0}}}},merge_state,
            [&](int b,const auto& layer,const auto&){
                for(int f=0;f<2;f++)for(auto const& s:layer[f]){
                    H v=s.second;v.push_back(s.first);v=hull(v);
                    if(v.size()==1 && v[0]==s.first && raw_single[f].insert(s.first).second)
                        single<<b<<"\t"<<f<<"\t"<<s.first.first<<"\t"<<s.first.second<<"\n";
                    if(b<=20){
                        int slope=0,atone=0;
                        for(auto x:s.second){slope=max(slope,x.first);atone=max(atone,x.first+x.second);}
                        modules<<b<<"\t"<<f<<"\t"<<s.first.first<<"\t"<<s.first.second<<"\t"<<slope<<"\t"<<atone<<"\n";
                    }
                    for(P x:v){
                        record(word,x,b,"word");if(v.size()==1)record(aff,x,b,"aff");
                        if(x==s.first)record(emptyactive,x,b,"empty_active");
                        if(find(s.second.begin(),s.second.end(),x)!=s.second.end())record(nonempty,x,b,"nonempty_active");
                    }
                }
                cout<<b<<"\t"<<aff.size()<<"\t"<<word.size()<<"\t"<<emptyactive.size()<<"\t"<<nonempty.size()<<"\t"<<layer[0].size()+layer[1].size()<<"\t"<<seconds()<<endl;
            },[&](){single.flush();modules.flush();rays.flush();cout.flush();std::_Exit(0);});
    }
}
