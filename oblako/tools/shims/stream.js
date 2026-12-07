var E=require('./events'); function S(){E.call(this);} S.prototype=Object.create(E.prototype); module.exports={Stream:S,Readable:S,Writable:S,Duplex:S,Transform:S,PassThrough:S};
