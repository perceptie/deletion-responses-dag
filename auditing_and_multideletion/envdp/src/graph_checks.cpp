#include <boost/graph/adjacency_list.hpp>
#include <boost/graph/boyer_myrvold_planar_test.hpp>
#include <iostream>
#include <queue>
#include <set>
#include <tuple>
#include <vector>
#include <unordered_set>
using namespace std;
using Undirected = boost::adjacency_list<boost::vecS,boost::vecS,boost::undirectedS>;

int main(){
    ios::sync_with_stdio(false);
    int n,m,mode;
    while(cin>>n>>m>>mode){
        vector<unordered_set<int>> a(n);
        Undirected g(n);
        for(int i=0;i<m;i++){
            int u,v; cin>>u>>v;
            a[u].insert(v); a[v].insert(u); add_edge(u,v,g);
        }
        bool planar=boost::boyer_myrvold_planarity_test(g);
        cout<<planar;
        if(!mode){cout<<"\n"; continue;}
        a[0].insert(1); a[1].insert(0);
        // Pin the poles so block orders glue over {0,1}.
        vector<long long> score(n);
        using Key=tuple<long long,int,int>;
        priority_queue<Key,vector<Key>,greater<Key>> heap;
        for(int u=2;u<n;u++){
            long long d=a[u].size(), twice=0;
            for(int v:a[u]){
                auto const &small=a[v].size()<a[u].size()?a[v]:a[u];
                auto const &large=a[v].size()<a[u].size()?a[u]:a[v];
                for(int w:small) twice+=large.count(w);
            }
            score[u]=(d*(d-1)-twice)/2;
            heap.emplace(score[u],d,u);
        }
        vector<char> alive(n,1);
        int width=1;
        while(!heap.empty()){
            auto [old,deg,v]=heap.top(); heap.pop();
            if(!alive[v] || old!=score[v] || deg!=int(a[v].size()))continue;
            cout<<' '<<v; width=max(width,deg);
            vector<int> nb(a[v].begin(),a[v].end());
            set<int> dirty;
            for(int i=0;i<deg;i++) for(int j=0;j<i;j++){
                int x=nb[i],y=nb[j];
                if(a[x].count(y))continue;
                int common=0;
                auto const &small=a[x].size()<a[y].size()?a[x]:a[y];
                auto const &large=a[x].size()<a[y].size()?a[y]:a[x];
                for(int w:small) if(large.count(w)){
                    common++; score[w]--; dirty.insert(w);
                }
                score[x]+=int(a[x].size())-common;
                score[y]+=int(a[y].size())-common;
                a[x].insert(y);a[y].insert(x);dirty.insert(x);dirty.insert(y);
            }
            for(int u:nb){
                score[u]-=int(a[u].size())-deg;
                a[u].erase(v);dirty.insert(u);
            }
            alive[v]=0;
            for(int u:dirty)if(alive[u] && u>=2)heap.emplace(score[u],a[u].size(),u);
        }
        cout<<" 0 1 "<<width<<"\n";
    }
}
