function E(){ this._h={}; }
E.prototype.on=E.prototype.addListener=function(n,f){ (this._h[n]=this._h[n]||[]).push(f); return this; };
E.prototype.once=function(n,f){ var s=this; function w(){ s.off(n,w); f.apply(s,arguments); } return this.on(n,w); };
E.prototype.off=E.prototype.removeListener=function(n,f){ this._h[n]=(this._h[n]||[]).filter(function(x){ return x!==f; }); return this; };
E.prototype.emit=function(n){ var a=[].slice.call(arguments,1); (this._h[n]||[]).slice().forEach(function(f){ f.apply(null,a); }); return true; };
E.prototype.removeAllListeners=function(){ this._h={}; return this; };
E.EventEmitter=E; module.exports=E;
