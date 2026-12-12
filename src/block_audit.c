#include "kernel.c"
/* Audit both a full-solve code and a lifted code outside the timed section. */
int block_audit(int n,int rows,const double *H,const double *G,const double *W,
        const double *F,const double *D,const double *V,const double *L,const double *Y,
        const int32_t *C,double *margin){
    if(n>128||n<1||fegetround()!=FE_TONEAREST||FLT_RADIX!=2||DBL_MANT_DIG!=53)return -1;
    for(int t=0;t<rows;t++){
        int j=C[t];iv v[128],g[128],r[128],w[128];double sl=0.,B=0.;
        if(abs(j)>7)return -2;
        for(int i=0;i<n;i++){
            double x=V[t*n+i];if(!(fabs(x)<=1))return -3;v[i]=pt(x);
            double a=L[t*n+i];sl=up(sl+up(fabs(a)*up(1.-copysign(1.,a)*x)));
        }
        for(int i=0;i<n;i++){
            g[i]=plus(plus(dot(n,H+i*n,v),pt(F[t*n+i])),pt(L[t*n+i]));
            double b=Y[t*n+i];iv h=plus(dot(n,G+i*n,v),pt(D[t*n+i]));
            if(!finite_iv(h)||maxabs(h)>1)return t+1;
            sl=up(sl+up(fabs(b)*up(1.-(b>0?h.l:-h.h))));
        }
        for(int i=0;i<n;i++){
            r[i]=g[i];
        }
        for(int k=0;k<n;k++)if(Y[t*n+k]!=0)for(int i=0;i<n;i++)
            r[i]=plus(r[i],mul(Y[t*n+k],pt(G[k*n+i])));
        for(int i=0;i<n;i++){
            w[i]=dot(n,W+n*i,r);
            B=up(B+fmax(mul(r[i].l,w[i]).h,mul(r[i].h,w[i]).h));
        }
        B=up(B+up(4.*sl));if(!isfinite(B)||B<0)return -4;
        double mj=INFINITY;
        for(int x=-1;x<=1;x+=2)if(abs(j+x)<=7){
            iv a=plus(plus(ratio(2*x*j+1,7),mul(-2*x,v[0])),mul(x,w[0]));
            if(!finite_iv(a))return -5;
            mj=fmin(mj,dn(a.l-up(sqrt(up(W[0]*B))))/2);
        }
        margin[t]=mj;
    }
    return 0;
}
