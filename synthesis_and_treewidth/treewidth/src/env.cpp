// Single-threaded EnvDP for cumulative support points. All geometric predicates are exact.
#include <algorithm>
#include <array>
#include <boost/multiprecision/cpp_int.hpp>
#include <chrono>
#include <cstdlib>
#include <iostream>
#include <iomanip>
#include <limits>
#include <map>
#include <set>
#include <string>
#include <vector>
using namespace std;
using I=boost::multiprecision::cpp_int;
using P=array<I,3>;
using Cloud=vector<P>;
size_t peak_kept=1,peak_candidates=1;
I dot(const P&a,const P&b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2];}
struct Corner{P ray,incoming;};
P cross_positive(const P&a,const P&b){
    P out={a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]};
    if(out[0]<0||out[1]<0||out[2]<0)for(auto&v:out)v=-v;
    return out;
}
bool wins_open(const P&p,const Cloud& opp){
    const P x={1,0,0},y={0,1,0},z={0,0,1};
    vector<Corner> poly={{x,y},{y,z},{z,x}};
    for(const auto&q:opp){
        if(q==p)continue;
        P diff={p[0]-q[0],p[1]-q[1],p[2]-q[2]};
        vector<I> signs;bool neg=false,pos=false;
        for(auto&v:poly){signs.push_back(dot(diff,v.ray));neg|=signs.back()<0;pos|=signs.back()>0;}
        if(!neg)continue;
        if(!pos)return false;
        vector<Corner> next;
        for(size_t j=0;j<poly.size();j++){
            size_t i=(j+poly.size()-1)%poly.size();
            if((signs[i]<0&&signs[j]>0)||(signs[i]>0&&signs[j]<0)){
                // The new ray is the intersection of two original planes.
                // Avoid multiplying two already-enlarged projective vertices.
                next.push_back({cross_positive(diff,poly[j].incoming),signs[i]<0?diff:poly[j].incoming});
            }
            if(signs[j]>=0)next.push_back({poly[j].ray,signs[j]==0&&signs[i]<0?diff:poly[j].incoming});
        }
        poly=move(next);
    }
    return true;
}
Cloud skyline(Cloud pts){
    sort(pts.begin(),pts.end(),greater<P>());
    vector<I> levels;
    for(auto&p:pts)levels.push_back(p[1]);
    sort(levels.begin(),levels.end(),greater<I>());
    levels.erase(unique(levels.begin(),levels.end()),levels.end());
    vector<I> tree(levels.size()+1,-1);Cloud result;
    for(auto&p:pts){
        size_t i=lower_bound(levels.begin(),levels.end(),p[1],greater<I>())-levels.begin()+1;
        bool keep=true;
        for(size_t j=i;j;j-=j&-j)if(tree[j]>=p[2]){keep=false;break;}
        if(!keep)continue;
        for(size_t j=i;j<tree.size();j+=j&-j)if(tree[j]<p[2])tree[j]=p[2];
        result.push_back(move(p));
    }
    return result;
}
Cloud hull(Cloud pts){
    if(pts.size()<2)return pts;
    pts=skyline(move(pts));
    if(pts.size()<3)return pts;
    vector<bool> exposed(pts.size(),false);
    for(auto [x,y]:{pair{0,1},pair{0,2},pair{1,2}}){
        vector<size_t> ids(pts.size()),chain;
        for(size_t i=0;i<ids.size();i++)ids[i]=i;
        sort(ids.begin(),ids.end(),[&](auto i,auto j){return tie(pts[i][x],pts[i][y])>tie(pts[j][x],pts[j][y]);});
        for(auto i:ids){
            auto&p=pts[i];
            if(!chain.empty()&&(pts[chain.back()][x]==p[x]||pts[chain.back()][y]>=p[y]))continue;
            while(chain.size()>=2){
                auto&a=pts[chain[chain.size()-2]];auto&b=pts[chain.back()];
                if((a[x]-b[x])*(p[y]-b[y])<(b[y]-a[y])*(b[x]-p[x]))break;
                chain.pop_back();
            }
            chain.push_back(i);
        }
        for(auto i:chain)exposed[i]=true;
    }
    // A point on the lowest x-plane that strictly wins must also strictly
    // win on the yz projection: removing positive x-weight can only help it.
    I low=pts.back()[0];
    for(size_t i=0;i<pts.size();i++)
        if(!exposed[i]&&pts[i][0]!=low)exposed[i]=wins_open(pts[i],pts);
    Cloud result;
    for(size_t i=0;i<pts.size();i++)if(exposed[i])result.push_back(move(pts[i]));
    return result;
}
template<class Bucket>
void bucketize(Cloud&pts,const Bucket&bins){
    array<P,3> maxp={pts[0],pts[0],pts[0]};map<array<Bucket,3>,P> cells;
    for(auto&p:pts)for(int i=0;i<3;i++)if(tie(p[i],p)>tie(maxp[i][i],maxp[i]))maxp[i]=p;
    for(auto&p:pts){
        array<Bucket,3> key{};
        for(int i=0;i<3;i++)if(maxp[i][i]!=0)key[i]=static_cast<Bucket>(p[i]*bins/maxp[i][i]);
        auto it=cells.find(key);if(it==cells.end()||it->second<p)cells[key]=p;
    }
    pts.clear();for(auto&[key,p]:cells)pts.push_back(move(p));
    pts.insert(pts.end(),maxp.begin(),maxp.end());
}
Cloud prune(Cloud pts,const I&bins){
    peak_candidates=max(peak_candidates,pts.size());
    if(bins!=0&&pts.size()>3){
        if(bins<=numeric_limits<int>::max())bucketize(pts,bins.convert_to<int>());
        else bucketize(pts,bins);
    }
    pts=hull(move(pts));
    if(pts.size()>peak_kept){peak_kept=pts.size();cerr<<peak_kept<<' '<<peak_candidates<<'\n';}
    return pts;
}
I decimal_integer(const string&s){
    if(s.empty())throw invalid_argument("empty integer");
    I value=0;
    for(char c:s){
        if(c<'0'||c>'9')throw invalid_argument("invalid digit");
        value=10*value+(c-'0');
    }
    return value;
}
pair<I,I> epsilon_ratio(const string&s){
    auto slash=s.find('/'),point=s.find('.');
    I a,b=1;
    if(slash!=string::npos){
        a=decimal_integer(s.substr(0,slash));b=decimal_integer(s.substr(slash+1));
    }else if(point!=string::npos){
        a=decimal_integer(s.substr(0,point)+s.substr(point+1));
        for(size_t i=point+1;i<s.size();i++)b*=10;
    }else a=decimal_integer(s);
    if(a<=0||b<=0||a>b)throw invalid_argument("epsilon outside (0,1]");
    return {a,b};
}
int main(int argc,char**argv){
    if(argc<2||argc>3)return 2;
    if(string(argv[1])=="hull"){
        if(argc!=2)return 2;
        size_t size;
        while(cin>>size){
            Cloud pts(size);for(auto&p:pts)cin>>p[0]>>p[1]>>p[2];
            auto h=hull(move(pts));sort(h.begin(),h.end());cout<<h.size();
            for(auto&p:h)for(auto&q:p)cout<<' '<<q;
            cout<<'\n';
        }
        return 0;
    }
    bool approx=string(argv[1])=="approx";
    if(!approx&&(string(argv[1])!="exact"||argc!=2))return 2;
    int n,m;if(!(cin>>n>>m)||n<2||m<1)return 2;
    I bins=0;
    if(approx){
        try{
            auto [a,b]=epsilon_ratio(argc==3?argv[2]:"1/10");
            bins=(6*(2*I(n)+1)*b+a-1)/a;
        }catch(const invalid_argument&e){cerr<<e.what()<<'\n';return 2;}
    }
    vector<vector<pair<int,int>>> adj(n);
    vector<vector<int>> incoming(n);vector<bool> left(n),right(n);
    left[0]=right[n-1]=true;
    for(int i=0;i<m;i++){
        int u,v,o;if(!(cin>>u>>v>>o))return 2;
        if(u<0||u>=v||v>=n||(o!=0&&o!=1))return 2;
        adj[u].push_back({v,o});
        if(o){left[v]=right[u]=true;incoming[v].push_back(u);}
    }
    auto start=chrono::steady_clock::now();
    vector<vector<pair<int,P>>> gaps(n);
    for(int u=0;u<n;u++)if(left[u]){
        vector<P> d(n);d[u]={1,0,0};
        for(int v=u;v<n;v++){
            auto&p=d[v];if(p[0]==0&&p[1]==0&&p[2]==0)continue;
            if(right[v])gaps[v].push_back({u,p});
            for(auto[w,o]:adj[v])for(int j=o;j<3;j++)d[w][j]+=p[j-o];
        }
    }
    vector<Cloud> L(n),R(n);L[0]={{1,1,1}};
    for(int v=0;v<n;v++){
        if(!incoming[v].empty()){
            Cloud pts;
            for(int u:incoming[v])pts.insert(pts.end(),R[u].begin(),R[u].end());
            L[v]=prune(move(pts),bins);
        }
        if(!gaps[v].empty()){
            Cloud pts;
            for(auto&[u,g]:gaps[v])for(auto&p:L[u]){
                P z={p[0]*g[0],p[1]*g[0]+p[0]*g[1],p[2]*g[0]+p[1]*g[1]+p[0]*g[2]};
                if(z[2]!=0)pts.push_back(move(z));
            }
            R[v]=prune(move(pts),bins);
        }
    }
    auto seconds=chrono::duration<double>(chrono::steady_clock::now()-start).count();
    cout<<setprecision(17)<<seconds<<' '<<peak_kept<<' '<<peak_candidates<<' '<<R.back().size()<<'\n';
    for(auto&p:R.back())cout<<p[0]<<' '<<p[1]<<' '<<p[2]<<'\n';
}
