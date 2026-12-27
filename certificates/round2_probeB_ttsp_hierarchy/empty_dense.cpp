#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <vector>
using namespace std;
struct Pair{uint16_t a,b;};
int main(int argc,char**argv){
    int limit=argc>1?atoi(argv[1]):68;
    if(limit<6||limit>75)return 2;
    vector<array<int,2>> paths(limit+1);paths[3][1]=1;
    for(int b=4;b<=limit;b++)for(int series:{0,1})for(int i=3;i<b;i++){
        int j=b+(series?1:2)-i;if(j<i||j>=b)continue;
        for(int f:{0,1})for(int g:{0,1}){
            int x=paths[i][f],y=paths[j][g];if(!x||!y||(!series&&f&&g))continue;
            int& p=paths[b][series?0:f|g];p=max(p,series?x*y:x+y);
        }
    }
    int stride=0;for(auto z:paths)stride=max({stride,z[0]+1,z[1]+1});
    array<vector<uint8_t>,2> seen;
    vector<size_t> offset(stride+1);
    for(int a=0;a<stride;a++)offset[a+1]=offset[a]+stride-a;
    for(auto& a:seen)a.resize(offset.back());
    vector<array<vector<Pair>,2>> layers(limit+1);
    uint64_t total=0,attempts=0;int completed=2;
    auto start=chrono::steady_clock::now();
    auto elapsed=[&](){return chrono::duration<double>(chrono::steady_clock::now()-start).count();};
    cout<<"B\tempty\tseconds\n";
    for(int b=3;b<=limit;b++){
        auto put=[&](int f,int a,int d){
            size_t idx=offset[a]+d;
            if(seen[f][idx])return;
            if(!seen[1-f][idx])total++;
            seen[f][idx]=b;layers[b][f].push_back({uint16_t(a),uint16_t(d)});
        };
        if(b==3){put(1,1,0);put(1,0,1);}
        for(int series:{0,1})for(int i=3;i<b;i++){
            int j=b+(series?1:2)-i;if(j<i||j>=b)continue;
            for(int f:{0,1})for(int g:{0,1}){
                if(!series&&f&&g)continue;
                int dest=series?0:f|g;
                auto& left=layers[i][f];auto& right=layers[j][g];
                for(auto x:left){
                    attempts+=right.size();
                    for(auto y:right)if(series)put(dest,x.a*y.a,x.a*y.b+x.b*y.a);
                    else put(dest,x.a+y.a,x.b+y.b);
                }
            }
        }
        completed=b;cout<<b<<"\t"<<total<<"\t"<<elapsed()<<endl;
    }
    cerr<<"completed="<<completed<<" candidates="<<attempts<<" compute_seconds="<<elapsed()<<"\n";
    int width=0;for(int b=3;b<=completed;b++)width=max({width,1+paths[b][0],1+paths[b][1]});
    ofstream out("empty_costs.bin",ios::binary);
    out<<"TTSP-MIN-U8 "<<completed<<" "<<width<<"\n";
    ofstream small("digit_minima.tsv");small<<"budget\tflag\ta\tb\n";
    vector<char> line(width);
    for(int f:{0,1})for(int a=0;a<width;a++){
        for(int d=0;d<width;d++){
            int v=a+d<stride?seen[f][offset[a]+d]:0;if(v>completed)v=0;line[d]=char(v);
            if(v && a<=100 && d<=100)small<<v<<"\t"<<f<<"\t"<<a<<"\t"<<d<<"\n";
        }
        out.write(line.data(),line.size());
    }
    out.close();small.close();cerr<<"file_seconds="<<elapsed()<<endl;
}

