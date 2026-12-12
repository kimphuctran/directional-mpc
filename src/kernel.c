/* Scalar and joint command test. Each QP is defined by stored binary64 H and f.
   Compile with -fno-fast-math -ffp-contract=off, IEEE binary64, gradual underflow. */
#include <stdint.h>
#include <stdlib.h>
#include <math.h>
#include <float.h>
#include <fenv.h>
#define MAXD 512
#define MAXX 6
typedef struct { double l,h; } iv;
static inline double up(double a){return nextafter(a,INFINITY);}
static inline double dn(double a){return nextafter(a,-INFINITY);}
static inline iv pt(double a){return (iv){a,a};}
static inline iv plus(iv a,iv b){return (iv){dn(a.l+b.l),up(a.h+b.h)};}
static inline iv mul(double a,iv b){return a>=0?(iv){dn(a*b.l),up(a*b.h)}:(iv){dn(a*b.h),up(a*b.l)};}
static inline iv ratio(long long a,long long b){
    double x=((double)a)/(double)b;return (iv){dn(x),up(x)};
}
static inline iv dot(int n,const double *a,const iv *b){
    iv w={0,0};for(int i=0;i<n;i++)w=plus(w,mul(a[i],b[i]));return w;
}
static inline double maxabs(iv a){return fmax(fabs(a.l),fabs(a.h));}
static inline int finite_iv(iv x){return isfinite(x.l)&&isfinite(x.h)&&x.l<=x.h;}
/* Stream the exact finite horizon Hessian product. The offline certificate
   supplies eps[i] for the row difference from the stored dense Hessian. */
