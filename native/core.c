#define _POSIX_C_SOURCE 200809L
#include "api.h"
#include "utils.h"
#include <math.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <assert.h>
#include <float.h>
#include <fenv.h>
#define N 128
#define NN (N*N)
static int n,p,count,hard;
static double rho,H[NN],K[NN],U[NN],W[NN],G[NN],D[4],scale[N];
static int8_t coeff[NN];
static double *fs,*ds;
static int64_t tick(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return 1000000000LL*t.tv_sec+t.tv_nsec;}
static inline double clip(double x){return x>1?1:(x< -1?-1:x);}
static inline double dp(const double *a,const double *b){
    double s0=0,s1=0,s2=0,s3=0;
    for(int i=0;i<n;i+=4){s0+=a[i]*b[i];s1+=a[i+1]*b[i+1];s2+=a[i+2]*b[i+2];s3+=a[i+3]*b[i+3];}
    return (s0+s1)+(s2+s3);
}
static inline void prod(const double * restrict A,const double *restrict x,double *restrict y){
    for(int i=0;i<n;i++)y[i]=dp(A+n*i,x);
}
static inline void transpose_add(const double *x,double *restrict y){
    for(int i=0;i<n;i++)if(x[i]!=0){
        double t=x[i];for(int j=0;j<n;j++)y[j]+=t*G[i*n+j];
    }
}
static inline double dist(double a,double b){return a*(D[0]*a+D[1]*b)+b*(D[2]*a+D[3]*b);}
static int code(double *v){
    if(p==1)return (int)floor(7*clip(v[0])+.5);
    double x=7*clip(v[0]),y=7*clip(v[1]);int a=(int)((x+y)*.5),b=(int)((x-y)*.5);
    double best=dist(a+b-x,a-b-y);
    for(int k=0;k<16;k++){
        int i=a,j=b;
        for(int s=i-1;s<=i+1;s++)for(int t=j-1;t<=j+1;t++){
            if(abs(s)+abs(t)>7)continue;
            double e=dist(s+t-x,s-t-y);
            if(e<best||(e==best&&(s>a||(s==a&&t>b)))){best=e;a=s;b=t;}
        }
        if(i==a&&j==b)return 100*(a+8)+b+8;
    }
    abort();
}
static int check(double *z,double *y,const double *f,const double *offset,int *c,int gap){
    double r[N],pr[N],v[N],h[N],sl=0.;
    if(hard){
        double t=1.;
        prod(G,z,h);
        for(int i=0;i<n;i++){
            double b=h[i]+offset[i];
            if(b>1-0x1p-26)t=fmin(t,(1-0x1p-25-offset[i])/h[i]);
            if(b< -1+0x1p-26)t=fmin(t,(-1+0x1p-25-offset[i])/h[i]);
        }
        if(t<0||!isfinite(t))return 0;
        for(int i=0;i<n;i++)v[i]=z[i]*t;
        if(t!=1.)prod(G,v,h);
        for(int i=0;i<n;i++){
            double a=h[i]+offset[i],b=y[i];
            if(!(fabs(a)<1-0x1p-29)||!(fabs(b)<=256))return 0;
            sl+=fabs(b)*(1+0x1p-29-(b>0?a:-a));
        }
    }else memcpy(v,z,n*sizeof(double));
    *c=code(v);prod(H,v,r);
    for(int i=0;i<n;i++)r[i]+=f[i];
    if(hard)transpose_add(y,r);
    double nr=0;
    for(int i=0;i<n;i++){
        if(!(fabs(v[i])<=1)||!isfinite(r[i]))return 0;
        if((i||p>1)&&fabs(v[i])==1&&v[i]*r[i]<0)r[i]=0.;
        nr+=r[i]*r[i];
    }
    prod(W,r,pr);
    double rad=sqrt(fmax(0,dp(r,pr)+0x1p-31*nr+0x1p-70));
    double de=sqrt(32.*n)*(hard?0x1p-24:0x1p-29);
    double guard=0x1p-24*(1+sqrt(nr));
    double R=rad+de;
    double rhs=gap?sqrt(R*R+2*sl*(1+0x1p-36))+guard:.5*(sqrt(R*R+4*sl*(1+0x1p-36))+de)+guard;
    if(!isfinite(rhs))return 0;
    int a=p==2?*c/100-8:*c,b=p==2?*c%100-8:0;
    for(int i=-1;i<=1;i++)for(int j=1-p;j<p;j++){
        if((i==0&&j==0)||abs(a+i)+abs(b+j)>7)continue;
        int x=i+j,u=p==2?i-j:0;
        double q=D[0]*x+D[1]*u,l=D[2]*x+D[3]*u;
        double h0=((2*a+2*b+x)*q+(2*a-2*b+u)*l)/14.-v[0]*q-v[1]*l;
        double s2=q*(q*W[0]+l*W[1])+l*(q*W[n]+l*W[n+1]);
        if(!(h0+(gap?0.:.5*(q*pr[0]+l*pr[1]))>sqrt(s2)*rhs))return 0;
    }
    return 1;
}
/* modes 1 fixed, 2 adaptive, 3 duality gap with same normal, 4 cheap probe */
static int propose(const double *f,const double *offset,int *c,int mode){
    double z[N],u[N],b[N],w[N],x[N],t[N],g[N],y[N],d[N],s[N],zero[N]={0};
    prod(U,f,x);
    for(int i=0;i<n;i++){z[i]=clip(-x[i]);w[i]=-x[i]-z[i];u[i]=0;}
    if(!hard){
        memcpy(t,z,n*sizeof(double));
        for(int i=0;i<n;i++)if(w[i]!=0)for(int j=0;j<n;j++)t[j]+=w[i]*coeff[i*n+j]*scale[j];
        for(int i=0;i<n;i++){z[i]=clip(t[i]);u[i]=t[i]-z[i];}
    }else{
        prod(G,z,s);for(int i=0;i<n;i++){g[i]=clip(s[i]+offset[i]);y[i]=0;}
    }
    int lim=mode==4?2:12;
    for(int step=1;step<=lim;step++){
        for(int j=0;j<n;j++)b[j]=z[j]-u[j];
        if(hard){
            for(int j=0;j<n;j++)s[j]=g[j]-y[j]-offset[j];
            transpose_add(s,b);
        }
        for(int j=0;j<n;j++)b[j]=rho*b[j]-f[j];
        prod(K,b,x);
        for(int j=0;j<n;j++){
            double h=1.6*x[j]-.6*z[j]+u[j];z[j]=clip(h);u[j]=h-z[j];
        }
        if(hard){
            prod(G,x,t);
            for(int j=0;j<n;j++){
                double h=1.6*(t[j]+offset[j])-.6*g[j]+y[j];g[j]=clip(h);y[j]=h-g[j];d[j]=rho*y[j];
            }
        }
        if(step==12||(mode!=1&&(step==2||step==4||step==8))){
            if(check(z,hard?d:zero,f,offset,c,mode==3))return step;
        }
    }
    return 0;
}
typedef struct {DAQPWorkspace work;DAQPProblem qp;DAQPResult r;int sense[2*N];double lo[2*N],hi[2*N],v[N],lam[2*N];} Solver;
static void init(Solver *s){
    memset(s,0,sizeof(*s));allocate_daqp_settings(&s->work);
    s->work.settings->primal_tol=1e-10;s->work.settings->dual_tol=1e-12;s->work.settings->iter_limit=4000;
    for(int i=0;i<n;i++){s->hi[i]=s->hi[n+i]=1;s->lo[i]=s->lo[n+i]=-1;}
    s->qp=(DAQPProblem){n,n*(1+hard),n,H,fs,hard?G:NULL,s->hi,s->lo,s->sense,NULL,0,0};
    s->r.x=s->v;s->r.lam=s->lam;
    double setup;int st=setup_daqp_main(&s->qp,&s->work,&setup,0);assert(st>=0);
}
static int reference(Solver *s,const double *f,const double *offset){
    int mask=DAQP_UPDATE_v;
    if(hard){
        for(int i=0;i<n;i++){s->hi[n+i]=1-offset[i];s->lo[n+i]=-1-offset[i];}
        mask|=DAQP_UPDATE_d;
    }
    s->qp.f=f;
    if(daqp_update_ldp(mask,&s->work,&s->qp)<0)return -999;
    daqp_solve(&s->r,&s->work);if(s->r.exitflag!=1)return -999;
    return code(s->v);
}
static void readblock(FILE *fp,void *a,size_t size,int len){if(fread(a,size,len,fp)!=(size_t)len)abort();}
int main(int argc,char **argv){
    assert(argc==3&&fegetround()==FE_TONEAREST&&DBL_MANT_DIG==53);
    FILE *fp=fopen(argv[1],"rb");assert(fp);
    int meta[4];readblock(fp,meta,4,4);n=meta[0];p=meta[1];count=meta[2];hard=meta[3];
    assert(n>=16&&n<=128&&n%4==0&&p>=1&&p<=2&&count>0&&count<=100000&&(hard==0||hard==1));
    fs=calloc(count*n,8);ds=calloc(count*n,8);
    double *arr[]={&rho,H,K,U,W,G,D,scale,fs,ds};
    int len[]={1,n*n,n*n,n*n,n*n,n*n,4,n,count*n,count*n};
    for(int i=0;i<10;i++)readblock(fp,arr[i],8,len[i]);
    readblock(fp,coeff,1,n*n);fclose(fp);
    FILE *out=fopen(argv[2],"w");assert(out);
    fprintf(out,"fold,index,mode,ns,step,iterations,stateactive,code,reference\n");
    for(int rep=0;rep<4;rep++){
        Solver S[5];for(int j=0;j<5;j++)init(S+j);
        for(int idx=-80;idx<count;idx++){
            int id=idx<0?idx+80:idx;
            double *f=fs+id*n,*offset=ds+id*n;
            int c[5]={0},step[5]={0},iter[5]={0};int64_t times[5];
            for(int j=0;j<5;j++){
                int m=(j+rep+id)%5;
                int64_t t0=tick();
                if(m)step[m]=propose(f,offset,&c[m],m);
                if(!step[m])c[m]=reference(S+m,f,offset);
                times[m]=tick()-t0;
                if(!step[m])iter[m]=S[m].r.iter;
            }
            int active=0;
            if(hard)for(int i=0;i<n;i++)if(fabs(dp(G+i*n,S->v)+offset[i])>1-1e-7)active++;
            if(idx>=0)for(int m=0;m<5;m++)fprintf(out,"%d,%d,%d,%ld,%d,%d,%d,%d,%d\n",rep,id,m,(long)times[m],step[m],iter[m],active,c[m],c[0]);
        }
        for(int i=0;i<5;i++){free_daqp_workspace(&S[i].work);free_daqp_ldp(&S[i].work);}
    }
    fclose(out);free(fs);free(ds);return 0;
}
