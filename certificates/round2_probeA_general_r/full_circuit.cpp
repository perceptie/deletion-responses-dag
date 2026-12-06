// Exhaustive search on binary addition circuits after suppressing unary vertices.
// Every arc is a private chain with 0..3 marked edges. The source is gate 0.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <vector>
using namespace std;
using Mask = uint32_t;
struct Gate { int a=0,b=0; };
struct State { array<int,4> p{}; Mask silent=0; };
struct Search {
    int n,best;
    array<Gate,14> g{};
    array<int,14> paths{}, consumers{};
    array<State,14> val{};
    array<array<int,2>,14> choices{}, winner_weights{};
    array<Gate,14> winner{};
    long long topologies=0,weighted_nodes=0,leaves=0;
    Search(int n,int best):n(n),best(best){paths[0]=1;val[0]={{1,0,0,0},1};}
    // Future coefficients: allow each unknown shift to select an independent
    // prefix maximum for each target coefficient. Empty paths must be unique.
    bool promising(int fixed){
        array<array<int,4>,14> upper{};
        for(int i=0;i<=fixed;i++)upper[i]=val[i].p;
        for(int i=fixed+1;i<=n;i++){
            int x=0,y=0;
            for(int k=0;k<=3;k++){
                x=max(x,upper[g[i].a][k]);y=max(y,upper[g[i].b][k]);
                upper[i][k]=k?x+y:min(1,x+y);
            }
        }
        return upper[n][0] && upper[n][3]>best;
    }
    void weights(int i){
        ++weighted_nodes;
        if(!promising(i-1))return;
        auto [a,b]=g[i];
        for(int x=0;x<=3;x++)for(int y=(a==b?x:0);y<=3;y++){
            if(!x&&!y&&(val[a].silent&val[b].silent))continue;
            auto &v=val[i]; v.silent=(1u<<i)|(!x?val[a].silent:0)|(!y?val[b].silent:0);
            for(int k=0;k<=3;k++)v.p[k]=(x<=k?val[a].p[k-x]:0)+(y<=k?val[b].p[k-y]:0);
            choices[i]={x,y};
            if(i==n){
                ++leaves;
                if(v.p[0]==1&&v.p[3]>best){
                    best=v.p[3];winner=g;winner_weights=choices;
                }
            }else weights(i+1);
        }
    }
    void wiring(int i,int min_b,int min_a){
        if(i>n){
            if(paths[n]<=best)return;
            for(int j=1;j<n;j++)if(!consumers[j])return;
            ++topologies;weights(1);return;
        }
        for(int b=min_b;b<i;b++)for(int a=(b==min_b?min_a:0);a<=b;a++){
            g[i]={a,b};paths[i]=paths[a]+paths[b];
            int p=*max_element(paths.begin(),paths.begin()+i+1);
            if((p<<(n-i))<=best)continue;
            ++consumers[a];++consumers[b];wiring(i+1,b,a);--consumers[a];--consumers[b];
        }
    }
};
int main(int argc,char**argv){
    if(argc!=3)return 2;
    int n=atoi(argv[1]), incumbent=atoi(argv[2]);
    if(n<1||n>12||incumbent<0)return 2;
    Search search(n,incumbent);search.wiring(1,0,0);
    cout<<"{\"b\":"<<n<<",\"initial_physical_lower\":"<<incumbent<<",\"max\":"<<search.best
        <<",\"eligible_wirings\":"<<search.topologies<<",\"weighted_nodes\":"<<search.weighted_nodes
        <<",\"weight_leaves\":"<<search.leaves<<",\"improving_witness\":[";
    for(int i=1;search.best>incumbent&&i<=n;i++){
        if(i>1)cout<<',';
        cout<<'['<<search.winner[i].a<<','<<search.winner[i].b<<','<<search.winner_weights[i][0]<<','<<search.winner_weights[i][1]<<']';
    }
    cout<<"]}\n";
}
