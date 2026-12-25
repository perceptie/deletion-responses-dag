#include <cstdint>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
using namespace std;
int main(int argc,char**argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    string magic;int lim,w;
    if(!(cin>>magic>>lim>>w)||magic!="TTSP-MIN-U8"||cin.get()!='\n')return 1;
    size_t grid=size_t(w)*w;
    vector<uint8_t>a(grid),b(grid);
    cin.read(reinterpret_cast<char*>(a.data()),grid);
    cin.read(reinterpret_cast<char*>(b.data()),grid);
    if(!cin||cin.peek()!=EOF)return 2;
    vector<uint64_t> h(lim+1),c0(lim+1),c1(lim+1);
    for(size_t i=0;i<grid;i++){
        int u=a[i],v=b[i];if(max(u,v)>lim)return 3;
        if(u)c0[u]++;
        if(v)c1[v]++;
        if(u||v)h[u&&v?min(u,v):max(u,v)]++;
    }
    int last=0;uint64_t reads=0;
    if(argc>1){
        ifstream file(argv[1]);string header;getline(file,header);
        int B,f,x,y;
        while(file>>B>>f>>x>>y){
            if(B>lim)break;
            if(max(x,y)>=w || (f?b:a)[size_t(x)*w+y]!=B)return 4;
            last=B;reads++;
        }
    }
    cerr<<"sparse_rows_compared="<<reads<<" last_budget="<<last<<"\n";
    cout<<"B\tempty\tnew_flag0\tnew_flag1\n";
    uint64_t total=0;
    for(int i=3;i<=lim;i++){total+=h[i];cout<<i<<"\t"<<total<<"\t"<<c0[i]<<"\t"<<c1[i]<<"\n";}
}

