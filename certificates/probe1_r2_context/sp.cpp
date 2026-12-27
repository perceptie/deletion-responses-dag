// C++17 single-threaded exact one-deletion algebra, with independent SP and gap evaluators.
#include <algorithm>
#include <chrono>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <sys/resource.h>
#include <boost/multiprecision/cpp_int.hpp>
using namespace std;
using I=boost::multiprecision::cpp_int;
struct P{I a=0,b=0;};
using Hull=vector<P>;
bool exists(const P&p){return p.a!=0||p.b!=0;}
P mul(const P&p,const P&q){return {p.a*q.a,p.a*q.b+p.b*q.a};}
P add(const P&p,const P&q){return {p.a+q.a,p.b+q.b};}
void push(Hull& h,P p){if(exists(p))h.push_back(move(p));}
Hull hull(Hull v){
    sort(v.begin(),v.end(),[](const P&p,const P&q){return p.a==q.a?p.b>q.b:p.a>q.a;});
    Hull h;
    for(auto &p:v){
        if(!h.empty()&&(p.a==h.back().a||p.a+p.b<=h.back().a+h.back().b))continue;
        while(h.size()>=2){auto&a=h[h.size()-2];auto&b=h.back();
            if((a.a-b.a)*(p.b-b.b)<(b.b-a.b)*(b.a-p.a))break;
            h.pop_back();}
        h.push_back(move(p));
    }return h;
}
struct Summary{P eps;Hull active;};
struct Op{char kind;int l,r;};
struct Edge{int u,v,o;};
struct Result{Hull h;size_t peak=0,gaps=0;};
Result sp(const vector<Op>& ops){
    vector<Summary> dp(ops.size());Result result;
    for(size_t i=0;i<ops.size();i++){
        auto [k,l,r]=ops[i];auto &s=dp[i];
        if(k=='0'){s.eps={1,0};continue;}
        if(k=='1'){s.eps={0,1};s.active={{1,0}};continue;}
        auto &a=dp[l];auto &b=dp[r];Hull h;
        if(k=='P'){s.eps=add(a.eps,b.eps);h=move(a.active);
            h.insert(h.end(),make_move_iterator(b.active.begin()),make_move_iterator(b.active.end()));}
        else{
            s.eps=mul(a.eps,b.eps);
            for(auto &p:a.active){if(exists(b.eps))push(h,mul(p,b.eps));
                for(auto&q:b.active)push(h,mul(p,q));}
            if(exists(a.eps))for(auto&q:b.active)push(h,mul(a.eps,q));
        }
        s.active=hull(move(h));result.peak=max(result.peak,s.active.size());a=Summary{};b=Summary{};
    }
    auto &s=dp.back();push(s.active,s.eps);result.h=hull(move(s.active));return result;
}
Result gap(int n,const vector<Edge>& edges){
    vector<vector<pair<int,int>>> adj(n);vector<vector<int>> inc(n);
    vector<bool> left(n),right(n);left[0]=right[n-1]=true;
    for(auto [u,v,o]:edges){adj[u].push_back({v,o});if(o){left[v]=right[u]=true;inc[v].push_back(u);}}
    struct Entry{int src;P g;};vector<vector<Entry>> cols(n);
    Result res;
    for(int u=0;u<n;++u)if(left[u]){
        vector<P> d(n);d[u]={1,0};
        for(int v=u;v<n;++v)if(exists(d[v])){
            if(right[v]){cols[v].push_back({u,d[v]});++res.gaps;}
            for(auto [w,o]:adj[v])if(o)d[w].b+=d[v].a;
                else{d[w].a+=d[v].a;d[w].b+=d[v].b;}
        }}
    vector<Hull> L(n),R(n);L[0]={{1,0}};
    for(int v=0;v<n;v++){
        if(!inc[v].empty()){Hull h;for(int u:inc[v])h.insert(h.end(),R[u].begin(),R[u].end());
            L[v]=hull(move(h));res.peak=max(res.peak,L[v].size());}
        if(right[v]){Hull h;for(auto &e:cols[v])for(auto&p:L[e.src])push(h,mul(p,e.g));
            R[v]=hull(move(h));res.peak=max(res.peak,R[v].size());}
    }
    res.h=move(R.back());return res;
}
int main(int argc,char**argv){
    if(argc!=3)return 2;
    int n,m,k; if(!(cin>>n>>m>>k))return 3;
    vector<Edge> edges(m);vector<Op> ops(k);
    for(auto&e:edges)cin>>e.u>>e.v>>e.o;
    for(auto&o:ops)cin>>o.kind>>o.l>>o.r;
    auto begin=chrono::steady_clock::now();
    Result r=string(argv[1])=="SP"?sp(ops):gap(n,edges);
    auto end=chrono::steady_clock::now();struct rusage usage;getrusage(RUSAGE_SELF,&usage);
    long rss=usage.ru_maxrss;{ifstream status("/proc/self/status");string token;while(status>>token){if(token=="VmHWM:"){status>>rss;break;}string line;getline(status,line);}}
    cout<<chrono::duration<double>(end-begin).count()<<' '<<rss<<' '<<r.peak<<' '<<r.gaps<<' '<<r.h.size()<<'\n';
    ofstream f(argv[2]);for(auto&p:r.h)f<<p.a<<' '<<p.b<<'\n';
}

