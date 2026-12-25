#define CORE_ONLY
#include "solver.cpp"

vector<char> extract(const Graph&g,const vector<int>&word,bool affine){
    int s=word.size()+1;size_t total=size_t(g.n)*s;
    vector<unsigned char> front(total),back(total);
    auto pos=[s](int v,int i){return size_t(v)*s+i;};
    front[0]=1;
    for(int u:g.topo)for(int i=0;i<s;++i){
        unsigned char state=front[pos(u,i)];if(!state)continue;
        for(int id:g.adj[u]){
            auto e=g.edges[id];
            if(!e.o)front[pos(e.v,i)]|=state;
            else{
                if(i+1<s&&word[i]==id)front[pos(e.v,i+1)]|=state;
                if(state&1)front[pos(e.v,i)]|=2;
            }
        }
    }
    back[pos(g.n-1,s-1)]=affine?3:2;
    vector<char> keep(g.m);
    for(int idx=g.n-1;idx>=0;--idx){
        int u=g.topo[idx];
        if(u==g.n-1)continue;
        for(int i=0;i<s;++i){
            char next=0,available=front[pos(u,i)];
            for(int id:g.adj[u]){
                auto e=g.edges[id];char ok=0;
                if(!e.o)ok=back[pos(e.v,i)];
                else{
                    if(i+1<s&&word[i]==id)ok|=back[pos(e.v,i+1)];
                    if(back[pos(e.v,i)]&2)ok|=1;
                }
                if(available&ok)keep[id]=1;
                next|=ok;
            }
            back[pos(u,i)]=next;
        }
    }
    return keep;
}
int main(int argc,char**argv){
    if(argc!=4)return 2;
    try{
        ifstream file(argv[1]);Graph g(file);bool affine=string(argv[2])=="affine";int target=stoi(argv[3]);
        auto t0=Clock::now();
        Tables tab(g);Maxima mx(tab,false,true);
        bool accept=mx.A==1 && (affine?(mx.B==target&&mx.Z<=target+1):(mx.Z==target&&mx.B==0));
        auto t1=Clock::now();vector<char>marked;
        if(accept)marked=extract(g,affine?mx.wb:mx.wz,affine);
        auto t2=Clock::now();int ec=0,vc=0,del=0;bool ok=false;
        if(accept){
            vector<char> verts(g.n),kept=marked,src(g.n),sink(g.n);DSU ds(g.n);
            for(int i=0;i<g.m;++i)if(marked[i]){auto e=g.edges[i];++ec;verts[e.u]=verts[e.v]=1;ds.join(e.u,e.v);}
            vc=accumulate(verts.begin(),verts.end(),0);
            for(int i=0;i<g.m;++i)if(!marked[i]){auto e=g.edges[i];if(ds.join(e.u,e.v))kept[i]=1;else ++del;}
            src[0]=sink.back()=1;
            for(int u:g.topo)if(src[u])for(int i:g.adj[u])if(kept[i])src[g.edges[i].v]=1;
            for(int idx=g.n-1;idx>=0;--idx){
                int u=g.topo[idx];
                for(int i:g.adj[u])if(kept[i]&&sink[g.edges[i].v])sink[u]=1;
            }
            ok=ec==vc+target-(affine?1:2) && del==g.m-g.n-target+(affine?1:2);
            for(int i=0;i<g.m;++i){auto e=g.edges[i];ok&=bool(marked[i])==bool(kept[i]&&src[e.u]&&sink[e.v]);}
        }
        auto t3=Clock::now();rusage ru{};getrusage(RUSAGE_SELF,&ru);
        auto ms=[](auto a,auto b){return chrono::duration<double,milli>(b-a).count();};
        cout.precision(14);cout<<accept<<" "<<mx.A<<" "<<mx.Z<<" "<<mx.B<<" "<<ms(t0,t1)<<" "<<ms(t1,t2)<<" "<<ms(t2,t3)<<" "<<ec<<" "<<vc<<" "<<del<<" "<<ok<<" "<<ru.ru_maxrss<<"\n";return 0;
    }catch(const invalid_argument& e){cerr<<e.what()<<'\n';return 2;}
    catch(const bad_alloc&){cout<<"memory_limit\n";return 4;}
}
