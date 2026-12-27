#include <algorithm>
#include <chrono>
#include <cmath>
#include <fstream>
#include <numeric>
#include <random>
#include <vector>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
#include <sstream>
using namespace std;
using i64=long long;
struct R{ i64 a=0,b=1; };
bool less_r(R a,R b){ return (__int128)a.a*b.b<(__int128)b.a*a.b; }
struct Segment{ R start, end; int j; };
long peak_kib(){
    ifstream f("/proc/self/status");string line;
    while(getline(f,line))if(line.rfind("VmHWM:",0)==0){
        istringstream input(line.substr(6));long kb=0;input>>kb;return kb;
    }
    rusage r{};getrusage(RUSAGE_SELF,&r);
#ifdef __APPLE__
    return r.ru_maxrss/1024;
#else
    return r.ru_maxrss;
#endif
}
bool child(){
    pid_t pid=fork();if(pid<0)_exit(3);if(pid==0)return true;
    int status=0;if(waitpid(pid,&status,0)<0||!WIFEXITED(status)||WEXITSTATUS(status)!=0)_exit(4);
    return false;
}
int main(){
  ofstream curves("results/3d_curves.csv"), joint("results/3d_frontier.csv");
  curves<<"k,eps_num,eps_den,seed,opt_size,bound,verified,ms,rss_kib\n";
  joint<<"B,eps_power,seed,lower,upper,physical_k,prefix_budget,suffix_budget_bound,strict_separation,ms,rss_kib\n";
  vector<R> eps={{1,10000},{1,5000},{1,2000},{1,1000},{1,500},{1,200},{1,100},{1,50},{1,20},{1,10},{1,5},{1,2}};
  curves.flush();joint.flush();
  for(int k:{4,8,16,32,64,128,256}) for(R err:eps) for(int seed=0;seed<30;++seed){
    if(!child())continue;
    vector<int> labels(k);iota(labels.begin(),labels.end(),1);
    shuffle(labels.begin(),labels.end(),mt19937(seed));
    auto t=chrono::steady_clock::now();
    vector<Segment> intervals;
    for(int j:labels){
      R lo{0,1},hi{1,0};
      i64 sj=3*k*k-j*j,pj=2*k*j, d=err.b,c=err.a+err.b;
      for(int l:labels){
        i64 b=d*(3*k*k-l*l)-c*sj, a=c*pj-d*2*k*l;
        if(a>0 && less_r(lo,{b,a})) lo={b,a};
        if(a<0 && less_r({-b,-a},hi)) hi={-b,-a};
        if(a==0 && b>0) hi={-1,1};
      }
      if(!less_r(hi,lo)) intervals.push_back({lo,hi,j});
    }
    sort(intervals.begin(),intervals.end(),[](auto a,auto b){return less_r(a.start,b.start);});
    R covered{0,1};size_t i=0;vector<int> selected;
    while(covered.b){
      R reach=covered;int j=-1;
      while(i<intervals.size()&&!less_r(covered,intervals[i].start)){
        if(less_r(reach,intervals[i].end)){reach=intervals[i].end;j=intervals[i].j;}
        ++i;
      }
      if(j<0)return 2;
      selected.push_back(j);covered=reach;
    }
    // Independently verify both upper hulls at all their breakpoints and infinity.
    vector<R> queries={{0,1},{1,0}};sort(selected.begin(),selected.end());
    for(int j=1;j<k;++j)queries.push_back({2*j+1,2*k});
    for(size_t j=1;j<selected.size();++j)queries.push_back({selected[j-1]+selected[j],2*k});
    bool ok=true;
    for(auto x:queries){
      auto val=[&](int j){return (3*k*k-j*j)*x.b+2*k*j*x.a;};
      i64 all=0,small=0;
      for(int j:labels)all=max(all,val(j));
      for(int j:selected)small=max(small,val(j));
      ok &= (__int128)all*err.b<=(__int128)small*(err.b+err.a);
    }
    int bound=2+int(floor(2*sqrt(double(err.b)/err.a)));
    ok &= int(selected.size())<=bound;
    double ms=chrono::duration<double,milli>(chrono::steady_clock::now()-t).count();
    curves<<k<<','<<err.a<<','<<err.b<<','<<seed<<','<<selected.size()<<','<<bound<<','<<ok<<','<<ms<<','<<peak_kib()<<'\n';
    curves.flush();_exit(0);
  }
  for(int B=6;B<=96;++B)for(int z=4;z<=24;z+=2)for(int seed=0;seed<30;++seed){
    if(!child())continue;
    auto t=chrono::steady_clock::now();int q=(B+6)/12,k=B<18?1:min((1<<q)-1,1<<(z/2-1));
    i64 M=1LL<<((B-3)/3),db=(M+1)*(M+2)/2-1;
    i64 upper=min(db,2+(2LL<<(z/2)));
    // Check exact margin for the nearest competing category at each suffix.
    bool ok=true; for(int i=1;i<=k&&k>1;++i){i64 opt=1LL*k*(3LL*k*k+i*i);ok &= (__int128)(opt-k)*((1LL<<z)+1)<(__int128)opt*(1LL<<z);}
    int bits=64-__builtin_clzll(k);i64 pre=(16LL*k*k*k-3LL*k*k+7LL*k+4)/2;
    int sb=k==1?3:12*bits-6;
    double ms=chrono::duration<double,milli>(chrono::steady_clock::now()-t).count();
    joint<<B<<','<<z<<','<<seed<<','<<k<<','<<upper<<','<<k<<','<<(k==1?3:pre)<<','<<sb<<','<<(ok&&k<=upper&&sb<=B)<<','<<ms<<','<<peak_kib()<<'\n';
    joint.flush();_exit(0);
  }
}
