package android.graphics;
public class Typeface { public static final int NORMAL=0, BOLD=1; public final boolean bold; Typeface(boolean b){bold=b;} public static Typeface create(String f,int style){return new Typeface(style==BOLD);} }
