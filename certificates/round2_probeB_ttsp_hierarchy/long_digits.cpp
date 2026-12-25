#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <vector>
using namespace std;
struct Tap{int stage,phase,d,weight;};
struct Stats{int maxcost;uint64_t total,weighted;vector<uint64_t> use;vector<int> hist;vector<vector<int>> examples;};
Stats run(int n,const vector<Tap>& taps,bool rev){
    int m=taps.size(),words=(n+63)/64;
    vector<uint8_t> cost(n,99),next(n);cost[0]=0;
    vector<vector<uint64_t>> changed(m,vector<uint64_t>(words));
    for(int j=0;j<m;j++){
        int i=rev?m-1-j:j;
        int pred=(n-taps[i].weight%n)%n;
        for(int k=0;k<n;k++){
            int v=cost[pred]+1;next[k]=cost[k];
            if(v<cost[k]){next[k]=v;changed[j][k>>6]|=uint64_t(1)<<(k&63);}
            if(++pred==n)pred=0;
        }
        next.swap(cost);
    }
    int hi=*max_element(cost.begin(),cost.end());
    if(hi>=20)exit(2);
    Stats s{hi,0,0,vector<uint64_t>(m),vector<int>(hi+1),{}};
    vector<uint64_t> mass(n),older(n);
    for(int k=0;k<n;k++){
        uint64_t w=1;for(int a=0;a<hi;a++)w*=a<cost[k]?3:4;
        s.hist[cost[k]]++;s.total+=w;s.weighted+=w*cost[k];mass[k]=w;
    }
    for(int k:{0,1,n/2,n-1}){
        vector<int> positions;int rem=k;
        for(int j=m-1;j>=0;j--)if((changed[j][rem>>6]>>(rem&63))&1){
            int i=rev?m-1-j:j;positions.push_back(i);rem=(rem-taps[i].weight%n+n)%n;
        }
        if(rem!=0)exit(3);
        s.examples.push_back(positions);
    }
    for(int j=m-1;j>=0;j--){
        int i=rev?m-1-j:j,pred=(n-taps[i].weight%n)%n;
        fill(older.begin(),older.end(),0);
        for(int k=0;k<n;k++){
            if((changed[j][k>>6]>>(k&63))&1){
                s.use[i]+=mass[k];older[pred]+=mass[k];
            }else older[k]+=mass[k];
            if(++pred==n)pred=0;
        }
        older.swap(mass);
    }
    if(mass[0]!=s.total)exit(4);
    return s;
}
template<class T> void array_json(const vector<T>& v){
    cout<<"[";bool first=true;
    for(auto x:v){if(!first)cout<<",";first=false;cout<<x;}cout<<"]";
}
void nested_json(const vector<vector<int>>& seq){
    cout<<"[";bool f=true;for(auto v:seq){if(!f)cout<<",";f=false;array_json(v);}cout<<"]";
}
int main(int argc,char**argv){
    if(argc<3)return 1;
    int q=atoi(argv[1]),n=1;for(int j=0;j<q;j++)n*=5;
    vector<int>D;for(int i=2;i<argc;i++)D.push_back(atoi(argv[i]));
    vector<Tap> taps;
    for(int j=0,w=n/5;j<q;j++,w/=5)for(int f=0;f<3;f++)for(int d:D)
        taps.push_back({j,f,d,int((int64_t(w)*array<int,3>{5,3,2}[f]*d)%n)});
    auto a=run(n,taps,false),b=run(n,taps,true);
    if(a.hist!=b.hist)return 5;
    cout<<"{\"q\":"<<q<<",\"D\":";array_json(D);
    cout<<",\"hist\":";array_json(a.hist);
    cout<<",\"total\":"<<a.total<<",\"weighted\":"<<a.weighted<<",\"useA\":";array_json(a.use);
    cout<<",\"useB\":";array_json(b.use);cout<<",\"examplesA\":";nested_json(a.examples);
    cout<<",\"examplesB\":";nested_json(b.examples);cout<<"}\n";
}

