'use strict';
const { contextBridge, ipcRenderer } = require('electron');
const CALLS = ['init', 'set', 'refresh', 'test', 'update', 'external', 'download', 'reveal', 'site-open', 'site-bounds', 'site-nav'];
const EVENTS = ['state', 'data', 'download', 'site', 'goto'];
contextBridge.exposeInMainWorld('ms', {
  call: (name, ...args) => (CALLS.includes(name) ? ipcRenderer.invoke(name, ...args) : null),
  on: (name, fn) => { if (EVENTS.includes(name)) ipcRenderer.on(name, (e, payload) => fn(payload)); }
});