static void grad(int N,int a,int b,const double *A,const double *B,const double *Q,const double *P,
 const double *R,const double *eps,const iv *v,iv *g){
    iv X[MAXD][MAXX]={0},p[MAXX],temp[MAXX];
    for(int k=0;k<N;k++){
        for(int i=0;i<a;i++){
            iv t=dot(b,B+i*b,v+k*b);
            X[k][i]=k?plus(t,dot(a,A+i*a,X[k-1])):t;
        }
    }
    for(int i=0;i<a;i++)p[i]=dot(a,P+i*a,X[N-1]);
    for(int k=N-1;k>=0;k--){
        for(int j=0;j<b;j++){
            iv t=dot(b,R+j*b,v+k*b);
            for(int i=0;i<a;i++)t=plus(t,mul(B[i*b+j],p[i]));
            double er=eps[k*b+j];g[k*b+j]=plus(t,(iv){-er,er});
        }
        if(k>0){
            for(int i=0;i<a;i++){
                iv t=dot(a,Q+i*a,X[k-1]);
                for(int j=0;j<a;j++)t=plus(t,mul(A[j*a+i],p[j]));
                temp[i]=t;
            }
            for(int i=0;i<a;i++)p[i]=temp[i];
        }
    }
}
void columns(int N,int a,int b,const double *A,const double *B,const double *Q,const double *P,
 const double *R,const double *H,double *eps){
    iv v[MAXD],g[MAXD]; double zero[MAXD]={0};int n=N*b;
    for(int i=0;i<n;i++){v[i]=pt(0);eps[i]=0;}
    for(int j=0;j<n;j++){
        v[j]=pt(1);grad(N,a,b,A,B,Q,P,R,zero,v,g);v[j]=pt(0);
        for(int i=0;i<n;i++)eps[i]=up(eps[i]+maxabs(plus(g[i],pt(-H[i*n+j]))));
    }
}
/* 2k b + q'r > ||q|| sqrt(||r||^2 + 4k s). Compare without sqrt. */
static int facet(int m,int a,int b,int x,int y,int joint,iv *z,iv *r,double k,
                 double rad,double *margin){
    int q0=joint?4*(x+y):x, q1=joint?x-y:0;
    int nn=q0*q0+q1*q1;
    iv h=joint?ratio(q0*(2*a+2*b+x+y)+q1*(2*a-2*b+x-y),2*m):ratio(2*a*x+x*x,2*m);
    h=plus(h,mul(-q0,z[0]));
    iv qr=mul(q0,r[0]);
    if(joint){h=plus(h,mul(-q1,z[1]));qr=plus(qr,mul(q1,r[1]));}
    iv lhs=plus(mul(2*k,h),qr);
    double bound=up(nn*rad);
    if(!finite_iv(lhs)||!isfinite(bound)||lhs.l<=0||dn(lhs.l*lhs.l)<=bound)return 0;
    *margin=fmin(*margin,dn(lhs.l-up(sqrt(bound))));return 1;
}
int gate(int rows,int N,int a,int b,const double *A,const double *B,const double *Q,const double *P,
 const double *R,const double *eps,const double *H,const double *F,const int64_t *Z,
 const double *Y,const int32_t *codes,const int64_t *previous,int64_t slew,int64_t L,
 int m,double k,int mode,double *log){
    int n=N*b,rate=slew>0;
    if(N<1||N>MAXD||n>MAXD||a>MAXX||b>2||b<1||k<=0||fegetround()!=FE_TONEAREST||FLT_RADIX!=2||DBL_MANT_DIG!=53)return -1;
    for(int h=0;h<rows;h++){
        const int64_t *d=Z+h*n;const double *lam=Y+h*n*(1+rate);double *o=log+4*h;
        iv g[MAXD],z[MAXD],r[MAXD];
        int legal=1;
        for(int i=0;i<n;i++){
            if(d[i]<-L||d[i]>L)legal=0;
            z[i]=ratio(d[i],L);
        }
        int j=codes[h*b],l=b==2?codes[h*b+1]:0;
        int pl=-m,ph=m;
        if(rate){
            int jp=(int)(previous[h]*m/L),gap=(int)(slew*m/L);
            if(jp-gap>pl)pl=jp-gap;
            if(jp+gap<ph)ph=jp+gap;
        }
        if(!legal||j<pl||j>ph||abs(j)+abs(l)>m)return -2;
        if(mode==0)grad(N,a,b,A,B,Q,P,R,eps,z,g);
        else if(mode==1)for(int i=0;i<n;i++)g[i]=dot(n,H+n*i,z);
        else if(mode==2){
            /* eps here stores a per-row global error for direct round-to-nearest dots. */
            double t[MAXD];for(int i=0;i<n;i++)t[i]=((double)d[i])/(double)L;
            for(int i=0;i<n;i++){
                double w=0;for(int j1=0;j1<n;j1++)w+=H[i*n+j1]*t[j1];
                g[i]=plus(pt(w),(iv){-eps[i],eps[i]});
            }
        } else {
            return -3;
        }
        double s=0,norm=0;
        for(int i=0;i<n;i++){
            iv p=plus(g[i],pt(F[h*n+i]));
            double v=lam[i];
            if(!isfinite(v))return -4;
            int64_t del=L-(v>0?d[i]:-d[i]);
            if(del && v)s=up(s+up(fabs(v)*ratio(del,L).h));
            p=plus(p,pt(v));
            if(rate){
                int64_t inc=d[i]-(i?d[i-1]:previous[h]);
                double w=lam[n+i];
                if(inc>slew||inc< -slew||!isfinite(w))return -5;
                del=slew-(w>0?inc:-inc);
                if(del && w)s=up(s+up(fabs(w)*ratio(del,L).h));
                p=plus(p,pt(w)); if(i<n-1)p=plus(p,pt(-lam[n+i+1]));
            }
            if(!finite_iv(p))return -6;
            r[i]=p; double big=maxabs(p);norm=up(norm+up(big*big));
        }
        double rad=up(norm+up(4*k*s)),margin=INFINITY;int passed=1;
        if(!isfinite(rad))return -7;
        for(int x=-1;x<=1;x++){
            for(int y=1-b;y<b;y++){
                if((x==0&&y==0)||abs(j+x)+abs(l+y)>m||j+x<pl||j+x>ph)continue;
                if(!facet(m,j,l,x,y,b==2,z,r,k,rad,&margin)){passed=0;break;}
            }
            if(!passed)break;
        }
        o[0]=passed;o[1]=passed?margin:0.;o[2]=norm;o[3]=s;
    }return 0;
}
