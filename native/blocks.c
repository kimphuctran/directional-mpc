/* DAQP, full or reduced. All certificate operations after lifting are full dimensional. */
#define main baseline_main
#include "core.c"
#undef main
static int m0,cut,mapid[N];
static double hh[NN],aa[NN];
static void initblock(Solver *s){
    memset(s,0,sizeof(*s));allocate_daqp_settings(&s->work);
    s->work.settings->primal_tol=1e-10;s->work.settings->dual_tol=1e-12;s->work.settings->iter_limit=4000;
    for(int i=0;i<n+m0;i++){s->hi[i]=1;s->lo[i]=-1;}
    s->qp=(DAQPProblem){m0,n+m0,m0,hh,fs,aa,s->hi,s->lo,s->sense,NULL,0,0};
    s->r.x=s->v;s->r.lam=s->lam;
    double setup;int st=setup_daqp_main(&s->qp,&s->work,&setup,0);assert(st>=0);
}
static int reduce(Solver *s,const double *f,const double *off,double *ff){
    memset(ff,0,m0*sizeof(double));
    for(int i=0;i<n;i++){ff[mapid[i]]+=f[i];s->hi[m0+i]=1-off[i];s->lo[m0+i]=-1-off[i];}
    s->qp.f=ff;
    if(daqp_update_ldp(DAQP_UPDATE_v|DAQP_UPDATE_d,&s->work,&s->qp)<0)return -999;
    daqp_solve(&s->r,&s->work);if(s->r.exitflag!=1)return -999;
    return code(s->v);
}
/* style 0: equal split, 1: projected normal, 2: projected with deletion, 3: projected gap */
static int verify(const double *z,const double *y,const double *box,const double *f,const double *off,int style,
                  double *v,double *lam,double *margin){
    double p0[N],a[N],r[N],pr[N],sc=1.,sl=0.,nr=0.;
    for(int i=0;i<n;i++){
        double t=z[mapid[i]];
        if(!(fabs(t)<1.00001))return 0;
        p0[i]=fabs(t)>1.-1.e-9?copysign(1.,t):t;
    }
    prod(G,p0,a);
    for(int i=0;i<n;i++){
        if(!(fabs(off[i])<.996))return 0;
        if(a[i]+off[i]>1-0x1p-26)sc=fmin(sc,(1-0x1p-25-off[i])/a[i]);
        if(a[i]+off[i]< -1+0x1p-26)sc=fmin(sc,(-1+0x1p-25-off[i])/a[i]);
    }
    if(!(sc>0&&sc<=1))return 0;
    for(int i=0;i<n;i++)v[i]=sc*p0[i];
    if(sc!=1.)prod(G,v,a);
    prod(H,v,r);
    for(int i=0;i<n;i++){
        if(!(fabs(v[i])<=1&&fabs(a[i]+off[i])<1-0x1p-29&&fabs(y[i])<512))return 0;
        sl+=fabs(y[i])*(1+0x1p-29-copysign(1.,y[i])*(a[i]+off[i]));
        r[i]+=f[i];
    }
    transpose_add(y,r);
    for(int i=0;i<n;i++){
        double t=(fabs(p0[i])==1&&p0[i]*r[i]<0)?-r[i]:0.;
        if(style==0)t=box[mapid[i]]/(i<cut?1.:2.);
        if(style==2&&i==0)t=0.;
        if(!(fabs(t)<4096))return 0;
        lam[i]=t;r[i]+=t;sl+=fabs(t)*(1.-copysign(1.,t)*v[i]);nr+=r[i]*r[i];
    }
    prod(W,r,pr);double e=sqrt(32.*n)*0x1p-23;
    double rad=sqrt(fmax(0,dp(r,pr)+0x1p-31*nr+0x1p-70))+e;
    double supp=(style==3?sqrt(rad*rad+2.*sl*(1.+0x1p-35)):.5*(sqrt(rad*rad+4.*sl*(1.+0x1p-35))+e));
    double rhs=sqrt(W[0])*(supp+0x1p-24*(1.+sqrt(nr)));
    int c=code(v);double lo=INFINITY;
    for(int x=-1;x<=1;x+=2)if(abs(c+x)<=7){
        double b=(x*c+.5)/7.-x*v[0],margin0=b+(style==3?0.:.5*x*pr[0])-rhs;
        if(!isfinite(margin0))return 0;
        lo=fmin(lo,margin0);
    }
    *margin=lo;return lo>0;
}
int main(int argc,char **argv){
    assert(argc==4&&fegetround()==FE_TONEAREST&&DBL_MANT_DIG==53);
    FILE *fp=fopen(argv[1],"rb");assert(fp);
    int meta[4];readblock(fp,meta,4,4);n=meta[0];p=meta[1];count=meta[2];hard=meta[3];
    assert((n==32||n==64||n==128)&&p==1&&hard==1&&count>0);
    fs=calloc(count*n,8);ds=calloc(count*n,8);
    double *arr[]={&rho,H,K,U,W,G,D,scale,fs,ds};
    int len[]={1,n*n,n*n,n*n,n*n,n*n,4,n,count*n,count*n};
    for(int i=0;i<10;i++)readblock(fp,arr[i],8,len[i]);
    fclose(fp);
    cut=n/4;m0=cut+(n-cut)/2;
    for(int i=0;i<n;i++)mapid[i]=i<cut?i:cut+(i-cut)/2;
    for(int i=0;i<n;i++)for(int j=0;j<n;j++){
        hh[mapid[i]*m0+mapid[j]]+=H[i*n+j];aa[i*m0+mapid[j]]+=G[i*n+j];
    }
    for(int i=0;i<m0;i++)for(int j=0;j<i;j++)hh[j*m0+i]=hh[i*m0+j]=.5*(hh[i*m0+j]+hh[j*m0+i]);
    FILE *out=fopen(argv[2],"w"),*bin=fopen(argv[3],"wb");assert(out&&bin);
    fprintf(out,"fold,index,mode,ns,step,iterations,stateactive,code,reference,raw,equal,normal,gap,margin,plan_diff\n");
    for(int rep=0;rep<4;rep++){
        Solver S[4],T[4];double ff[4][N]={0},v[4][N]={0},lam[4][N]={0};
        for(int m=0;m<4;m++){init(S+m);initblock(T+m);}
        for(int ii=-80;ii<count;ii++){
            int id=ii<0?ii+80:ii;
            double *f=fs+id*n,*off=ds+id*n;
            int c[4]={0},pass[4]={0},it[4]={0},raw[4]={0};int64_t times[4];double margins[4]={0};
            for(int j=0;j<4;j++){
                int m=(j+rep+id)%4;int64_t t0=tick();
                if(!m)c[m]=reference(S+m,f,off);
                else{
                    raw[m]=reduce(T+m,f,off,ff[m]);
                    c[m]=raw[m];
                    if(m>=2){
                        if(raw[m]!=-999)pass[m]=verify(T[m].v,T[m].lam+m0,T[m].lam,f,off,m,v[m],lam[m],margins+m);
                        if(pass[m])c[m]=code(v[m]);
                        else c[m]=reference(S+m,f,off);
                    }
                }
                times[m]=tick()-t0;it[m]=m?T[m].r.iter:S[m].r.iter;
            }
            if(ii<0)continue;
            int active=0;
            for(int i=0;i<n;i++)if(fabs(dp(G+i*n,S->v)+off[i])>1-1.e-7)active++;
            assert(c[0]!=-999&&c[2]==c[0]&&c[3]==c[0]);
            double spare[N],L[N],d;int status[2]={0};
            if(raw[2]!=-999)for(int m=0;m<2;m++)status[m]=verify(T[2].v,T[2].lam+m0,T[2].lam,f,off,m,spare,L,&d);
            double diff=0;
            for(int i=0;i<n;i++)diff=fmax(diff,fabs(v[2][i]-S->v[i]));
            for(int m=0;m<4;m++)fprintf(out,"%d,%d,%d,%ld,%d,%d,%d,%d,%d,%d,%d,%d,%d,%.16g,%.16g\n",rep,id,m,(long)times[m],pass[m],it[m],active,c[m],c[0],raw[2],status[0],status[1],pass[3],margins[2],diff);
            if(!rep){
                double *vec[]={S->v,S->lam,v[2],lam[2],T[2].lam+m0};
                for(int w=0;w<5;w++)assert(fwrite(vec[w],sizeof(double),(w==1?2:1)*n,bin)==(size_t)((w==1?2:1)*n));
            }
        }
        for(int j=0;j<4;j++){
            free_daqp_workspace(&S[j].work);free_daqp_ldp(&S[j].work);
            free_daqp_workspace(&T[j].work);free_daqp_ldp(&T[j].work);
        }
    }
    fclose(out);fclose(bin);free(fs);free(ds);return 0;
}
