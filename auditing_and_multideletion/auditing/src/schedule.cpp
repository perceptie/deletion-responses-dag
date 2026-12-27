// Parallelize independent instances. Keep one OpenMP worker per physical core.
#include <algorithm>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <numeric>
#include <random>
#include <set>
#include <vector>
#include <omp.h>
#include <sched.h>
#include <sys/wait.h>
#include <unistd.h>
using namespace std;
int main(int argc,char**argv){
    if(argc!=3)return 2;
    int n=stoi(argv[1]);vector<int> ids(n);iota(ids.begin(),ids.end(),0);
    shuffle(ids.begin(),ids.end(),mt19937(87201));
    cpu_set_t allowed;sched_getaffinity(0,sizeof(allowed),&allowed);
    set<pair<int,int>> seen;vector<int> cores;
    for(int i=0;i<CPU_SETSIZE;++i)if(CPU_ISSET(i,&allowed)){
        string f="/sys/devices/system/cpu/cpu"+to_string(i)+"/topology/";
        int c=i,p=0;ifstream(f+"core_id")>>c;ifstream(f+"physical_package_id")>>p;
        if(seen.insert({p,c}).second)cores.push_back(i);
    }
    int workers=min(int(cores.size()),omp_get_max_threads()),bad=0;
    #pragma omp parallel for schedule(dynamic,1) num_threads(workers) reduction(+:bad)
    for(int job=0;job<n;++job){
        int cpu=cores[omp_get_thread_num()];string id=to_string(ids[job]);
        pid_t pid=fork();
        if(pid==0){cpu_set_t mask;CPU_ZERO(&mask);CPU_SET(cpu,&mask);if(sched_setaffinity(0,sizeof(mask),&mask))_exit(125);
            execl("/usr/bin/python3","python3",argv[2],id.c_str(),(char*)nullptr);_exit(126);}
        int st=0;if(pid<0||waitpid(pid,&st,0)<0||!WIFEXITED(st)||WEXITSTATUS(st)!=0)++bad;
    }
    return bad?1:0;
}
