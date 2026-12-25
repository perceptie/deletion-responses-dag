#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <numeric>
#include <queue>
#include <set>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>
#include <sys/resource.h>
#include <boost/multiprecision/cpp_int.hpp>
using namespace std;
using I=boost::multiprecision::cpp_int;
using Line=pair<I,I>;
using H=vector<Line>;
using Clock=chrono::steady_clock;
struct Rat{I n,d;};
I decimal_integer(const string& digits) {
    if (digits.empty()) throw invalid_argument("missing digits");
    I result = 0;
    for (char c : digits) {
        if (c < '0' || c > '9') throw invalid_argument("expected decimal digits");
        result *= 10;
        result += c - '0';
    }
    return result;
}

I power_of_ten(I exponent) {
    I result = 1, base = 10;
    while (exponent > 0) {
        if ((exponent & 1) != 0) result *= base;
        exponent >>= 1;
        if (exponent != 0) base *= base;
    }
    return result;
}

Rat parse_tolerance(string token) {
    if (!token.empty() && token.front() == '+') token.erase(0, 1);
    I num, den = 1;
    auto slash = token.find('/');
    if (slash != string::npos) {
        num = decimal_integer(token.substr(0, slash));
        den = decimal_integer(token.substr(slash + 1));
        if (den == 0) throw invalid_argument("zero tolerance denominator");
    } else {
        auto e = token.find_first_of("eE");
        string mantissa = token.substr(0, e);
        I exponent = 0;
        if (e != string::npos) {
            string digits = token.substr(e + 1);
            bool negative = !digits.empty() && digits.front() == '-';
            if (negative || (!digits.empty() && digits.front() == '+')) digits.erase(0, 1);
            exponent = decimal_integer(digits);
            if (negative) exponent = -exponent;
        }
        auto dot = mantissa.find('.');
        if (dot != string::npos) {
            exponent -= mantissa.size() - dot - 1;
            mantissa.erase(dot, 1);
        }
        num = decimal_integer(mantissa);
        if (num == 0) return {0, 1};
        if (exponent < 0) den = power_of_ten(-exponent);
        else num *= power_of_ten(exponent);
    }
    I common = boost::multiprecision::gcd(num, den);
    return {num / common, den / common};
}

