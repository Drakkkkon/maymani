package kz.klik.game;
public final class Economy {
 public static final int[] M={10,25,50,100,250,500}, P={25,100,250,500,1000,2500,5000,10000};
 public static final double[] B={1.15,1.2,1.25,1.35,1.5,2,2,2};
 public final int[] levels=new int[50]; public double money=10;
 public int total(){int t=0;for(int l:levels)t+=l;return t;}
 public double bonus(){double b=1;int t=total();for(int i=0;i<P.length;i++)if(t>=P[i])b*=B[i];return b;}
 public double rate(int i){int l=levels[i], m=1;for(int x:M)if(l>=x)m*=2;return l*Math.pow(2.1,i)*m*bonus();}
 public double income(){double d=0;for(int i=0;i<50;i++)d+=rate(i);return d;}
 public double price(int i,int l){return Math.ceil(10*Math.pow(2.4,i)*Math.pow(1.075,l));}
 public double[] quote(int i,int mode){double c=0;int n=0;while(levels[i]+n<500&&(mode==0||n<mode)){double p=price(i,levels[i]+n);if(mode==0&&c+p>money)break;c+=p;n++;}return new double[]{c,n};}
 public boolean buy(int i,int mode){double[] q=quote(i,mode);if(q[1]==0||q[0]>money)return false;money-=q[0];levels[i]+=(int)q[1];return true;}
 public void tick(double seconds){money+=income()*Math.max(0,seconds);}
}
