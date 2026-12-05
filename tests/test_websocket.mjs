import test from 'node:test';
import assert from 'node:assert/strict';
import {VisionSocket} from '../app/static/js/websocket.js';

globalThis.location={protocol:'http:',host:'localhost:8000'};

class FakeWebSocket {
  static OPEN=1;
  constructor(url) {this.url=url;this.readyState=1;queueMicrotask(()=>this.onopen?.());}
  send(message) {this.sent=JSON.parse(message);}
  close() {this.readyState=3;this.onclose?.();}
  reply(data) {this.onmessage?.({data:JSON.stringify(data)});}
}
globalThis.WebSocket=FakeWebSocket;

test('one frame in flight and stale IDs are ignored',async()=>{
  const client=new VisionSocket();await client.connect();
  const first=client.send(4,'jpeg');
  await assert.rejects(client.send(5,'jpeg'),/already in flight/);
  client.socket.reply({frame_id:3,target:null});
  assert.equal(client.pending.id,4);
  client.socket.reply({frame_id:4,target:null});
  assert.equal((await first).frame_id,4);
  client.close();
});

test('disconnect rejects the outstanding frame',async()=>{
  const client=new VisionSocket();await client.connect();
  const pending=client.send(1,'jpeg');
  client.socket.close();
  await assert.rejects(pending,/connection lost/);
});

test('goal and aim modes are sent in the vision frame',async()=>{
  const client=new VisionSocket();await client.connect();
  const pending=client.send(1,'jpeg','aim');
  assert.equal(client.socket.sent.mode,'aim');
  client.socket.reply({frame_id:1,mode:'aim',target:null});
  await pending;client.close();
});

test('session ID is included only when local recording is active',async()=>{
  const client=new VisionSocket();await client.connect();
  const id='a'.repeat(32);
  const pending=client.send(1,'jpeg','aim',id);
  assert.equal(client.socket.sent.session_id,id);
  client.socket.reply({frame_id:1,target:null});await pending;
  const second=client.send(2,'jpeg','goal');
  assert.equal('session_id' in client.socket.sent,false);
  client.socket.reply({frame_id:2,target:null});await second;client.close();
});

test('capture timestamp travels with the matching frame ID',async()=>{
  const client=new VisionSocket();await client.connect();
  const pending=client.send(8,'jpeg','ball',null,123.5);
  assert.equal(client.socket.sent.frame_id,8);
  assert.equal(client.socket.sent.captured_at_ms,123.5);
  client.socket.reply({frame_id:7,target:null});
  assert.equal(client.pending.id,8);
  client.socket.reply({frame_id:8,captured_at_ms:123.5,target:null});
  assert.equal((await pending).captured_at_ms,123.5);
  client.close();
});

test('secure pages use WSS for vision',async()=>{
  const previous=globalThis.location;
  globalThis.location={protocol:'https:',host:'192.168.1.10:8443'};
  try{
    const client=new VisionSocket();await client.connect();
    assert.equal(client.socket.url,'wss://192.168.1.10:8443/ws/vision');
    client.close();
  }finally{globalThis.location=previous;}
});