Rat cross(const Line&a,const Line&b){return {a.second-b.second,b.first-a.first};}
bool le(const Rat&a,const Rat&b){return a.n*b.d<=b.n*a.d;}
I value(const Line&l,const Rat&x){return l.first*x.n+l.second*x.d;}
H upper(H lines){
    if(lines.empty())return {};
    sort(lines.begin(),lines.end(),[](const Line&a,const Line&b){return a.first<b.first||(a.first==b.first&&a.second>b.second);});
    H h; vector<Rat> start;
    for(auto &l:lines){
        if(!h.empty()&&l.first==h.back().first)continue;
        Rat x{1,1};
        while(!h.empty()){
            x=cross(h.back(),l);
            if(!le(x,start.back())) break;
            h.pop_back();start.pop_back();
        }
        if(h.empty())x={1,1};
        start.push_back(std::move(x));h.emplace_back(std::move(l));
    }
    return h;
}
H thin(H h,const Rat& delta){
    if(h.size()<3)return h;
    I S=h.front().first+h.front().second,P=h.back().first,den=2*P*S;
    auto position=[&](size_t i){
        Rat x=i?cross(h[i-1],h[i]):Rat{1,1};
        I tau_n=(x.n-x.d)*P,tau_d=tau_n+x.d*S;
        I slope=h[i].first*S-(h[i].first+h[i].second)*P;
        return Rat{den*tau_n+slope*tau_d,den*tau_d};
    };
    H out;size_t first=0;auto base=position(0);
    for(size_t i=1;i<=h.size();++i){
        Rat r;bool cut=i==h.size();
        if(!cut){
            r=position(i);I diff=r.n*base.d-base.n*r.d, div=r.d*base.d;
            // Contacts and normalized slopes are monotone, so diff/div >= 0.
            // Equality belongs to the group; square the exact rational test.
            cut=diff*diff*delta.d>4*delta.n*div*div;
        }
        if(cut){
            out.push_back(h[first]);if(first+1<i)out.push_back(h[i-1]);
            first=i;if(i<h.size())base=std::move(r);
        }
    }
    return out;
}
struct Edge{int u,v,o;};
struct GapRow{int vertex;I a,b;};
struct DSU{
    vector<int> p;
    DSU(int n):p(n){iota(p.begin(),p.end(),0);}
    int root(int x){while(p[x]!=x){p[x]=p[p[x]];x=p[x];}return x;}
    bool join(int x,int y){x=root(x);y=root(y);if(x==y)return false;p[x]=y;return true;}
};
struct Graph{
    int n,m,kappa;vector<Edge> edges;
    vector<vector<int>> adj,inc,obsout;vector<char> left,right;
    vector<int> topo,topo_rank;
    explicit Graph(istream&f){
        if(!(f>>n>>m) || n<2 || m<0) throw invalid_argument("invalid graph header");
        adj.resize(n);inc.resize(n);obsout.resize(n);left.resize(n);right.resize(n);
        vector<int> indegree(n);
        left[0]=right[n-1]=1;DSU ds(n);int uncycle=0;
        for(int i=0;i<m;++i){int u,v,o;
            if(!(f>>u>>v>>o) || u<0 || u>=n || v<0 || v>=n || u==v || (o!=0 && o!=1))
                throw invalid_argument("invalid graph edge");
            edges.push_back({u,v,o});adj[u].push_back(i);++indegree[v];
            if(o){inc[v].push_back(i);obsout[u].push_back(i);left[v]=right[u]=1;}
            else if(!ds.join(u,v))++uncycle;
        }
        f >> ws;
        if(!f.eof()) throw invalid_argument("unexpected data after graph edges");
        for(int v=0;v<n;++v) if(indegree[v]==0) topo.push_back(v);
        topo_rank.resize(n);
        vector<char> reachable(n);
        reachable[0]=1;
        for(size_t i=0;i<topo.size();++i){
            int u=topo[i];topo_rank[u]=static_cast<int>(i);
            for(int id:adj[u]){
                int v=edges[id].v;
                if(reachable[u]) reachable[v]=1;
                if(--indegree[v]==0) topo.push_back(v);
            }
        }
        if(topo.size()!=static_cast<size_t>(n)) throw invalid_argument("graph contains a directed cycle");
        if(!reachable[n-1]) throw invalid_argument("graph has no source-to-sink path");
        kappa=m-n+1-uncycle;
    }
};
struct Tables{
    const Graph&g;vector<vector<GapRow>> rows,cols;bool unit=true;
    Tables(const Graph&g,bool only_exact=false):g(g),rows(g.n),cols(g.n){
        vector<I> a(g.n),b(g.n);vector<int> stamp(g.n,-1);
        for(int u:g.topo)if(g.left[u]){
            using Entry=pair<int,int>;
            priority_queue<Entry,vector<Entry>,greater<Entry>> todo;
            todo.emplace(g.topo_rank[u],u);stamp[u]=u;a[u]=1;b[u]=0;
            while(!todo.empty()){
                int v=todo.top().second;todo.pop();
                if(g.right[v]){
                    rows[u].push_back({v,a[v],b[v]});cols[v].push_back({u,a[v],b[v]});
                    if(a[v]>1)unit=false;
                }
                for(int id:g.adj[v]){
                    auto e=g.edges[id];
                    if(e.o&&(only_exact||!a[v]))continue;
                    if(stamp[e.v]!=u){a[e.v]=0;b[e.v]=0;stamp[e.v]=u;todo.emplace(g.topo_rank[e.v],e.v);}
                    if(e.o)b[e.v]+=a[v];else{a[e.v]+=a[v];if(!only_exact)b[e.v]+=b[v];}
                }
            }
        }
    }
};
struct Maxima{
    I A=1,Z=0,B=0;vector<int> wz,wb;
    Maxima(const Tables&t,bool onlyA=false,bool words=false){
        const auto &g=t.g;int n=g.n;
        vector<I> lp(n),rp(n),ls(n),rs(n),lb(n),rb(n);
        vector<int> ep(n,-1),gp(n,-1),es(n,-1),gs(n,-1),eb(n,-1),gb(n,-1);
        lp[0]=1;
        if(!words)ls[n-1]=1;
        for(int v:g.topo){
            for(int id:g.inc[v]){
                int u=g.edges[id].u;
                if(rp[u]>lp[v]){lp[v]=rp[u];ep[v]=id;}
                if(gb[u]>=0 && (eb[v]<0||rb[u]>lb[v])){lb[v]=rb[u];eb[v]=id;}
            }
            for(auto &s:t.cols[v])if(s.a){
                I a=lp[s.vertex]*s.a;
                if(a>rp[v]){rp[v]=std::move(a);gp[v]=s.vertex;}
                if(!onlyA&&t.unit && (s.vertex==0 || eb[s.vertex]>=0)){
                    I b=lb[s.vertex]+s.b;if(gb[v]<0||b>rb[v]){rb[v]=std::move(b);gb[v]=s.vertex;}
                }
            }
        }
        A=rp[n-1];if(onlyA)return;B=rb[n-1];
        for(int idx=n-1;idx>=0;--idx){
            int u=g.topo[idx];
            for(int id:g.obsout[u]){int v=g.edges[id].v;if(ls[v]>rs[u]){rs[u]=ls[v];es[u]=id;}}
            if(u==n-1)rs[u]=1;
            for(auto&s:t.rows[u])if(s.a){I a=s.a*rs[s.vertex];if(a>ls[u]){ls[u]=std::move(a);gs[u]=s.vertex;}}
        }
        int zu=-1,zv=-1;
        for(int u:g.topo)for(auto&s:t.rows[u])if(!s.a){I b=lp[u]*s.b*rs[s.vertex];if(b>Z){Z=std::move(b);zu=u;zv=s.vertex;}}
        if(words){
            if(zu>=0){
                while(zu!=0){int id=ep[zu];wz.push_back(id);zu=gp[g.edges[id].u];}
                reverse(wz.begin(),wz.end());
                while(zv!=n-1){int id=es[zv];wz.push_back(id);zv=gs[g.edges[id].v];}
            }
            if(t.unit){
                int v=n-1;while(gb[v]!=0){int id=eb[gb[v]];wb.push_back(id);v=g.edges[id].u;}
                reverse(wb.begin(),wb.end());
            }
        }
    }
};
struct Result{H h; size_t peak=0; string status="ok";I A=0;int k=0;};
H prune(H h,const string&m,const Rat& delta){
    if(m=="NoPrune"){sort(h.begin(),h.end());h.erase(unique(h.begin(),h.end()),h.end());return h;}
    if(m=="Pareto"){
        sort(h.rbegin(),h.rend());H out;I q=-1;
        for(auto &p:h)if(p.second>q){q=p.second;out.push_back(std::move(p));}
        return out;
    }
    h=upper(std::move(h));
    if (delta.n != 0) return thin(std::move(h),delta);
    return h;
}
Result env(const Graph&g,const string&m,const Rat& eps){
    bool cycle=m=="CycleBound";Tables t(g,cycle);Maxima max(t,cycle);
    Result out;out.A=max.A;out.k=g.kappa;
    if(cycle){out.h={{max.A,max.A*g.kappa}};return out;}
    if(m=="GapDAG"){
        if(max.A!=1){out.status="inapplicable";return out;}
        out.h=upper({{0,max.Z},{1,max.B}});return out;
    }
    vector<H>L(g.n),R(g.n);L[0]={{1,0}};out.peak=1;
    // For t=min(eps,1), log(1+eps) >= log(1+t) >= t/2.
    // Zero is the historical sentinel for methods without FPTAS thinning.
    Rat delta = (m=="FPTAS") ? Rat{min(eps.n,eps.d),I(4)*g.n*eps.d} : Rat{0,1};
    for(int v:g.topo){
        if(v!=0 && !g.inc[v].empty()){
            H cand;for(int id:g.inc[v])for(auto&p:R[g.edges[id].u])cand.push_back(p);
            L[v]=prune(std::move(cand),m,delta);out.peak=std::max(out.peak,L[v].size());
        }
        if(g.right[v]){
            H cand;for(auto&s:t.cols[v])if(s.a)for(auto&p:L[s.vertex])
                cand.emplace_back(p.first*s.a,p.second*s.a+p.first*s.b);
            R[v]=prune(std::move(cand),m,delta);out.peak=std::max(out.peak,R[v].size());
        }
    }
    auto h=std::move(R[g.n-1]);h.emplace_back(0,max.Z);out.h=upper(std::move(h));return out;
}
void visit(const Graph&g,int u,vector<int>&w,map<vector<int>,Line>&counts){
    if(u==g.n-1){
        ++counts[w].first;
        for(size_t i=0;i<w.size();++i){int x=w[i];w.erase(w.begin()+i);++counts[w].second;w.insert(w.begin()+i,x);}
        return;
    }
    for(int id:g.adj[u]){auto e=g.edges[id];if(e.o)w.push_back(id);visit(g,e.v,w,counts);if(e.o)w.pop_back();}
}
Result brute(const Graph&g){
    map<vector<int>,Line>counts;vector<int>w;visit(g,0,w,counts);H lines;
    for(auto const&it:counts)lines.push_back(it.second);
    Result r;r.h=upper(std::move(lines));r.A=r.h.back().first;r.k=g.kappa;return r;
}
Rat worst(const H&h,const H&k){
    Rat ans{h.back().first,k.back().first};size_t i=0,j=0;Rat x{1,1};
    while(true){
        Rat q{value(h[i],x),value(k[j],x)};if(le(ans,q))ans=std::move(q);
        if(i+1==h.size()&&j+1==k.size())break;
        bool ha=i+1<h.size(),ka=j+1<k.size();Rat hx,kx;
        if(ha) hx=cross(h[i],h[i+1]);
        if(ka) kx=cross(k[j],k[j+1]);
        if(ha&&(!ka||le(hx,kx))) {++i;x=hx;if(ka&&le(kx,hx))++j;}
        else {++j;x=kx;}
    }
    I a=ans.n,b=ans.d;while(b!=0){I c=a%b;a=b;b=std::move(c);}if(a!=0){ans.n/=a;ans.d/=a;}return ans;
}
I eval(const H&h,const Rat&x){I best=0;for(auto &l:h){I a=value(l,x);if(a>best)best=std::move(a);}return best;}
double quotient(const I&a,const I&b){
    if(!a)return 0;
    unsigned bits=boost::multiprecision::msb(a),other=boost::multiprecision::msb(b);
    int u=std::max(0,int(bits)-52),v=std::max(0,int(other)-52);
    return ldexp((a>>u).convert_to<double>()/(b>>v).convert_to<double>(),u-v);
}
void save(const string&path,const H&h){ofstream f(path);for(auto&l:h)f<<l.first<<' '<<l.second<<'\n';}
H readh(const string&path){ifstream f(path);H h;I p,q;while(f>>p>>q)h.emplace_back(p,q);return h;}
#ifndef CORE_ONLY
int main(int argc,char**argv){
    if(argc<2)return 2;
    if(string(argv[1])=="compare"){
        if(argc!=4)return 2;
        auto a=readh(argv[2]),b=readh(argv[3]);if(a.empty()||b.empty())return 3;
        auto r=worst(a,b),reverse_ratio=worst(b,a);cout.precision(17);cout<<quotient(r.n,r.d)<<" "<<r.n<<"/"<<r.d<<" "<<(reverse_ratio.n<=reverse_ratio.d)<<"\n";return 0;
    }
    if(argc!=5)return 2;
    try{
        string method=argv[2];
        const set<string> modes={"BruteForce","CycleBound","GapDAG","NoPrune","Pareto","Exact","FPTAS"};
        if(!modes.count(method)) throw invalid_argument("unknown method: "+method);
        Rat eps;
        try { eps=parse_tolerance(argv[3]); }
        catch(const invalid_argument& e){throw invalid_argument(string("invalid tolerance: ")+e.what());}
        if(method=="FPTAS" && eps.n<=0) throw invalid_argument("invalid tolerance: FPTAS tolerance must be positive");
        if(method!="FPTAS" && eps.n!=0) throw invalid_argument("tolerance must be 0 except for FPTAS");
        ifstream in(argv[1]);Graph g(in);auto begin=Clock::now();
        Result r=method=="BruteForce"?brute(g):env(g,method,eps);
        double ms=chrono::duration<double,milli>(Clock::now()-begin).count();rusage usage{};getrusage(RUSAGE_SELF,&usage);
        cout.precision(12);cout<<r.status<<" "<<ms<<" "<<usage.ru_maxrss<<" "<<r.peak<<" "<<r.h.size()<<" ";
        if(!r.h.empty()){
            cout<<(boost::multiprecision::msb(r.A)+1);
            for(Rat x:vector<Rat>{{101,100},{2,1},{10,1}})
                cout<<" "<<quotient(r.A*(x.n+g.kappa*x.d),eval(r.h,x));
        }else cout<<"0 0 0 0";
        cout<<endl;
        if(r.status=="ok")save(argv[4],r.h);
    }catch(const invalid_argument& e){cerr<<e.what()<<'\n';return 2;}
    catch(const bad_alloc&){cout<<"memory_limit"<<endl;return 4;}
    return 0;
}
#endif
