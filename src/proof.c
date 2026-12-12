#include "kernel.c"
/* Residual ball based on a certified inverse majorant. Tries both rate rivals independently. */
static inline iv pairmul(iv x,iv y){
    iv a=mul(x.l,y),b=mul(x.h,y);
    return (iv){fmin(a.l,b.l),fmax(a.h,b.h)};
}
int rateproof(int N,int rows,const double*H,const double*W,const double *F,const int64_t *D,const double*Y,
    const int32_t *J,const int64_t *P,int64_t slew,int64_t L,int m,int diagonal,double*result){
    if(N>32||N<1||m!=127||fegetround()!=FE_TONEAREST||FLT_RADIX!=2||DBL_MANT_DIG!=53)return -1;
    for(int t=0;t<rows;t++){
        const int64_t *d=D+t*N;
        int j=J[t],jp=P[t]*m/L,bnd=slew*m/L;
        if(abs(j)>m||abs(j-jp)>bnd||jp*L!=P[t]*m)return -2;
        iv v[32],g[32],r[32];
        for(int i=0;i<N;i++){
            int64_t e=d[i]-(i?d[i-1]:P[t]);
            if(llabs(d[i])>L||llabs(e)>slew)return -3;
            v[i]=ratio(d[i],L);
        }
        for(int i=0;i<N;i++)g[i]=plus(dot(N,H+i*N,v),pt(F[t*N+i]));
        int success=1;
        for(int x=-1;x<=1;x+=2){
            if(abs(j+x)>m||abs(j+x-jp)>bnd)continue;
            const double *y=Y+(2*t+(x==1))*2*N;
            double s=0.;
            for(int i=0;i<N;i++){
                double a=y[i],b=y[i+N];
                int64_t e=d[i]-(i?d[i-1]:P[t]);
                int64_t du=L-(a>0?d[i]:-d[i]),dw=slew-(b>0?e:-e);
                if(du&&a)s=up(s+up(fabs(a)*ratio(du,L).h));
                if(dw&&b)s=up(s+up(fabs(b)*ratio(dw,L).h));
                r[i]=plus(plus(g[i],pt(a)),pt(b));
                if(i<N-1)r[i]=plus(r[i],pt(-y[N+i+1]));
                if(!finite_iv(r[i]))return -4;
            }
            double rad=up((diagonal==2?2:4)*s);
            iv t0=pt(0);
            for(int i=0;i<N;i++){
                iv u=(diagonal==1)?mul(W[i*N+i],r[i]):dot(N,W+i*N,r);
                if(i==0)t0=u;
                rad=up(rad+pairmul(u,r[i]).h);
            }
            iv b=plus(ratio(2*x*j+1,2*m),mul(-x,v[0]));
            iv lhs=diagonal==2?b:plus(mul(2,b),mul(x,t0));
            if(!isfinite(rad)||rad<0||!finite_iv(lhs)||lhs.l<=0||dn(lhs.l*lhs.l)<=up(W[0]*rad)){
                success=0;break;
            }
        }
        result[t]=success;
    }
    return 0;
}
