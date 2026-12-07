export var process = globalThis.process || { env: {}, nextTick: function(f){ var a=[].slice.call(arguments,1); Promise.resolve().then(function(){ f.apply(null,a); }); }, browser: true, platform: 'browser', version: '', versions: {}, argv: [], cwd: function(){ return '/'; }, hrtime: function(){ return [0,0]; }, on: function(){}, emitWarning: function(){} };
globalThis.process = process;
import { Buffer as __B } from "buffer";
globalThis.Buffer = __B;
