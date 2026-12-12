/* Independent nominal enclosure for projected box trajectories. */
#include "kernel.c"
int verify_boxes(int n,int p,int N,int m,const double* H,const double* W,const double* D,
                 const double* f,const double* V,const int32_t* codes){
    if(n>32||n<1||p<1||p>2||m<1||m>127||fegetround()!=FE_TONEAREST||FLT_RADIX!=2||DBL_MANT_DIG!=53)return -1;
    for(int t=0;t<N;t++){
        int i=codes[t*p],j=p==1?0:codes[t*p+1];
        if(abs(i)+abs(j)>m)return -2;
        iv v[32],r[32],u[32];double B=0.;
        for(int k=0;k<n;k++){
            double x=V[t*n+k];if(!(fabs(x)<=1))return -3;v[k]=pt(x);
        }
        for(int k=0;k<n;k++){
            iv g=plus(dot(n,H+k*n,v),pt(f[t*n+k]));
            if(k||p>1){
                if((v[k].l==1&&g.h<=0)||(v[k].h==-1&&g.l>=0))g=pt(0.);
            }
            r[k]=g;
        }
        for(int k=0;k<n;k++){
            u[k]=dot(n,W+k*n,r);
            B=up(B+fmax(mul(r[k].l,u[k]).h,mul(r[k].h,u[k]).h));
        }
        if(!(isfinite(B)&&B>=0))return -4;
        for(int x=-1;x<=1;x++)for(int y=1-p;y<p;y++){
            if((x==0&&y==0)||abs(i+x)+abs(j+y)>m)continue;
            /* D is rounded to a dyadic denominator 2^20. All integer products below are exact. */
            int a=x+y,b=p==1?0:x-y;
            double q=a*D[0]+b*D[1],z=a*D[2]+b*D[3];
            iv den=plus(mul(q,plus(mul(q,pt(W[0])),mul(z,pt(W[1])))),mul(z,plus(mul(q,pt(W[n])),mul(z,pt(W[n+1])))));
            double h=((2*i+2*j+a)*q+(2*i-2*j+b)*z);
            iv A=plus(mul(h,ratio(1,m)),plus(mul(q,plus(u[0],mul(-2,v[0]))),mul(z,plus(u[1],mul(-2,v[1])))));
            if(!finite_iv(A)||!(A.l>0&&dn(A.l*A.l)>up(den.h*B)))return 1+t;
        }
    }
    return 0;
}
